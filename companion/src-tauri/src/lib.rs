mod api;
mod capture;
mod commands;
mod config;
mod error;
mod session;
mod state;
mod token_store;
mod tray;

use tauri::{Manager, WindowEvent};

use crate::state::AppState;

pub fn run() {
    tauri::Builder::default()
        .setup(|app| {
            let config = config::load(app.handle());
            let state = AppState::new(config)?;
            app.manage(state);

            if let Err(error) = tray::setup(app.handle()) {
                eprintln!("Não foi possível criar o ícone da bandeja: {error}");
            }

            let handle = app.handle().clone();
            if let Some(window) = app.get_webview_window("main") {
                window.on_window_event(move |event| {
                    if let WindowEvent::CloseRequested { api, .. } = event {
                        api.prevent_close();
                        session::request_shutdown(&handle);
                    }
                });
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            commands::bootstrap,
            commands::login,
            commands::logout,
            commands::verify_capture_permission,
            commands::get_workspace,
            commands::start_work,
            commands::stop_work,
            commands::evaluate_badges,
            commands::get_active_session,
            commands::get_app_version,
        ])
        .run(tauri::generate_context!())
        .expect("erro ao iniciar o Platform Companion");
}
