use tauri::menu::{Menu, MenuItem};
use tauri::tray::TrayIconBuilder;
use tauri::{AppHandle, Listener, Manager};

use crate::session;
use crate::state::AppState;

const IDLE: &str = "Sem trabalho em andamento";

pub fn setup(app: &AppHandle) -> Result<(), Box<dyn std::error::Error>> {
    let icon = app
        .default_window_icon()
        .cloned()
        .ok_or("Ícone do Companion indisponível")?;
    let status = MenuItem::new(app, IDLE, false, None::<&str>)?;
    let open = MenuItem::with_id(app, "tray-open", "Abrir Companion", true, None::<&str>)?;
    let exit = MenuItem::with_id(app, "tray-exit", "Fechar Companion", true, None::<&str>)?;
    let menu = Menu::with_items(app, &[&status, &open, &exit])?;

    TrayIconBuilder::with_id("platform-companion")
        .icon(icon)
        .tooltip("Platform Companion")
        .menu(&menu)
        .on_menu_event(|app, event| match event.id().as_ref() {
            "tray-open" => {
                if let Some(window) = app.get_webview_window("main") {
                    let _ = window.show();
                    let _ = window.unminimize();
                    let _ = window.set_focus();
                }
            }
            "tray-exit" => session::request_shutdown(app),
            _ => {}
        })
        .build(app)?;

    let handle = app.clone();
    app.listen("work-updated", move |_| {
        let handle = handle.clone();
        let status = status.clone();
        tauri::async_runtime::spawn(async move {
            let state = handle.state::<AppState>();
            let work = state.work.lock().await;
            let text = match work.as_ref() {
                Some(active) if active.capture_unavailable => "Captura desativada nesta sessão",
                Some(_) => "Captura de tela ativa",
                None => IDLE,
            };
            let _ = status.set_text(text);
        });
    });

    Ok(())
}
