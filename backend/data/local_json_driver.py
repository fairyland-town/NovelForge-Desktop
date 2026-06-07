"""本地 JSON 存储驱动 — StorageDriver 的本地文件默认实现。

职责：
- 原子的 JSON 文件读写（先写 tmp 再 rename，防止写入中断导致文件损坏）
- 在 JSON 最外层包裹 metadata 对象（updated_at、device_id、version）
- 原有数据整体放入 data 节点内
- 支持 workspace + novel_title 数据隔离

目录结构：{storage_root}/{workspace}/{novel_title}/
"""

import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any

from config.settings import settings
from data.storage_config import get_storage_root
from data.storage_driver import StorageDriver

logger = logging.getLogger(__name__)

# ── 元数据 key ───────────────────────────────────────────
_META_KEY = "metadata"
_DATA_KEY = "data"


def _now_timestamp() -> str:
    """返回 ISO 格式的当前时间戳字符串。"""
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())


def _novel_dir(workspace: str, novel_title: str = "") -> Path:
    """获取小说数据目录。

    路径：{storage_root}/{workspace}/{novel_title}/
    如果 novel_title 为空，回退到 {storage_root}/{workspace}/
    """
    root = get_storage_root()
    if workspace:
        if novel_title:
            return root / workspace / novel_title
        return root / workspace
    return root


