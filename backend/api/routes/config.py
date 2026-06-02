"""配置管理 API — 前端设置页面调用。

- GET/POST /api/config : LLM 配置
- GET/POST /api/config/storage : 存储路径配置
- GET /api/config/workspaces : 列出所有工作区
"""

import os
import json
import sys
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from data.storage_config import get_storage_config, set_storage_root, get_storage_root

router = APIRouter(prefix="/api/config", tags=["config"])


def _get_writable_dir() -> Path:
    """获取可写目录 — PyInstaller 打包后使用 exe 所在目录。"""
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


def _find_env_file() -> Path:
    """查找 .env 文件：优先找可写目录，再找源码目录。"""
    writable = _get_writable_dir() / ".env"
    if writable.exists():
        return writable
    # 开发环境回退
    dev_env = Path(__file__).resolve().parent.parent.parent / ".env"
    if dev_env.exists():
        return dev_env
    # 都不存在时返回可写目录路径（稍后会创建）
    return writable


ENV_FILE = _find_env_file()


class ConfigUpdate(BaseModel):
    llm_api_key: str | None = None
    llm_base_url: str | None = None
    llm_model_name: str | None = None
    review_enabled: str | None = None  # "True" / "False"


class StorageConfigUpdate(BaseModel):
    storage_root: str


def _read_env() -> dict[str, str]:
    result = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                result[k.strip()] = v.strip()
    return result


def _write_env(data: dict[str, str]):
    # 确保目标目录存在（PyInstaller 打包后 exe 目录一定可写）
    ENV_FILE.parent.mkdir(parents=True, exist_ok=True)

    lines = []
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#") and "=" in stripped:
                k = stripped.split("=", 1)[0].strip()
                if k in data:
                    lines.append(f"{k}={data[k]}")
                    del data[k]
                else:
                    lines.append(line)
            else:
                lines.append(line)
    for k, v in data.items():
        lines.append(f"{k}={v}")
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


@router.get("")
def get_config():
    env = _read_env()
    api_key = env.get("LLM_API_KEY", "")
    if len(api_key) > 8:
        masked = api_key[:4] + "*" * (len(api_key) - 8) + api_key[-4:]
    elif api_key:
        masked = api_key[:2] + "*" * (len(api_key) - 2)
    else:
        masked = ""
    return {
        "llm_api_key_masked": masked,
        "llm_base_url": env.get("LLM_BASE_URL", ""),
        "llm_model_name": env.get("LLM_MODEL_NAME", ""),
        "llm_mock": env.get("LLM_MOCK", "True"),
        "review_enabled": env.get("REVIEW_ENABLED", "True"),
    }


@router.post("")
def update_config(body: ConfigUpdate):
    env = _read_env()
    changed = False
    if body.llm_api_key is not None and body.llm_api_key.strip():
        env["LLM_API_KEY"] = body.llm_api_key.strip()
        env["LLM_MOCK"] = "False"
        changed = True
    if body.llm_base_url is not None and body.llm_base_url.strip():
        env["LLM_BASE_URL"] = body.llm_base_url.strip()
        changed = True
    if body.llm_model_name is not None and body.llm_model_name.strip():
        env["LLM_MODEL_NAME"] = body.llm_model_name.strip()
        changed = True
    if changed:
        _write_env(env)
        try:
            from config.settings import settings
            if body.llm_api_key and body.llm_api_key.strip():
                settings.LLM_API_KEY = body.llm_api_key.strip()
                settings.LLM_MOCK = False
            if body.llm_base_url and body.llm_base_url.strip():
                settings.LLM_BASE_URL = body.llm_base_url.strip()
            if body.llm_model_name and body.llm_model_name.strip():
                settings.LLM_MODEL_NAME = body.llm_model_name.strip()
        except Exception:
            pass
    return {"ok": True, "changed": changed}


class ReviewToggleUpdate(BaseModel):
    review_enabled: bool


@router.post("/review_toggle")
def toggle_review(body: ReviewToggleUpdate):
    """切换章节审核开关。"""
    env = _read_env()
    env["REVIEW_ENABLED"] = str(body.review_enabled)
    _write_env(env)
    try:
        from config.settings import settings
        settings.REVIEW_ENABLED = body.review_enabled
    except Exception:
        pass
    return {"ok": True, "review_enabled": body.review_enabled}


# ── 存储路径配置 ─────────────────────────────────


@router.get("/storage")
def get_storage():
    """获取当前存储配置。"""
    return get_storage_config()


@router.post("/storage")
def update_storage(body: StorageConfigUpdate):
    """修改存储根目录。"""
    if not body.storage_root.strip():
        raise HTTPException(status_code=400, detail="存储路径不能为空")
    try:
        new_root = set_storage_root(body.storage_root.strip())
        return {"ok": True, "storage_root": str(new_root)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"设置存储路径失败: {exc}") from exc


# ── 工作区列表 ─────────────────────────────────


@router.get("/workspaces")
def list_workspaces():
    """列出后端所有工作区（用于前端迁移旧数据）。

    目录结构：{storage_root}/{project_name}/{novel_title}/current_draft.json
    """
    result = []
    storage_root = get_storage_root()
    if not storage_root.exists():
        return {"workspaces": result}

    for project_dir in storage_root.iterdir():
        if not project_dir.is_dir():
            continue
        # 跳过隐藏文件
        if project_dir.name.startswith("."):
            continue

        # 扫描项目下的小说子目录
        for novel_dir in project_dir.iterdir():
            if not novel_dir.is_dir():
                continue
            draft_file = novel_dir / "current_draft.json"
            if not draft_file.exists():
                continue
            try:
                with open(draft_file, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                data = raw.get("data", raw)
                title = data.get("novel_title", "")
                style = data.get("style")
                genre = style.get("genre", "") if style else ""
                step = data.get("step", 0)
                chars = len(data.get("characters", []))
                chapters = len(data.get("chapters", []))
                if title or genre or chars > 0 or chapters > 0:
                    result.append({
                        "passkey": project_dir.name,
                        "novel_title": title or novel_dir.name,
                        "genre": genre,
                        "step": step,
                        "characters": chars,
                        "chapters": chapters,
                    })
            except Exception:
                continue

        # 兼容旧结构：项目根目录下直接有 current_draft.json
        legacy_draft = project_dir / "current_draft.json"
        if legacy_draft.exists() and not any(
            r["passkey"] == project_dir.name for r in result
        ):
            try:
                with open(legacy_draft, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                data = raw.get("data", raw)
                title = data.get("novel_title", "")
                style = data.get("style")
                genre = style.get("genre", "") if style else ""
                step = data.get("step", 0)
                chars = len(data.get("characters", []))
                chapters = len(data.get("chapters", []))
                result.append({
                    "passkey": project_dir.name,
                    "novel_title": title,
                    "genre": genre,
                    "step": step,
                    "characters": chars,
                    "chapters": chapters,
                })
            except Exception:
                continue

    return {"workspaces": result}
