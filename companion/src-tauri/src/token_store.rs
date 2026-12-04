use keyring::Entry;

const SERVICE: &str = "org.unilaunch.platform.companion";
const ACCOUNT: &str = "session-token";

fn entry() -> Result<Entry, keyring::Error> {
    Entry::new(SERVICE, ACCOUNT)
}

/// Recupera o token do cofre do sistema operacional.
pub fn load() -> Option<String> {
    entry()
        .ok()
        .and_then(|entry| entry.get_password().ok())
        .filter(|token| token.len() >= 20 && token.len() <= 4096)
}

/// Persiste o token no cofre. Retorna ``false`` quando o SO não oferece suporte,
/// caso em que a sessão permanece apenas em memória.
pub fn save(token: &str) -> bool {
    entry().and_then(|entry| entry.set_password(token)).is_ok()
}

pub fn delete() {
    if let Ok(entry) = entry() {
        let _ = entry.delete_credential();
    }
}
