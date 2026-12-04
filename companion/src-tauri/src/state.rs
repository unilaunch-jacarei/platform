use std::sync::atomic::AtomicBool;
use std::sync::RwLock;

use chrono::{DateTime, SecondsFormat, Utc};
use tokio::sync::Mutex;
use tokio::task::JoinHandle;

use crate::api::{ActiveSessionView, PlatformApi, WorkSession};
use crate::config::AppConfig;
use crate::error::CommandError;

pub struct ActiveWork {
    pub session: WorkSession,
    pub last_capture_at: Option<DateTime<Utc>>,
    pub last_capture_error: Option<String>,
    pub uploaded_count: u32,
    pub capture_unavailable: bool,
    pub heartbeat_task: JoinHandle<()>,
    pub capture_task: JoinHandle<()>,
}

impl ActiveWork {
    pub fn view(&self) -> ActiveSessionView {
        ActiveSessionView {
            session: self.session.clone(),
            last_capture_at: self.last_capture_at.map(format_timestamp),
            last_capture_error: self.last_capture_error.clone(),
            uploaded_count: self.uploaded_count,
            capture_unavailable: self.capture_unavailable,
        }
    }

    pub fn abort(&self) {
        self.heartbeat_task.abort();
        self.capture_task.abort();
    }
}

pub fn format_timestamp(value: DateTime<Utc>) -> String {
    value.to_rfc3339_opts(SecondsFormat::Millis, true)
}

pub struct AppState {
    config: RwLock<AppConfig>,
    auth: RwLock<Option<String>>,
    pub work: Mutex<Option<ActiveWork>>,
    pub api: PlatformApi,
    pub closing: AtomicBool,
}

impl AppState {
    pub fn new(config: AppConfig) -> Result<Self, CommandError> {
        Ok(Self {
            config: RwLock::new(config),
            auth: RwLock::new(None),
            work: Mutex::new(None),
            api: PlatformApi::new()?,
            closing: AtomicBool::new(false),
        })
    }

    pub fn config(&self) -> AppConfig {
        self.config
            .read()
            .unwrap_or_else(|poisoned| poisoned.into_inner())
            .clone()
    }

    pub fn set_config(&self, config: AppConfig) {
        *self
            .config
            .write()
            .unwrap_or_else(|poisoned| poisoned.into_inner()) = config;
    }

    pub fn platform_url(&self) -> String {
        self.config().platform_url
    }

    pub fn set_auth(&self, token: String) {
        *self
            .auth
            .write()
            .unwrap_or_else(|poisoned| poisoned.into_inner()) = Some(token);
    }

    pub fn clear_auth(&self) {
        *self
            .auth
            .write()
            .unwrap_or_else(|poisoned| poisoned.into_inner()) = None;
    }

    pub fn token(&self) -> Option<String> {
        self.auth
            .read()
            .unwrap_or_else(|poisoned| poisoned.into_inner())
            .clone()
    }

    pub fn require_token(&self) -> Result<String, CommandError> {
        self.token()
            .ok_or_else(|| CommandError::unauthorized("Entre novamente para continuar."))
    }

    pub async fn active_view(&self) -> Option<ActiveSessionView> {
        self.work.lock().await.as_ref().map(ActiveWork::view)
    }

    pub async fn active_session_id(&self) -> Option<String> {
        self.work
            .lock()
            .await
            .as_ref()
            .map(|work| work.session.id.clone())
    }

    pub async fn has_active(&self) -> bool {
        self.work.lock().await.is_some()
    }
}
