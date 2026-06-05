"""草稿箱管理器 — 物理文件持久化 current_draft.json。

职责：
- save(draft_data, workspace, novel_title): 将整本书的快照写入磁盘（带 metadata 包裹）
- load(workspace, novel_title): 从磁盘读取 current_draft.json，若文件不存在返回 None
- delete(workspace, novel_title): 小说正式完结时删除草稿文件
- exists(workspace, novel_title): 检查草稿文件是否存在

数据隔离：
- 存储根目录可通过 storage_config 配置
- 目录结构：{storage_root}/{workspace}/{novel_title}/
- 每本小说以书名为子文件夹隔离，旧数据保留不覆盖
"""

import json
import logging
from pathlib import Path

from data.local_json_driver import LocalJsonDriver
from data.storage_config import get_storage_root
from data.storage_driver import StorageDriver

logger = logging.getLogger(__name__)


def _create_driver() -> StorageDriver:
    """创建本地存储驱动实例。"""
    return LocalJsonDriver()


# 全局默认驱动实例（惰性初始化）
_driver: StorageDriver | None = None


def _get_driver() -> StorageDriver:
    """获取全局驱动实例（单例惰性加载）。"""
    global _driver
    if _driver is None:
        _driver = _create_driver()
    return _driver


def _resolve_novel_dir(workspace: str, novel_title: str = "") -> Path:
    """解析小说数据目录路径。

    路径结构：{storage_root}/{workspace}/{novel_title}/
    如果 novel_title 为空，回退到 {storage_root}/{workspace}/
    """
    root = get_storage_root()
    if workspace:
        if novel_title:
            return root / workspace / novel_title
        return root / workspace
    return root


def _resolve_draft_path(workspace: str, novel_title: str = "") -> Path:
    """根据 workspace 和 novel_title 解析草稿文件路径。"""
    return _resolve_novel_dir(workspace, novel_title) / "current_draft.json"


def _ensure_dir(workspace: str = "", novel_title: str = "") -> None:
    """确保数据目录存在。"""
    novel_dir = _resolve_novel_dir(workspace, novel_title)
    novel_dir.mkdir(parents=True, exist_ok=True)


def _update_project_meta(workspace: str, novel_title: str) -> None:
    """更新项目元数据，记录当前活跃小说。"""
    if not workspace or not novel_title:
        return
    root = get_storage_root()
    meta_path = root / workspace / ".project_meta.json"
    meta = {}
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    meta["current_novel"] = novel_title
    # 确保 novel_list 中包含当前小说
    novel_list = meta.get("novel_list", [])
    if novel_title not in novel_list:
        novel_list.append(novel_title)
    meta["novel_list"] = novel_list
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def get_current_novel(workspace: str) -> str:
    """获取项目当前活跃的小说标题。"""
    if not workspace:
        return ""
    root = get_storage_root()
    meta_path = root / workspace / ".project_meta.json"
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            return meta.get("current_novel", "")
        except (json.JSONDecodeError, OSError):
            pass
    return ""


def save(draft_data: dict, workspace: str = "", novel_title: str = "") -> None:
    """将整本书的快照写入 current_draft.json（带 metadata 包裹）。

    Args:
        draft_data: 从前端接收的完整小说进度数据
        workspace: 工作区标识（项目名），用于数据隔离
        novel_title: 小说标题，用于创建子文件夹
    """
    _ensure_dir(workspace, novel_title)
    _update_project_meta(workspace, novel_title)
    try:
        _get_driver().save_draft(draft_data, workspace, novel_title)
        draft_path = _resolve_draft_path(workspace, novel_title)
        if draft_path.exists():
            size_kb = draft_path.stat().st_size / 1024
            logger.info("草稿箱存档成功: %s (%.1f KB)", draft_path, size_kb)
    except OSError as exc:
        logger.exception("草稿箱写入失败: %s", exc)
        raise RuntimeError(f"草稿箱写入失败: {exc}") from exc


def load(workspace: str = "", novel_title: str = "") -> dict | None:
    """从磁盘读取 current_draft.json。

    Args:
        workspace: 工作区标识（项目名），用于数据隔离
        novel_title: 小说标题，用于定位子文件夹

    Returns:
        草稿数据 dict，若文件不存在返回 None。
    """
    draft_path = _resolve_draft_path(workspace, novel_title)
    if not draft_path.exists():
        logger.info("未发现草稿文件: %s", draft_path)
        return None
    try:
        data = _get_driver().load_draft(workspace, novel_title)
        if data is not None:
            logger.info("草稿箱加载成功: %s", draft_path)
            _migrate_chapters_if_needed(data, workspace, novel_title)
        else:
            logger.info("草稿箱加载返回空: %s", draft_path)
        return data
    except (json.JSONDecodeError, OSError) as exc:
        logger.exception("草稿箱读取失败，视为无草稿: %s", exc)
        return None


