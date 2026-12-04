use std::sync::atomic::Ordering;
use std::time::Duration;

use chrono::Utc;
use serde::Serialize;
use tauri::{AppHandle, Emitter, Manager};
use tokio::time::{interval, sleep, sleep_until, Instant, MissedTickBehavior};
use uuid::Uuid;

use crate::api::{ActiveSessionView, ScreenshotUpload, WorkSession};
use crate::capture;
use crate::error::CommandError;
use crate::state::{ActiveWork, AppState};
use crate::token_store;

const CAPTURE_DELAY_SECONDS: std::ops::RangeInclusive<u64> = 120..=300;
const HEARTBEAT_INTERVAL_SECONDS: u64 = 60;
const UPLOAD_ATTEMPTS: u32 = 3;

#[derive(Clone, Serialize)]
struct ToastPayload {
    level: &'static str,
    message: String,
}

fn emit_toast(app: &AppHandle, level: &'static str, message: impl Into<String>) {
    let _ = app.emit(
        "toast",
        ToastPayload {
            level,
            message: message.into(),
        },
    );
}

pub async fn start(
    app: AppHandle,
    session: WorkSession,
) -> Result<ActiveSessionView, CommandError> {
    let state = app.state::<AppState>();
    let mut work = state.work.lock().await;
    if state.closing.load(Ordering::SeqCst) {
        return Err(CommandError::conflict("O Companion está encerrando."));
    }
    if work.is_some() {
        return Err(CommandError::conflict(
            "Já existe um trabalho em andamento.",
        ));
    }

    let session_id = session.id.clone();
    let heartbeat_app = app.clone();
    let heartbeat_session = session_id.clone();
    let heartbeat_task = tokio::spawn(async move {
        heartbeat_loop(heartbeat_app, heartbeat_session).await;
    });

    let capture_app = app.clone();
    let capture_session = session_id.clone();
    let capture_task = tokio::spawn(capture_loop(capture_app, capture_session, Instant::now()));

    let active = ActiveWork {
        session,
        last_capture_at: None,
        last_capture_error: None,
        uploaded_count: 0,
        capture_unavailable: false,
        heartbeat_task,
        capture_task,
    };
    let view = active.view();
    *work = Some(active);
    drop(work);
    let _ = app.emit("work-updated", ());
    Ok(view)
}

async fn heartbeat_loop(app: AppHandle, session_id: String) {
    let mut ticker = interval(Duration::from_secs(HEARTBEAT_INTERVAL_SECONDS));
    ticker.set_missed_tick_behavior(MissedTickBehavior::Skip);
    ticker.tick().await; // primeira batida imediata é ignorada
    let mut offline_warning_sent = false;

    loop {
        ticker.tick().await;
        let state = app.state::<AppState>();
        if state.closing.load(Ordering::SeqCst) {
            break;
        }
        let Some(token) = state.token() else {
            break;
        };
        let base = state.platform_url();

        match state.api.heartbeat(&base, &token, &session_id).await {
            Ok(session) => {
                if !session.is_active() {
                    finish_from_heartbeat(&app, &session_id, session).await;
                    break;
                }
                let mut work = state.work.lock().await;
                if let Some(active) = work.as_mut() {
                    if active.session.id == session_id {
                        active.session = session;
                    }
                }
                drop(work);
                offline_warning_sent = false;
                let _ = app.emit("work-updated", ());
            }
            Err(error) if error.status == Some(401) => {
                expire_session(&app, false).await;
                let _ = app.emit("auth-expired", ());
                emit_toast(&app, "error", "Sua sessão expirou. Entre novamente.");
                break;
            }
            Err(error) => {
                if !offline_warning_sent {
                    emit_toast(&app, "warning", error.message);
                    offline_warning_sent = true;
                }
            }
        }
    }
}

fn next_capture_deadline(since: Instant) -> Instant {
    since + Duration::from_secs(rand::random_range(CAPTURE_DELAY_SECONDS))
}