class LocalJsonDriver(StorageDriver):
    """本地 JSON 文件存储驱动。

    以带 metadata 包裹的 JSON 格式持久化到本地文件系统。
    保证原子写入：先写 .json.tmp 临时文件，再 os.replace 覆盖原文件。

    数据隔离：{storage_root}/{workspace}/{novel_title}/
    """

    def __init__(
        self,
        draft_path: Path | None = None,
        ideas_path: Path | None = None,
        event_bus: object | None = None,
    ) -> None:
        # 从环境变量获取设备 ID，默认 local_dev
        self._device_id: str = getattr(settings, "DEVICE_ID", None) or "local_dev"
        self._event_bus = event_bus

    @staticmethod
    def _resolve_draft_path(workspace: str, novel_title: str = "") -> Path:
        """根据 workspace 和 novel_title 解析草稿文件路径。"""
        return _novel_dir(workspace, novel_title) / "current_draft.json"

    @staticmethod
    def _resolve_ideas_path(workspace: str, novel_title: str = "") -> Path:
        """根据 workspace 和 novel_title 解析脑洞文件路径。"""
        return _novel_dir(workspace, novel_title) / "random_ideas.json"

    # ── 元数据工具 ──────────────────────────────────────────

    def _build_metadata(self, existing_version: int = 0) -> dict[str, Any]:
        """构造 metadata 对象。version 基于已有版本自增。"""
        return {
            "updated_at": _now_timestamp(),
            "device_id": self._device_id,
            "version": existing_version + 1,
        }

    def _wrap_with_metadata(
        self,
        payload: Any,
        existing_version: int = 0,
    ) -> dict[str, Any]:
        """将原始数据用 metadata 包裹。"""
        return {
            _META_KEY: self._build_metadata(existing_version),
            _DATA_KEY: payload,
        }

    @staticmethod
    def _extract_data(wrapped: dict[str, Any]) -> Any | None:
        """从带 metadata 包裹的 dict 中提取原始数据。

        兼容旧格式（无 metadata 包裹），确保无缝升级。
        """
        if _META_KEY in wrapped and _DATA_KEY in wrapped:
            return wrapped[_DATA_KEY]
        # 旧格式：直接返回整体
        return wrapped

    @staticmethod
    def _extract_version(wrapped: dict[str, Any]) -> int:
        """从带 metadata 包裹的 dict 中提取 version 号。"""
        meta = wrapped.get(_META_KEY)
        if meta and isinstance(meta, dict):
            return meta.get("version", 0)
        return 0

    # ── 原子写入 ──────────────────────────────────────────

    def _atomic_write(self, path: Path, data: Any) -> None:
        """原子写入 JSON 文件。

        1. 先序列化校验确保无异常
        2. 写入 .json.tmp 临时文件
        3. os.replace 原子覆盖原文件
        """
        # 确保目录存在
        path.parent.mkdir(parents=True, exist_ok=True)

        serialized = json.dumps(
            data,
            ensure_ascii=False,
            default=str,  # Pydantic / datetime 等类型兜底
            indent=2,
        )
        tmp_path = path.with_suffix(".json.tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(serialized)
        os.replace(tmp_path, path)
        logger.info("原子写入成功: %s (%.1f KB)", path, len(serialized) / 1024)

    def _atomic_read(self, path: Path) -> Any | None:
        """读取 JSON 文件，若不存在返回 None。"""
        if not path.exists():
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError) as exc:
            logger.exception("读取 JSON 失败: %s — %s", path, exc)
            return None

    # ── 公开接口实现 ──────────────────────────────────────

    def save_draft(self, data: dict[str, Any], workspace: str = "", novel_title: str = "") -> None:
        """持久化整本书的快照，外层包裹 metadata。"""
        draft_path = self._resolve_draft_path(workspace, novel_title)
        draft_path.parent.mkdir(parents=True, exist_ok=True)
        existing = self._atomic_read(draft_path)
        old_version = self._extract_version(existing) if existing else 0
        wrapped = self._wrap_with_metadata(data, old_version)
        self._atomic_write(draft_path, wrapped)

    def load_draft(self, workspace: str = "", novel_title: str = "") -> dict[str, Any] | None:
        """从本地 JSON 文件恢复草稿，兼容旧格式。"""
        draft_path = self._resolve_draft_path(workspace, novel_title)
        wrapped = self._atomic_read(draft_path)
        if wrapped is None:
            return None
        return self._extract_data(wrapped)

    # ── 内部工具 ───────────────────────────────────────

    def read_wrapped_draft(self, workspace: str = "", novel_title: str = "") -> dict[str, Any] | None:
        """读取本地草稿的完整包裹（含 metadata）。"""
        return self._atomic_read(self._resolve_draft_path(workspace, novel_title))

    def write_wrapped_draft(self, wrapped: dict[str, Any], workspace: str = "", novel_title: str = "") -> None:
        """直接写入完整包裹到草稿文件。"""
        draft_path = self._resolve_draft_path(workspace, novel_title)
        draft_path.parent.mkdir(parents=True, exist_ok=True)
        self._atomic_write(draft_path, wrapped)

    def save_ideas(self, data: list[dict[str, Any]], workspace: str = "", novel_title: str = "") -> None:
        """持久化脑洞灵感库，外层包裹 metadata。"""
        ideas_path = self._resolve_ideas_path(workspace, novel_title)
        ideas_path.parent.mkdir(parents=True, exist_ok=True)
        existing = self._atomic_read(ideas_path)
        old_version = self._extract_version(existing) if existing else 0
        wrapped = self._wrap_with_metadata(data, old_version)
        self._atomic_write(ideas_path, wrapped)

    def load_ideas(self, workspace: str = "", novel_title: str = "") -> list[dict[str, Any]] | None:
        """从本地 JSON 文件恢复脑洞列表，兼容旧格式。"""
        ideas_path = self._resolve_ideas_path(workspace, novel_title)
        wrapped = self._atomic_read(ideas_path)
        if wrapped is None:
            return None
        result = self._extract_data(wrapped)
        if not isinstance(result, list):
            logger.warning("random_ideas.json 数据格式异常，预期 list 但得到 %s", type(result))
            return None
        return result

    # ── 按章存取（百万字长篇核心） ─────────────────────────

    @staticmethod
    def _chapters_dir(workspace: str, novel_title: str = "") -> Path:
        """获取章节目录路径：{storage_root}/{workspace}/{novel_title}/chapters/"""
        return _novel_dir(workspace, novel_title) / "chapters"

    @staticmethod
    def _chapter_path(workspace: str, chapter_number: int, novel_title: str = "") -> Path:
        """获取单章文件路径。"""
        return LocalJsonDriver._chapters_dir(workspace, novel_title) / f"chapter_{chapter_number:04d}.json"

    # ── TXT 自动导出（每章生成后自动导出可阅读的 txt 文件） ──

    @staticmethod
    def _txt_dir(workspace: str, novel_title: str = "") -> Path:
        """获取 txt 导出目录：{storage_root}/{workspace}/{novel_title}/txt/"""
        return _novel_dir(workspace, novel_title) / "txt"

    @staticmethod
    def _sanitize_filename(name: str) -> str:
        """清理文件名中的非法字符（Windows / macOS / Linux 兼容）。"""
        # 移除 Windows 和 Unix 文件名中不允许的字符
        cleaned = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '', name)
        # 去除首尾空格和点
        cleaned = cleaned.strip(' .')
        # 截断过长的文件名（保留 80 字符，防止路径超长）
        if len(cleaned) > 80:
            cleaned = cleaned[:80].rstrip()
        return cleaned or "未命名"

    def _export_txt(self, chapter_number: int, data: dict[str, Any], workspace: str, novel_title: str) -> None:
        """将章节正文导出为 txt 文件，方便直接阅读。"""
        content = data.get("content", "")
        if not content:
            return  # 无正文，跳过

        txt_dir = self._txt_dir(workspace, novel_title)
        txt_dir.mkdir(parents=True, exist_ok=True)

        title = data.get("title", "")
        # 文件名：第0001章_标题.txt
        safe_title = self._sanitize_filename(title)
        filename = f"第{chapter_number:04d}章_{safe_title}.txt"
        txt_path = txt_dir / filename

        # 文件内容：章节标题 + 空行 + 正文
        header = f"第{chapter_number}章 {title}" if title else f"第{chapter_number}章"
        txt_content = f"{header}\n\n{content}"

        # 原子写入（先写 tmp 再 rename，防止写入中断产生残文件）
        tmp_path = txt_path.with_suffix('.txt.tmp')
        try:
            tmp_path.write_text(txt_content, encoding='utf-8')
            os.replace(str(tmp_path), str(txt_path))
            logger.info("TXT 导出成功: %s", txt_path)
        except OSError as exc:
            logger.warning("TXT 导出失败: %s", exc)
            # 清理可能残留的 tmp 文件
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass

    def _delete_txt(self, chapter_number: int, workspace: str, novel_title: str) -> None:
        """删除章节对应的 txt 导出文件（匹配章节号前缀）。

        兼容两种命名格式：
        - 新格式：第0001章_标题.txt
        - 旧格式：0001_标题.txt
        """
        txt_dir = self._txt_dir(workspace, novel_title)
        if not txt_dir.exists():
            return
        new_prefix = f"第{chapter_number:04d}章_"
        old_prefix = f"{chapter_number:04d}_"
        for f in txt_dir.iterdir():
            if f.suffix == '.txt' and (f.name.startswith(new_prefix) or f.name.startswith(old_prefix)):
                try:
                    f.unlink()
                    logger.info("TXT 已删除: %s", f)
                except OSError as exc:
                    logger.warning("TXT 删除失败: %s", exc)

    @staticmethod
    def _index_path(workspace: str, novel_title: str = "") -> Path:
        """获取章节索引文件路径。"""
        return LocalJsonDriver._chapters_dir(workspace, novel_title) / ".chapter_index.json"

    def _load_index(self, workspace: str, novel_title: str = "") -> list[dict[str, Any]]:
        """读取章节索引缓存，不存在则返回空列表。"""
        path = self._index_path(workspace, novel_title)
        wrapped = self._atomic_read(path)
        if wrapped is None:
            return []
        # 索引文件不包裹 metadata，直接是 list
        if isinstance(wrapped, list):
            return wrapped
        # 兼容包裹格式
        if isinstance(wrapped, dict) and "chapters" in wrapped:
            return wrapped["chapters"]
        return []

    def _save_index(self, index_data: list[dict[str, Any]], workspace: str, novel_title: str = "") -> None:
        """原子写入章节索引缓存。"""
        path = self._index_path(workspace, novel_title)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "updated_at": _now_timestamp(),
            "chapters": index_data,
        }
        self._atomic_write(path, payload)

    def _update_index_entry(self, chapter_number: int, meta: dict[str, Any], workspace: str, novel_title: str = "") -> None:
        """更新索引中单个章节的元数据（存在则替换，不存在则追加）。"""
        index = self._load_index(workspace, novel_title)
        found = False
        for i, entry in enumerate(index):
            if entry.get("chapter_number") == chapter_number:
                index[i] = meta
                found = True
                break
        if not found:
            index.append(meta)
        index.sort(key=lambda x: x.get("chapter_number", 0))
        self._save_index(index, workspace, novel_title)

    def _remove_index_entry(self, chapter_number: int, workspace: str, novel_title: str = "") -> None:
        """从索引中移除指定章节。"""
        index = self._load_index(workspace, novel_title)
        index = [e for e in index if e.get("chapter_number") != chapter_number]
        self._save_index(index, workspace, novel_title)

    @staticmethod
    def _extract_meta(data: dict[str, Any]) -> dict[str, Any]:
        """从章节数据中提取元数据（去掉 content）。"""
        return {k: v for k, v in data.items() if k != "content"}

    def save_chapter(self, chapter_number: int, data: dict[str, Any], workspace: str = "", novel_title: str = "") -> None:
        """保存单章正文到独立文件，并同步更新索引缓存。"""
        path = self._chapter_path(workspace, chapter_number, novel_title)
        path.parent.mkdir(parents=True, exist_ok=True)
        existing = self._atomic_read(path)
        old_version = self._extract_version(existing) if existing else 0
        wrapped = self._wrap_with_metadata(data, old_version)
        self._atomic_write(path, wrapped)
        # 同步更新索引
        self._update_index_entry(chapter_number, self._extract_meta(data), workspace, novel_title)
        # 发布 ChapterSaved 事件（保存成功后）
        self._publish_chapter_saved(chapter_number, data, workspace, novel_title)

    def export_chapter_to_txt(self, chapter_number: int, data: dict[str, Any], workspace: str = "", novel_title: str = "") -> None:
        """手动导出章节为 txt 文件（用户明确请求时调用）。"""
        try:
            self._export_txt(chapter_number, data, workspace, novel_title)
        except Exception as exc:
            logger.warning("TXT 导出失败: %s", exc)
            raise

    def load_chapter(self, chapter_number: int, workspace: str = "", novel_title: str = "") -> dict[str, Any] | None:
        """加载单章正文。"""
        path = self._chapter_path(workspace, chapter_number, novel_title)
        wrapped = self._atomic_read(path)
        if wrapped is None:
            return None
        return self._extract_data(wrapped)

    def delete_chapter(self, chapter_number: int, workspace: str = "", novel_title: str = "") -> None:
        """删除单章正文文件，并同步更新索引缓存 + 删除对应 txt。"""
        path = self._chapter_path(workspace, chapter_number, novel_title)
        if path.exists():
            path.unlink()
            logger.info("已删除章节文件: %s", path)
        self._remove_index_entry(chapter_number, workspace, novel_title)
        # 同步删除 txt 导出文件
        try:
            self._delete_txt(chapter_number, workspace, novel_title)
        except Exception as exc:
            logger.warning("TXT 删除异常（不影响主流程）: %s", exc)

    def list_chapters(self, workspace: str = "", novel_title: str = "") -> list[dict[str, Any]]:
        """获取所有章节的元数据列表（不含 content）。

        优先读取 .chapter_index.json 缓存；若缓存不存在则回退到全量扫描并自动创建缓存。
        """
        # 优先读缓存
        index = self._load_index(workspace, novel_title)
        if index:
            return index

        # 缓存不存在：全量扫描（兼容旧项目）
        chapters_dir = self._chapters_dir(workspace, novel_title)
        if not chapters_dir.exists():
            return []
        result = []
        for f in sorted(chapters_dir.glob("chapter_*.json")):
            if f.name.startswith("."):
                continue
            wrapped = self._atomic_read(f)
            if wrapped is None:
                continue
            data = self._extract_data(wrapped)
            if data is None:
                continue
            meta = self._extract_meta(data)
            result.append(meta)
        result.sort(key=lambda x: x.get("chapter_number", 0))
        # 自动创建缓存
        if result:
            self._save_index(result, workspace, novel_title)
            logger.info("已自动创建章节索引缓存: %d 章", len(result))
        return result

    def rebuild_index(self, workspace: str = "", novel_title: str = "") -> int:
        """全量扫描章节文件，重建索引缓存。返回章节数。"""
        chapters_dir = self._chapters_dir(workspace, novel_title)
        if not chapters_dir.exists():
            self._save_index([], workspace, novel_title)
            return 0
        result = []
        for f in sorted(chapters_dir.glob("chapter_*.json")):
            if f.name.startswith("."):
                continue
            wrapped = self._atomic_read(f)
            if wrapped is None:
                continue
            data = self._extract_data(wrapped)
            if data is None:
                continue
            result.append(self._extract_meta(data))
        result.sort(key=lambda x: x.get("chapter_number", 0))
        self._save_index(result, workspace, novel_title)
        logger.info("章节索引重建完成: %d 章", len(result))
        return len(result)

    # ── 事件发布 ──────────────────────────────────────────

    def _publish_chapter_saved(
        self, chapter_number: int, data: dict[str, Any], workspace: str, novel_title: str
    ) -> None:
        """发布 ChapterSaved 事件。event_bus 为 None 时静默跳过。"""
        if self._event_bus is None:
            return
        try:
            from events.schemas import ChapterSaved
            import time

            event = ChapterSaved(
                workspace=workspace,
                novel_title=novel_title,
                timestamp=time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()),
                chapter_number=chapter_number,
                chapter_data=data,
            )
            self._event_bus.publish(event)
        except Exception:
            logger.exception("发布 ChapterSaved 事件失败（不影响保存）")

    # ── 通用键值接口（Registry 系统使用） ──────────────────

    @staticmethod
    def _generic_path(key: str, workspace: str, novel_title: str, subdir: str) -> Path:
        """解析通用键值的文件路径：{novel_dir}/{subdir}/{key}.json"""
        return _novel_dir(workspace, novel_title) / subdir / f"{key}.json"

    def save(self, key: str, data: Any, workspace: str = "", novel_title: str = "", subdir: str = "registries") -> None:
        """通用键值写入，使用 metadata 包裹和原子写入。"""
        path = self._generic_path(key, workspace, novel_title, subdir)
        path.parent.mkdir(parents=True, exist_ok=True)
        existing = self._atomic_read(path)
        old_version = self._extract_version(existing) if existing else 0
        wrapped = self._wrap_with_metadata(data, old_version)
        self._atomic_write(path, wrapped)

    def load(self, key: str, workspace: str = "", novel_title: str = "", subdir: str = "registries") -> Any | None:
        """通用键值读取，兼容旧格式（无 metadata 包裹）。"""
        path = self._generic_path(key, workspace, novel_title, subdir)
        wrapped = self._atomic_read(path)
        if wrapped is None:
            return None
        return self._extract_data(wrapped)

    def delete(self, key: str, workspace: str = "", novel_title: str = "", subdir: str = "registries") -> bool:
        """通用键值删除。文件不存在返回 False。"""
        path = self._generic_path(key, workspace, novel_title, subdir)
        if not path.exists():
            return False
        try:
            path.unlink()
            logger.info("已删除: %s", path)
            return True
        except OSError as exc:
            logger.exception("删除失败: %s — %s", path, exc)
            return False

    def exists(self, key: str, workspace: str = "", novel_title: str = "", subdir: str = "registries") -> bool:
        """检查键值文件是否存在。"""
        path = self._generic_path(key, workspace, novel_title, subdir)
        return path.exists()

    def resolve_path(self, key: str, workspace: str = "", novel_title: str = "", subdir: str = "registries") -> Path:
        """解析键值对应的文件路径。"""
        return self._generic_path(key, workspace, novel_title, subdir)
