// Prevents additional console window on Windows in release
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::net::TcpStream;
use std::process::{Command, Child};
use std::sync::Mutex;
use tauri::Manager;
#[cfg(target_os = "windows")]
use std::os::windows::process::CommandExt;

/// 检查后端端口是否已被占用（即已有服务在运行）
fn is_backend_running() -> bool {
    TcpStream::connect("127.0.0.1:8099").is_ok()
}

/// 尝试杀死占用 8099 端口的残留进程（上次未正常退出的孤儿 sidecar）
fn kill_process_on_port(port: u16) {
    #[cfg(target_os = "windows")]
    {
        // netstat 找到占用端口的 PID，然后 taskkill 强杀
        let output = Command::new("cmd")
            .args(["/C", &format!("netstat -ano | findstr :{} | findstr LISTENING", port)])
            .creation_flags(0x08000000) // CREATE_NO_WINDOW
            .output();

        if let Ok(out) = output {
            let text = String::from_utf8_lossy(&out.stdout);
            for line in text.lines() {
                // 每行格式: TCP  127.0.0.1:8099  0.0.0.0:0  LISTENING  12345
                if let Some(pid_str) = line.split_whitespace().last() {
                    if let Ok(pid) = pid_str.trim().parse::<u32>() {
                        if pid > 0 {
                            println!("Killing stale backend process on port {} (PID: {})", port, pid);
                            let _ = Command::new("taskkill")
                                .args(["/F", "/PID", &pid.to_string()])
                                .creation_flags(0x08000000)
                                .output();
                        }
                    }
                }
            }
        }
    }

    #[cfg(not(target_os = "windows"))]
    {
        let output = Command::new("sh")
            .args(["-c", &format!("lsof -ti :{}", port)])
            .output();

        if let Ok(out) = output {
            let text = String::from_utf8_lossy(&out.stdout);
            for pid_str in text.lines() {
                if let Ok(pid) = pid_str.trim().parse::<u32>() {
                    if pid > 0 {
                        println!("Killing stale backend process on port {} (PID: {})", port, pid);
                        let _ = Command::new("kill").args(["-9", &pid.to_string()]).output();
                    }
                }
            }
        }
    }
}

struct BackendProcess(Mutex<Option<Child>>);

impl Drop for BackendProcess {
    fn drop(&mut self) {
        if let Ok(mut guard) = self.0.lock() {
            if let Some(mut child) = guard.take() {
                println!("Killing backend sidecar (PID: {:?})", child.id());
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_fs::init())
        .manage(BackendProcess(Mutex::new(None)))
        .setup(|app| {
            // 先检查 sidecar 是否存在，决定后续行为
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

            if sidecar_path.is_none() {
                // sidecar 不存在：如果后端已在运行则直接使用，否则跳过
                if is_backend_running() {
                    println!("Backend sidecar not found, but backend is already running on port 8099 — using it.");
                } else {
                    println!("Warning: Backend sidecar not found and no backend running on port 8099.");
                    println!("  Please start the backend manually: cd backend && python run_server.py");
                }
                return Ok(());
            }

            // sidecar 存在：如果端口被占用，清理残留进程后启动 sidecar
            if is_backend_running() {
                println!("Port 8099 occupied, attempting to kill stale backend...");
                kill_process_on_port(8099);
                std::thread::sleep(std::time::Duration::from_millis(500));
                if is_backend_running() {
                    println!("Port 8099 still occupied after cleanup, skipping sidecar");
                    return Ok(());
                }
            }

            let path = sidecar_path.unwrap();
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

            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
