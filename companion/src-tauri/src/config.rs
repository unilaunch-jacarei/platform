use std::fs;
use std::io::Write;
#[cfg(unix)]
use std::os::unix::fs::OpenOptionsExt;
use std::path::PathBuf;

use serde::{Deserialize, Serialize};
use tauri::{AppHandle, Manager};
use url::Url;

use crate::error::CommandError;

const SETTINGS_FILE: &str = "settings.json";

fn default_platform_url() -> String {
    std::env::var("COMPANION_PLATFORM_URL")
        .ok()
        .filter(|value| !value.trim().is_empty())
        .or_else(|| option_env!("COMPANION_PLATFORM_URL").map(str::to_string))
        .unwrap_or_else(|| "http://localhost:5173".to_string())
}

#[derive(Debug, Clone, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub struct AppConfig {
    pub platform_url: String,
    #[serde(default)]
    pub capture_permission_granted: bool,
}

impl Default for AppConfig {
    fn default() -> Self {
        Self {
            platform_url: default_platform_url(),
            capture_permission_granted: false,
        }
    }
}

fn settings_path(app: &AppHandle) -> Result<PathBuf, CommandError> {
    let directory = app
        .path()
        .app_config_dir()
        .map_err(|_| CommandError::internal("Diretório de configuração indisponível."))?;
    Ok(directory.join(SETTINGS_FILE))
}

pub fn load(app: &AppHandle) -> AppConfig {
    let Ok(path) = settings_path(app) else {
        return AppConfig::default();
    };
    let Ok(raw) = fs::read(&path) else {
        return AppConfig::default();
    };
    if raw.len() > 16 * 1024 {
        return AppConfig::default();
    }

    let Ok(mut parsed) = serde_json::from_slice::<AppConfig>(&raw) else {
        return AppConfig::default();
    };

    if normalize_platform_url(&parsed.platform_url).is_err() {
        parsed.platform_url = default_platform_url();
    }
    parsed
}

pub fn save(app: &AppHandle, config: &AppConfig) -> Result<(), CommandError> {
    let path = settings_path(app)?;
    let parent = path
        .parent()
        .ok_or_else(|| CommandError::internal("Diretório de configuração inválido."))?;
    fs::create_dir_all(parent)?;

    let payload = serde_json::to_vec_pretty(config)
        .map_err(|_| CommandError::internal("Não foi possível serializar as configurações."))?;

    let temporary = path.with_extension("json.tmp");
    let mut options = fs::OpenOptions::new();
    options.write(true).create(true).truncate(true);
    #[cfg(unix)]
    options.mode(0o600);
    let mut handle = options.open(&temporary)?;
    handle.write_all(&payload)?;
    handle.flush()?;
    drop(handle);

    // Em Windows, rename não substitui um arquivo existente.
    if fs::rename(&temporary, &path).is_err() {
        let _ = fs::remove_file(&path);
        fs::rename(&temporary, &path)?;
    }
    Ok(())
}

/// Valida e normaliza a origem pública do Platform.
///
/// HTTP só é aceito para loopback (desenvolvimento); produção exige HTTPS.
pub fn normalize_platform_url(value: &str) -> Result<String, CommandError> {
    let trimmed = value.trim();
    if trimmed.is_empty() {
        return Err(CommandError::validation("Informe o endereço do Platform."));
    }
    if trimmed.len() > 500 {
        return Err(CommandError::validation(
            "Endereço do Platform muito longo.",
        ));
    }

    let parsed = Url::parse(trimmed)?;
    if !matches!(parsed.scheme(), "http" | "https") {
        return Err(CommandError::validation(
            "O endereço do Platform deve usar http ou https.",
        ));
    }
    if !parsed.username().is_empty() || parsed.password().is_some() {
        return Err(CommandError::validation(
            "O endereço do Platform não pode conter credenciais.",
        ));
    }
    if parsed.query().is_some() || parsed.fragment().is_some() {
        return Err(CommandError::validation(
            "O endereço do Platform não pode conter parâmetros.",
        ));
    }
    if parsed.path() != "/" && !parsed.path().is_empty() {
        return Err(CommandError::validation(
            "Informe apenas a origem do Platform, sem caminhos.",
        ));
    }

    let host = parsed
        .host_str()
        .ok_or_else(|| CommandError::validation("Endereço do Platform sem host."))?;

    if parsed.scheme() == "http" && !is_loopback_host(host) {
        return Err(CommandError::validation(
            "Por segurança, use HTTPS. HTTP só é permitido em localhost.",
        ));
    }

    Ok(parsed.origin().ascii_serialization())
}

fn is_loopback_host(host: &str) -> bool {
    matches!(host, "localhost" | "127.0.0.1" | "[::1]" | "::1") || host.ends_with(".localhost")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn accepts_https_origins() {
        assert_eq!(
            normalize_platform_url("https://platform.example.com/").unwrap(),
            "https://platform.example.com"
        );
        assert_eq!(
            normalize_platform_url("https://platform.example.com:8443").unwrap(),
            "https://platform.example.com:8443"
        );
    }

    #[test]
    fn accepts_http_only_on_loopback() {
        assert_eq!(
            normalize_platform_url("http://localhost:5173").unwrap(),
            "http://localhost:5173"
        );
        assert_eq!(
            normalize_platform_url("http://127.0.0.1:8080/").unwrap(),
            "http://127.0.0.1:8080"
        );
    }

    #[test]
    fn rejects_insecure_or_ambiguous_urls() {
        for value in [
            "http://platform.example.com",
            "ftp://platform.example.com",
            "https://user:pass@platform.example.com",
            "https://platform.example.com/app",
            "https://platform.example.com?token=1",
            "https://platform.example.com#fragment",
            "",
        ] {
            assert!(normalize_platform_url(value).is_err(), "{value}");
        }
    }

    #[test]
    fn retains_server_url_from_legacy_settings() {
        let config: AppConfig = serde_json::from_str(
            r#"{"platformUrl":"https://platform.example.com","captureIntervalSeconds":3600}"#,
        )
        .unwrap();
        assert_eq!(
            serde_json::to_value(config).unwrap(),
            serde_json::json!({
                "platformUrl": "https://platform.example.com",
                "capturePermissionGranted": false
            })
        );
    }

    #[test]
    fn restores_capture_permission_granted_from_settings() {
        let config: AppConfig = serde_json::from_str(
            r#"{"platformUrl":"https://platform.example.com","capturePermissionGranted":true}"#,
        )
        .unwrap();
        assert!(config.capture_permission_granted);
        assert_eq!(
            serde_json::to_value(&config).unwrap()["capturePermissionGranted"],
            serde_json::Value::Bool(true)
        );
    }

    #[test]
    fn default_config_is_valid() {
        let config = AppConfig::default();
        assert!(normalize_platform_url(&config.platform_url).is_ok());
        assert!(!config.capture_permission_granted);
    }
}
