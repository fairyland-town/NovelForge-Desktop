"""NovelForge 后端入口 — 供 PyInstaller 打包使用。"""

import sys
import os
from pathlib import Path

# 确保打包后的 .exe 能找到同目录下的模块
if getattr(sys, 'frozen', False):
    # PyInstaller 打包后的路径
    base_dir = Path(sys.executable).parent
else:
    base_dir = Path(__file__).parent

# 将 backend 目录加入 sys.path
sys.path.insert(0, str(base_dir))

# 切换工作目录到 backend（确保 .env 和 data 目录正确）
os.chdir(base_dir)

# PyInstaller 打包后，确保 exe 目录下有 data/workspaces 目录
if getattr(sys, 'frozen', False):
    (base_dir / "data" / "workspaces").mkdir(parents=True, exist_ok=True)

# 加载 .env 文件到环境变量（确保 PyInstaller 打包后也能正确加载）
def _load_env_file():
    """按优先级查找并加载 .env 文件。"""
    candidates = [
        Path(__file__).parent.parent / ".env",           # 项目根目录（优先）
        base_dir / ".env",                              # sidecar 同目录（打包后）
        Path(__file__).parent / ".env",                  # 源码 backend 目录（兜底）
    ]
    # PyInstaller 打包时会把 .env 放到 _MEIPASS
    if getattr(sys, '_MEIPASS', None):
        meipass_env = Path(sys._MEIPASS) / ".env"
        candidates.insert(0, meipass_env)
        # 首次启动：把打包的 .env 模板复制到 exe 目录（可写位置）
        target_env = base_dir / ".env"
        if meipass_env.exists() and not target_env.exists():
            import shutil
            shutil.copy2(meipass_env, target_env)
            print(f"[run_server] Copied .env template to: {target_env}")

    for env_path in candidates:
        if env_path.exists():
            with open(env_path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, _, value = line.partition("=")
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    if key and key not in os.environ:  # 不覆盖已有环境变量
                        os.environ[key] = value
            print(f"[run_server] Loaded .env from: {env_path}")
            return
    print(f"[run_server] WARNING: No .env file found, using defaults")

_load_env_file()

import uvicorn

if __name__ == '__main__':
    uvicorn.run(
        'api.main:app',
        host='127.0.0.1',
        port=8099,
        log_level='info',
    )
