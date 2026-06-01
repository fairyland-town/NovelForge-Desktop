// Prevents additional console window on Windows in release
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::process::{Command, Child};
use std::sync::Mutex;
use tauri::Manager;
#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;

struct BackendProcess(Mutex<Option<Child>>);

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .manage(BackendProcess(Mutex::new(None)))
        .setup(|app| {
            // 获取 sidecar 二进制文件路径
            let resource_dir = app.path().resource_dir().unwrap();
            let sidecar_name = if cfg!(target_os = "windows") {
                "novelforge-server-x86_64-pc-windows-msvc.exe"
            } else {
                "novelforge-server-x86_64-apple-darwin"
            };

            // 尝试多个可能的路径（Tauri 打包后会去掉目标三元组后缀）
            let possible_paths = [
                resource_dir.join(sidecar_name),
                resource_dir.join("binaries").join(sidecar_name),
                resource_dir.join("novelforge-server.exe"),
                resource_dir.join("binaries").join("novelforge-server.exe"),
                std::env::current_dir().unwrap().join(sidecar_name),
            ];

            let mut sidecar_path = None;
            for path in &possible_paths {
                if path.exists() {
                    sidecar_path = Some(path.clone());
                    break;
                }
            }

            if let Some(path) = sidecar_path {
                println!("Starting backend sidecar from: {:?}", path);
                let mut cmd = Command::new(&path);
                // Windows: 隐藏后端控制台窗口
                #[cfg(target_os = "windows")]
                cmd.creation_flags(0x08000000); // CREATE_NO_WINDOW
                let child = cmd
                    .spawn()
                    .expect("Failed to start backend sidecar");

                // 存储子进程句柄
                let state = app.state::<BackendProcess>();
                *state.0.lock().unwrap() = Some(child);
                println!("Backend sidecar started successfully");
            } else {
                println!("Warning: Backend sidecar not found in any of these locations:");
                for path in &possible_paths {
                    println!("  - {:?}", path);
                }
                println!("AI generation features will not be available.");
            }

            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