async fn capture_loop(app: AppHandle, session_id: String, mut last_attempt_started_at: Instant) {
    let mut consecutive_capture_errors: u32 = 0;

    loop {
        sleep_until(next_capture_deadline(last_attempt_started_at)).await;
        let state = app.state::<AppState>();
        if state.closing.load(Ordering::SeqCst) {
            break;
        }
        let Some(token) = state.token() else {
            break;
        };
        let is_current = {
            let work = state.work.lock().await;
            work.as_ref()
                .map(|active| active.session.id == session_id)
                .unwrap_or(false)
        };
        if !is_current {
            break;
        }

        let base = state.platform_url();
        last_attempt_started_at = Instant::now();
        let capture_result = tokio::time::timeout(
            Duration::from_secs(30),
            tokio::task::spawn_blocking(capture::capture_primary_screen),
        )
        .await;

        let captured = match capture_result {
            Ok(Ok(Ok(captured))) => {
                consecutive_capture_errors = 0;
                captured
            }
            Ok(Ok(Err(error))) => {
                consecutive_capture_errors += 1;
                let unavailable = consecutive_capture_errors >= 3;
                mark_capture_error(&app, &session_id, error.message.clone(), unavailable).await;
                emit_toast(&app, "error", error.message);
                if unavailable {
                    break;
                }
                continue;
            }
            Ok(Err(_)) => {
                consecutive_capture_errors += 1;
                let unavailable = consecutive_capture_errors >= 3;
                mark_capture_error(
                    &app,
                    &session_id,
                    "A captura de tela foi interrompida.".to_string(),
                    unavailable,
                )
                .await;
                if unavailable {
                    break;
                }
                continue;
            }
            Err(_) => {
                mark_capture_error(
                    &app,
                    &session_id,
                    "A captura de tela não respondeu. Verifique as permissões de gravação de tela."
                        .to_string(),
                    true,
                )
                .await;
                emit_toast(
                    &app,
                    "error",
                    "Capturas desativadas nesta sessão: permissão de tela indisponível.",
                );
                break;
            }
        };

        let capture_id = Uuid::new_v4().to_string();
        let captured_at = Utc::now();
        let mut last_error: Option<CommandError> = None;
        let mut uploaded = false;

        for attempt in 0..UPLOAD_ATTEMPTS {
            match state
                .api
                .upload_screenshot(
                    &base,
                    &token,
                    ScreenshotUpload {
                        session_id: &session_id,
                        capture_id: &capture_id,
                        captured_at,
                        monitor_label: &captured.monitor_label,
                        jpeg: captured.jpeg.clone(),
                    },
                )
                .await
            {
                Ok(()) => {
                    uploaded = true;
                    break;
                }
                Err(error) if error.status == Some(401) => {
                    expire_session(&app, true).await;
                    let _ = app.emit("auth-expired", ());
                    emit_toast(&app, "error", "Sua sessão expirou. Entre novamente.");
                    return;
                }
                Err(error) => {
                    last_error = Some(error);
                    if attempt + 1 < UPLOAD_ATTEMPTS {
                        sleep(Duration::from_secs(2 * (attempt as u64 + 1))).await;
                    }
                }
            }
        }

        let mut work = state.work.lock().await;
        if let Some(active) = work.as_mut() {
            if active.session.id == session_id {
                if uploaded {
                    active.last_capture_at = Some(captured_at);
                    active.last_capture_error = None;
                    active.uploaded_count += 1;
                } else {
                    active.last_capture_error =
                        Some("Não foi possível enviar a captura.".to_string());
                }
            }
        }
        drop(work);
        let _ = app.emit("work-updated", ());

        if let Some(error) = last_error {
            if !uploaded {
                emit_toast(&app, "warning", error.message);
            }
        }
    }
}

