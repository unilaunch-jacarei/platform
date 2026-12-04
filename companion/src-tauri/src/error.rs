use serde::Serialize;

/// Erro seguro para atravessar o IPC do Tauri sem vazar detalhes internos.
#[derive(Debug, Clone, Serialize)]
pub struct CommandError {
    pub message: String,
    pub code: &'static str,
    pub status: Option<u16>,
}

impl CommandError {
    pub fn new(message: impl Into<String>, code: &'static str) -> Self {
        Self {
            message: message.into(),
            code,
            status: None,
        }
    }

    pub fn validation(message: impl Into<String>) -> Self {
        Self::new(message, "validation")
    }

    pub fn unauthorized(message: impl Into<String>) -> Self {
        Self {
            message: message.into(),
            code: "unauthorized",
            status: Some(401),
        }
    }

    pub fn conflict(message: impl Into<String>) -> Self {
        Self {
            message: message.into(),
            code: "conflict",
            status: Some(409),
        }
    }

    pub fn network(message: impl Into<String>) -> Self {
        Self::new(message, "network")
    }

    pub fn internal(message: impl Into<String>) -> Self {
        Self::new(message, "internal")
    }

    pub fn with_status(mut self, status: u16) -> Self {
        self.status = Some(status);
        self
    }
}

impl std::fmt::Display for CommandError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(&self.message)
    }
}

impl std::error::Error for CommandError {}

impl From<reqwest::Error> for CommandError {
    fn from(error: reqwest::Error) -> Self {
        if error.is_timeout() {
            Self::network("O servidor demorou demais para responder. Tente novamente.")
        } else {
            Self::network("Não foi possível conectar ao Platform. Verifique sua internet.")
        }
    }
}

impl From<url::ParseError> for CommandError {
    fn from(_: url::ParseError) -> Self {
        Self::validation("Endereço do Platform inválido.")
    }
}

impl From<std::io::Error> for CommandError {
    fn from(_: std::io::Error) -> Self {
        Self::internal("Não foi possível acessar os arquivos do aplicativo.")
    }
}
