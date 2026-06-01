"""存储配置管理 — 可自定义小说数据存储根目录。

配置文件位置：{可写目录}/.storage_config.json
格式：{"storage_root": "D:\\小说数据", "updated_at": "2026-05-29T12:00:00Z"}

默认存储路径：~/Documents/NovelForge/workspaces
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def _get_writable_dir() -> Path:
    """获取可写目录 — PyInstaller 打包后使用 exe 所在目录。"""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


# 配置文件优先放可写目录
_CONFIG_DIR = _get_writable_dir()
_CONFIG_FILE = _CONFIG_DIR / ".storage_config.json"

# 默认存储根目录 = 用户文档目录/NovelForge/workspaces
_DEFAULT_STORAGE_ROOT = Path.home() / "Documents" / "NovelForge" / "workspaces"


def get_storage_root() -> Path:
    """获取存储根目录。

    优先级：
    1. .storage_config.json 中配置的路径
    2. 默认路径 backend/data/workspaces
    """
    if _CONFIG_FILE.exists():
        try:
            data = json.loads(_CONFIG_FILE.read_text(encoding="utf-8"))
            root = data.get("storage_root", "")
            if root:
                p = Path(root)
                p.mkdir(parents=True, exist_ok=True)
                return p
        except (json.JSONDecodeError, OSError):
            pass
    # 默认路径
    _DEFAULT_STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
    return _DEFAULT_STORAGE_ROOT


def set_storage_root(path: str) -> Path:
    """设置存储根目录并持久化到配置文件。

    Args:
        path: 新的存储根目录路径

    Returns:
        解析后的 Path 对象
    """
    p = Path(path).resolve()
    p.mkdir(parents=True, exist_ok=True)

    config = {}
    if _CONFIG_FILE.exists():
        try:
            config = json.loads(_CONFIG_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass

    config["storage_root"] = str(p)
    config["updated_at"] = datetime.now(timezone.utc).isoformat()

    _CONFIG_FILE.write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return p


def get_storage_config() -> dict:
    """获取完整存储配置（供 API 返回）。"""
    root = get_storage_root()
    return {
        "storage_root": str(root),
        "is_default": not _CONFIG_FILE.exists() or not _read_configured_root(),
        "config_file": str(_CONFIG_FILE),
    }


def _read_configured_root() -> str:
    """读取配置文件中的路径（不使用默认值）。"""
    if _CONFIG_FILE.exists():
        try:
            data = json.loads(_CONFIG_FILE.read_text(encoding="utf-8"))
            return data.get("storage_root", "")
        except (json.JSONDecodeError, OSError):
            pass
    return ""