async fn mark_capture_error(app: &AppHandle, session_id: &str, message: String, unavailable: bool) {
    let state = app.state::<AppState>();
    let mut work = state.work.lock().await;
    if let Some(active) = work.as_mut() {
        if active.session.id == session_id {
            active.last_capture_error = Some(message);
            active.capture_unavailable = unavailable;
        }
    }
    drop(work);
    let _ = app.emit("work-updated", ());
}

async fn finish_from_heartbeat(app: &AppHandle, session_id: &str, session: WorkSession) {
    let state = app.state::<AppState>();
    let active = state.work.lock().await.take();
    if let Some(active) = active {
        if active.session.id != session_id {
            *state.work.lock().await = Some(active);
            return;
        }
        active.capture_task.abort();
        drop(active.heartbeat_task); // não aborta a própria tarefa
    }
    let _ = app.emit("session-ended", session);
    let _ = app.emit("work-updated", ());
}

async fn expire_session(app: &AppHandle, from_capture: bool) {
    let state = app.state::<AppState>();
    state.clear_auth();
    token_store::delete();
    let active = state.work.lock().await.take();
    if let Some(active) = active {
        if from_capture {
            active.heartbeat_task.abort();
            drop(active.capture_task);
        } else {
            active.capture_task.abort();
            drop(active.heartbeat_task);
        }
    }
    let _ = app.emit("work-updated", ());
}

pub async fn local_cleanup(app: &AppHandle, session_id: &str) {
    let state = app.state::<AppState>();
    let active = state.work.lock().await.take();
    if let Some(active) = active {
        if active.session.id != session_id {
            *state.work.lock().await = Some(active);
            return;
        }
        active.abort();
    }
    let _ = app.emit("work-updated", ());
}

pub async fn stop_active(app: &AppHandle) -> Result<WorkSession, CommandError> {
    let state = app.state::<AppState>();
    let token = state.require_token()?;
    let base = state.platform_url();
    let active = state.work.lock().await;
    let session_id = active
        .as_ref()
        .map(|work| work.session.id.clone())
        .ok_or_else(|| CommandError::conflict("Nenhum trabalho em andamento."))?;
    drop(active);

    let session = state.api.stop_session(&base, &token, &session_id).await?;
    local_cleanup(app, &session_id).await;
    let _ = app.emit("session-ended", session.clone());
    Ok(session)
}

pub fn request_shutdown(app: &AppHandle) {
    if !app.state::<AppState>().closing.swap(true, Ordering::SeqCst) {
        tauri::async_runtime::spawn(shutdown(app.clone()));
    }
}

async fn shutdown(app: AppHandle) {
    let state = app.state::<AppState>();
    if let (Some(token), Some(session_id)) = (state.token(), state.active_session_id().await) {
        let base = state.platform_url();
        local_cleanup(&app, &session_id).await;
        let _ = tokio::time::timeout(
            Duration::from_secs(5),
            state.api.stop_session(&base, &token, &session_id),
        )
        .await;
    }
    app.exit(0);
}

pub async fn resume_if_active(app: &AppHandle) -> Result<Option<ActiveSessionView>, CommandError> {
    let state = app.state::<AppState>();
    if state.work.lock().await.is_some() {
        return Ok(state.active_view().await);
    }

    let token = state.require_token()?;
    let base = state.platform_url();
    let Some(session) = state.api.active_session(&base, &token).await? else {
        return Ok(None);
    };
    if !session.is_active() {
        return Ok(None);
    }
    let view = start(app.clone(), session).await?;
    Ok(Some(view))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn capture_deadlines_are_between_two_and_five_minutes() {
        let since = Instant::now();
        let valid_delays = Duration::from_secs(120)..=Duration::from_secs(300);
        let mut deadlines = std::collections::HashSet::new();
        for _ in 0..32 {
            let deadline = next_capture_deadline(since);
            assert!(valid_delays.contains(&(deadline - since)));
            deadlines.insert(deadline);
        }
        assert!(deadlines.len() > 1);
    }
}
