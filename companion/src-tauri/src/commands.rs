use serde::Serialize;
use tauri::{AppHandle, Emitter, Manager, State};
use uuid::Uuid;

use crate::api::{ActiveSessionView, Project, Task, User, WorkSession};
use crate::capture;
use crate::config::{self, AppConfig};
use crate::error::CommandError;
use crate::session;
use crate::state::AppState;
use crate::token_store;

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct BootstrapResponse {
    config: AppConfig,
    user: Option<User>,
    active_session: Option<ActiveSessionView>,
    session_persisted: bool,
    connection_error: Option<String>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct LoginResult {
    user: User,
    session_persisted: bool,
    config: AppConfig,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct WorkspaceResponse {
    projects: Vec<Project>,
    tasks: Vec<Task>,
    active_session: Option<ActiveSessionView>,
}

fn clear_expired_auth(state: &AppState, error: &CommandError) -> bool {
    if error.status == Some(401) {
        state.clear_auth();
        token_store::delete();
        true
    } else {
        false
    }
}

#[tauri::command]
pub async fn bootstrap(app: AppHandle) -> Result<BootstrapResponse, CommandError> {
    let state = app.state::<AppState>();
    let config = state.config();
    let Some(token) = token_store::load() else {
        return Ok(BootstrapResponse {
            config,
            user: None,
            active_session: None,
            session_persisted: false,
            connection_error: None,
        });
    };

    let base = config.platform_url.clone();
    match state.api.me(&base, &token).await {
        Ok(user) => {
            state.set_auth(token);
            let (active_session, connection_error) = match session::resume_if_active(&app).await {
                Ok(active) => (active, None),
                Err(error) if error.status == Some(401) => {
                    state.clear_auth();
                    token_store::delete();
                    return Ok(BootstrapResponse {
                        config: state.config(),
                        user: None,
                        active_session: None,
                        session_persisted: false,
                        connection_error: None,
                    });
                }
                Err(error) => (None, Some(error.message)),
            };
            Ok(BootstrapResponse {
                config: state.config(),
                user: Some(user),
                active_session,
                session_persisted: true,
                connection_error,
            })
        }
        Err(error) if error.status == Some(401) => {
            token_store::delete();
            Ok(BootstrapResponse {
                config,
                user: None,
                active_session: None,
                session_persisted: false,
                connection_error: None,
            })
        }
        Err(error) => Ok(BootstrapResponse {
            config,
            user: None,
            active_session: None,
            session_persisted: true,
            connection_error: Some(error.message),
        }),
    }
}

#[tauri::command]
pub async fn login(
    app: AppHandle,
    email: String,
    password: String,
    platform_url: String,
) -> Result<LoginResult, CommandError> {
    let state = app.state::<AppState>();
    if state.has_active().await {
        return Err(CommandError::conflict(
            "Encerre o trabalho atual antes de entrar novamente.",
        ));
    }

    let email = email.trim().to_string();
    if email.is_empty() || email.len() > 320 || !email.contains('@') {
        return Err(CommandError::validation("Informe um e-mail válido."));
    }
    if password.is_empty() || password.len() > 1024 {
        return Err(CommandError::validation("Informe sua senha."));
    }

    let base = config::normalize_platform_url(&platform_url)?;
    let token = state.api.login(&base, &email, &password).await?;
    let user = state.api.me(&base, &token).await?;
    let persisted = token_store::save(&token);

    let mut new_config = state.config();
    new_config.platform_url = base;
    state.set_config(new_config.clone());
    let _ = config::save(&app, &new_config);

    state.set_auth(token);
    let _ = app.emit("work-updated", ());
    Ok(LoginResult {
        user,
        session_persisted: persisted,
        config: new_config,
    })
}

#[tauri::command]
pub async fn logout(app: AppHandle) -> Result<(), CommandError> {
    let active_session_id = app.state::<AppState>().active_session_id().await;
    if let Some(session_id) = active_session_id {
        let _ = session::stop_active(&app).await;
        session::local_cleanup(&app, &session_id).await;
    }
    let state = app.state::<AppState>();
    state.clear_auth();
    token_store::delete();
    let _ = app.emit("work-updated", ());
    Ok(())
}

#[tauri::command]
pub async fn verify_capture_permission(app: AppHandle) -> Result<AppConfig, CommandError> {
    let capture_result = tokio::time::timeout(
        std::time::Duration::from_secs(120),
        tokio::task::spawn_blocking(|| {
            capture::request_screen_permission()?;
            capture::capture_primary_screen()
        }),
    )
    .await;

    match capture_result {
        Ok(Ok(Ok(_captured))) => {}
        Ok(Ok(Err(error))) => return Err(error),
        Ok(Err(_)) => {
            return Err(CommandError::new(
                "A captura de tela foi interrompida.",
                "capture_failed",
            ))
        }
        Err(_) => {
            return Err(CommandError::new(
                "A captura de tela não respondeu. Verifique as permissões de gravação de tela.",
                "capture_failed",
            ))
        }
    }

    let state = app.state::<AppState>();
    let mut updated = state.config();
    updated.capture_permission_granted = true;
    config::save(&app, &updated)?;
    state.set_config(updated.clone());
    Ok(updated)
}

#[tauri::command]
pub async fn get_workspace(app: AppHandle) -> Result<WorkspaceResponse, CommandError> {
    let state = app.state::<AppState>();
    let token = state.require_token()?;
    let base = state.platform_url();

    let projects = state.api.list_projects(&base, &token);
    let tasks = state.api.list_tasks(&base, &token);
    let (projects, tasks) = tokio::join!(projects, tasks);

    let projects = match projects {
        Ok(projects) => projects,
        Err(error) => {
            clear_expired_auth(&state, &error);
            return Err(error);
        }
    };
    let tasks = match tasks {
        Ok(tasks) => tasks,
        Err(error) => {
            clear_expired_auth(&state, &error);
            return Err(error);
        }
    };

    let mut active_session = state.active_view().await;
    if active_session.is_none() {
        if let Ok(resumed) = session::resume_if_active(&app).await {
            active_session = resumed;
        }
    }

    Ok(WorkspaceResponse {
        projects,
        tasks,
        active_session,
    })
}

#[tauri::command]
pub async fn start_work(
    app: AppHandle,
    task_id: String,
) -> Result<ActiveSessionView, CommandError> {
    let state = app.state::<AppState>();
    let token = state.require_token()?;
    if state.has_active().await {
        return Err(CommandError::conflict(
            "Você já possui um trabalho em andamento.",
        ));
    }
    Uuid::parse_str(&task_id).map_err(|_| CommandError::validation("Tarefa inválida."))?;

    let base = state.platform_url();
    let work_session = match state.api.start_session(&base, &token, &task_id).await {
        Ok(session) => session,
        Err(error) => {
            clear_expired_auth(&state, &error);
            return Err(error);
        }
    };

    session::start(app, work_session).await
}

#[tauri::command]
pub async fn evaluate_badges(app: AppHandle) -> Result<Vec<crate::api::EarnedBadge>, CommandError> {
    let state = app.state::<AppState>();
    let token = state.require_token()?;
    state
        .api
        .evaluate_badges(&state.platform_url(), &token)
        .await
}

#[tauri::command]
pub async fn stop_work(app: AppHandle) -> Result<WorkSession, CommandError> {
    let session_id = app.state::<AppState>().active_session_id().await;
    let result = session::stop_active(&app).await;
    if let Err(error) = &result {
        clear_expired_auth(&app.state::<AppState>(), error);
        if error.status == Some(404) {
            if let Some(session_id) = session_id {
                session::local_cleanup(&app, &session_id).await;
            }
        }
    }
    result
}

#[tauri::command]
pub async fn get_active_session(
    state: State<'_, AppState>,
) -> Result<Option<ActiveSessionView>, CommandError> {
    Ok(state.active_view().await)
}

#[tauri::command]
pub async fn get_app_version() -> Result<String, CommandError> {
    Ok(env!("CARGO_PKG_VERSION").to_string())
}
