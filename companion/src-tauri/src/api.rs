use std::time::Duration;

use chrono::{DateTime, Utc};
use reqwest::{multipart, Client, Method, Response, StatusCode};
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use serde_json::{json, Value};

use crate::error::CommandError;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct User {
    pub id: String,
    pub email: String,
    pub nome: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Project {
    pub id: String,
    pub title: String,
    pub description: Option<String>,
    pub role: String,
    pub in_progress_task_count: i64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Task {
    pub id: String,
    pub board_id: String,
    pub board_title: String,
    pub column_id: String,
    pub column_name: String,
    pub title: String,
    pub description: Option<String>,
    pub priority: String,
    pub due_date: Option<String>,
    pub updated_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct WorkSession {
    pub id: String,
    pub task_id: Option<String>,
    pub board_id: String,
    pub board_title: Option<String>,
    pub task_title: Option<String>,
    pub started_at: String,
    pub last_heartbeat_at: String,
    pub ended_at: Option<String>,
    pub duration_seconds: i64,
    pub status: String,
}

impl WorkSession {
    pub fn is_active(&self) -> bool {
        self.status == "active" && self.ended_at.is_none()
    }
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ActiveSessionView {
    pub session: WorkSession,
    pub last_capture_at: Option<String>,
    pub last_capture_error: Option<String>,
    pub uploaded_count: u32,
    pub capture_unavailable: bool,
}

#[derive(Debug, Deserialize)]
struct LoginResponse {
    access_token: String,
}

#[derive(Debug, Deserialize)]
struct HeartbeatResponse {
    session: WorkSession,
}

#[derive(Debug, Deserialize, Serialize)]
pub struct EarnedBadge {
    pub award_id: String,
    pub badge: BadgeAppearance,
}

#[derive(Debug, Deserialize, Serialize)]
pub struct BadgeAppearance {
    pub name: String,
    pub tier: String,
    pub relief_svg: Option<String>,
}

#[derive(Debug, Deserialize)]
struct BadgeProgress {
    newly_earned: Vec<EarnedBadge>,
}

#[derive(Debug, Deserialize)]
struct ErrorBody {
    error: Option<String>,
    code: Option<String>,
}

pub struct ScreenshotUpload<'a> {
    pub session_id: &'a str,
    pub capture_id: &'a str,
    pub captured_at: DateTime<Utc>,
    pub monitor_label: &'a str,
    pub jpeg: Vec<u8>,
}

#[derive(Clone)]
pub struct PlatformApi {
    http: Client,
}

impl PlatformApi {
    pub fn new() -> Result<Self, CommandError> {
        let http = Client::builder()
            .timeout(Duration::from_secs(30))
            .user_agent(format!("PlatformCompanion/{}", env!("CARGO_PKG_VERSION")))
            .build()
            .map_err(|_| CommandError::internal("Não foi possível inicializar o cliente HTTP."))?;
        Ok(Self { http })
    }

    fn url(base: &str, path: &str) -> String {
        format!("{base}{path}")
    }

    async fn send_json<T: DeserializeOwned>(
        &self,
        method: Method,
        url: String,
        token: Option<&str>,
        body: Option<Value>,
    ) -> Result<T, CommandError> {
        let mut request = self.http.request(method, url);
        if let Some(token) = token {
            request = request.bearer_auth(token);
        }
        if let Some(body) = body {
            request = request.json(&body);
        }

        let response = request.send().await?;
        if !response.status().is_success() {
            return Err(parse_api_error(response).await);
        }
        response
            .json::<T>()
            .await
            .map_err(|_| CommandError::internal("Resposta inválida do Platform."))
    }

    pub async fn login(
        &self,
        base: &str,
        email: &str,
        password: &str,
    ) -> Result<String, CommandError> {
        let result = self
            .send_json::<LoginResponse>(
                Method::POST,
                Self::url(base, "/api/companion/auth/login"),
                None,
                Some(json!({ "email": email, "password": password })),
            )
            .await;
        let response = match result {
            Ok(response) => response,
            Err(error) if error.status == Some(401) => {
                return Err(CommandError::unauthorized("E-mail ou senha inválidos."));
            }
            Err(error) => return Err(error),
        };
        if response.access_token.len() < 20 || response.access_token.len() > 4096 {
            return Err(CommandError::internal("Token de sessão inválido."));
        }
        Ok(response.access_token)
    }

    pub async fn me(&self, base: &str, token: &str) -> Result<User, CommandError> {
        self.send_json(
            Method::GET,
            Self::url(base, "/api/companion/me"),
            Some(token),
            None,
        )
        .await
    }

    pub async fn list_projects(
        &self,
        base: &str,
        token: &str,
    ) -> Result<Vec<Project>, CommandError> {
        self.send_json(
            Method::GET,
            Self::url(base, "/api/companion/projects"),
            Some(token),
            None,
        )
        .await
    }

    pub async fn list_tasks(&self, base: &str, token: &str) -> Result<Vec<Task>, CommandError> {
        self.send_json(
            Method::GET,
            Self::url(base, "/api/companion/tasks"),
            Some(token),
            None,
        )
        .await
    }

    pub async fn active_session(
        &self,
        base: &str,
        token: &str,
    ) -> Result<Option<WorkSession>, CommandError> {
        self.send_json(
            Method::GET,
            Self::url(base, "/api/companion/sessions/active"),
            Some(token),
            None,
        )
        .await
    }

    pub async fn start_session(
        &self,
        base: &str,
        token: &str,
        task_id: &str,
    ) -> Result<WorkSession, CommandError> {
        self.send_json(
            Method::POST,
            Self::url(base, "/api/companion/sessions"),
            Some(token),
            Some(json!({ "task_id": task_id })),
        )
        .await
    }

    pub async fn heartbeat(
        &self,
        base: &str,
        token: &str,
        session_id: &str,
    ) -> Result<WorkSession, CommandError> {
        let response: HeartbeatResponse = self
            .send_json(
                Method::POST,
                Self::url(
                    base,
                    &format!("/api/companion/sessions/{session_id}/heartbeat"),
                ),
                Some(token),
                None,
            )
            .await?;
        Ok(response.session)
    }

    pub async fn stop_session(
        &self,
        base: &str,
        token: &str,
        session_id: &str,
    ) -> Result<WorkSession, CommandError> {
        self.send_json(
            Method::POST,
            Self::url(base, &format!("/api/companion/sessions/{session_id}/stop")),
            Some(token),
            None,
        )
        .await
    }

    pub async fn evaluate_badges(
        &self,
        base: &str,
        token: &str,
    ) -> Result<Vec<EarnedBadge>, CommandError> {
        let progress: BadgeProgress = self
            .send_json(
                Method::POST,
                Self::url(base, "/api/companion/badges/progress"),
                Some(token),
                None,
            )
            .await?;
        Ok(progress.newly_earned)
    }

    pub async fn upload_screenshot(
        &self,
        base: &str,
        token: &str,
        upload: ScreenshotUpload<'_>,
    ) -> Result<(), CommandError> {
        let file_part = multipart::Part::bytes(upload.jpeg)
            .file_name("capture.jpg")
            .mime_str("image/jpeg")
            .map_err(|_| CommandError::internal("Falha ao preparar a captura."))?;
        let form = multipart::Form::new()
            .part("file", file_part)
            .text("capture_id", upload.capture_id.to_string())
            .text(
                "captured_at",
                upload
                    .captured_at
                    .to_rfc3339_opts(chrono::SecondsFormat::Millis, true),
            )
            .text("monitor_label", upload.monitor_label.to_string());

        let response = self
            .http
            .post(Self::url(
                base,
                &format!("/api/companion/sessions/{}/screenshots", upload.session_id),
            ))
            .bearer_auth(token)
            .multipart(form)
            .send()
            .await?;

        if !response.status().is_success() {
            return Err(parse_api_error(response).await);
        }
        Ok(())
    }
}

async fn parse_api_error(response: Response) -> CommandError {
    let status = response.status();
    let body = response.json::<ErrorBody>().await.ok();
    let message = body
        .as_ref()
        .and_then(|body| body.error.clone())
        .unwrap_or_else(|| default_error_message(status));
    let code = body
        .as_ref()
        .and_then(|body| body.code.as_deref())
        .unwrap_or("api_error");

    let error = if status == StatusCode::UNAUTHORIZED {
        CommandError::unauthorized("Sua sessão expirou. Entre novamente.")
    } else if status == StatusCode::CONFLICT {
        CommandError::conflict(message)
    } else if status == StatusCode::TOO_MANY_REQUESTS {
        CommandError::new(
            "Muitas requisições. Aguarde alguns instantes.",
            "rate_limited",
        )
    } else {
        CommandError::new(
            message,
            match code {
                "validation" => "validation",
                "not_found" => "not_found",
                "forbidden" => "forbidden",
                "payload_too_large" => "payload_too_large",
                _ => "api_error",
            },
        )
    };
    error.with_status(status.as_u16())
}

fn default_error_message(status: StatusCode) -> String {
    if status.is_server_error() {
        "O Platform apresentou um erro. Tente novamente em instantes.".to_string()
    } else {
        "Não foi possível concluir a operação.".to_string()
    }
}