def _migrate_chapters_if_needed(data: dict, workspace: str, novel_title: str = "") -> None:
    """检测旧格式草稿（chapters 含内联 content），自动拆分为按章文件。"""
    chapters = data.get("chapters")
    if not chapters or not isinstance(chapters, list):
        return

    has_inline_content = any(
        isinstance(ch, dict) and ch.get("content") and len(ch["content"]) > 0
        for ch in chapters
    )
    if not has_inline_content:
        return

    logger.info("检测到旧格式草稿（chapters 含内联 content），开始自动迁移...")

    driver = _get_driver()
    migrated_count = 0
    for ch in chapters:
        if not isinstance(ch, dict):
            continue
        chapter_number = ch.get("chapter_number")
        if chapter_number is None:
            continue
        driver.save_chapter(chapter_number, ch, workspace, novel_title)
        migrated_count += 1

    for ch in chapters:
        if isinstance(ch, dict) and "content" in ch:
            ch["content"] = ""

    _ensure_dir(workspace, novel_title)
    driver.save_draft(data, workspace, novel_title)
    logger.info("旧格式草稿迁移完成: %d 个章节已拆分为独立文件", migrated_count)


def delete(workspace: str = "", novel_title: str = "") -> None:
    """小说正式完结时删除 current_draft.json。"""
    try:
        draft_path = _resolve_draft_path(workspace, novel_title)
        if draft_path.exists():
            draft_path.unlink()
            logger.info("草稿箱已删除（小说完结）: %s", draft_path)
    except OSError as exc:
        logger.exception("草稿箱删除失败: %s", exc)


def delete_workspace(workspace: str) -> None:
    """删除整个工作区目录（物理文件彻底清除）。"""
    import shutil
    from data.storage_config import get_storage_root
    ws_dir = get_storage_root() / workspace
    if ws_dir.exists():
        shutil.rmtree(ws_dir)
        logger.info("工作区目录已彻底删除: %s", ws_dir)


def exists(workspace: str = "", novel_title: str = "") -> bool:
    """检查是否存在草稿文件。"""
    return _resolve_draft_path(workspace, novel_title).exists()


# ── 按章存取（百万字长篇核心） ─────────────────────────

def save_chapter(chapter_number: int, chapter_data: dict, workspace: str = "", novel_title: str = "") -> None:
    """保存单章正文到独立文件。"""
    _ensure_dir(workspace, novel_title)
    try:
        _get_driver().save_chapter(chapter_number, chapter_data, workspace, novel_title)
        logger.info("章节存档成功: 第%d章 (workspace=%s, novel=%s)", chapter_number, workspace, novel_title)
    except OSError as exc:
        logger.exception("章节存档失败: %s", exc)
        raise RuntimeError(f"章节存档失败: {exc}") from exc


def load_chapter(chapter_number: int, workspace: str = "", novel_title: str = "") -> dict | None:
    """加载单章正文。"""
    try:
        return _get_driver().load_chapter(chapter_number, workspace, novel_title)
    except (json.JSONDecodeError, OSError) as exc:
        logger.exception("章节读取失败: %s", exc)
        return None


def delete_chapter(chapter_number: int, workspace: str = "", novel_title: str = "") -> None:
    """删除单章正文文件。"""
    try:
        _get_driver().delete_chapter(chapter_number, workspace, novel_title)
    except OSError as exc:
        logger.exception("章节删除失败: %s", exc)


def export_chapter_to_txt(chapter_number: int, chapter_data: dict, workspace: str = "", novel_title: str = "") -> None:
    """手动导出章节为 txt 文件（用户明确请求时调用）。"""
    try:
        _get_driver().export_chapter_to_txt(chapter_number, chapter_data, workspace, novel_title)
        logger.info("章节 TXT 导出成功: 第%d章 (workspace=%s, novel=%s)", chapter_number, workspace, novel_title)
    except Exception as exc:
        logger.exception("章节 TXT 导出失败: %s", exc)
        raise RuntimeError(f"章节 TXT 导出失败: {exc}") from exc


def list_chapters(workspace: str = "", novel_title: str = "") -> list[dict]:
    """获取所有章节的元数据列表（不含 content）。"""
    try:
        return _get_driver().list_chapters(workspace, novel_title)
    except (json.JSONDecodeError, OSError) as exc:
        logger.exception("章节列表读取失败: %s", exc)
        return []


def rebuild_chapter_index(workspace: str = "", novel_title: str = "") -> int:
    """重建章节索引缓存，返回章节数。"""
    driver = _get_driver()
    if hasattr(driver, "rebuild_index"):
        return driver.rebuild_index(workspace, novel_title)
    logger.warning("当前存储驱动不支持 rebuild_index")
    return 0


def merge_draft(partial_data: dict, workspace: str = "", novel_title: str = "") -> None:
    """增量合并 — 加载已有草稿，合并变化字段，回写磁盘。"""
    _ensure_dir(workspace, novel_title)
    existing = load(workspace, novel_title) or {}
    existing.update(partial_data)
    try:
        _get_driver().save_draft(existing, workspace, novel_title)
        draft_path = _resolve_draft_path(workspace, novel_title)
        if draft_path.exists():
            size_kb = draft_path.stat().st_size / 1024
            logger.info("增量存档成功: %s (%.1f KB, %d 字段更新)", draft_path, size_kb, len(partial_data))
    except OSError as exc:
        logger.exception("增量存档写入失败: %s", exc)
        raise RuntimeError(f"增量存档写入失败: {exc}") from exc
