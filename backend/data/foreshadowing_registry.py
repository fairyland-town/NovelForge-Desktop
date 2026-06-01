"""伏笔注册表 — 追踪所有伏笔的埋设与回收，防止挖坑不填。

职责：
- 记录每条伏笔的埋设章节、预期揭示方式、当前状态
- 每章生成后由 state_extraction_service 更新
- 生成新章节时注入未解决伏笔列表到 prompt

持久化：{workspace}/{novel_title}/foreshadowing_registry.json
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from uuid import uuid4

logger = logging.getLogger(__name__)


@dataclass
class ForeshadowingThread:
    """单条伏笔线索。"""
    id: str
    description: str
    planted_chapter: int
    expected_resolution: str = ""
    status: str = "planted"     # planted / partially_resolved / resolved
    resolved_chapter: int | None = None
    related_characters: list[str] = field(default_factory=list)
    arc_id: str = ""


class ForeshadowingRegistry:
    """伏笔注册表。

    按 workspace + novel_title 隔离，持久化到 foreshadowing_registry.json。
    """

    def __init__(self, registry_path: Path) -> None:
        self._path = registry_path
        self._threads: dict[str, ForeshadowingThread] = {}
        self._load()

    # ── 持久化 ──────────────────────────────────────────

    def _load(self) -> None:
        """从磁盘加载注册表。"""
        if not self._path.exists():
            return
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for thread_dict in data.get("threads", []):
                thread = ForeshadowingThread(**thread_dict)
                self._threads[thread.id] = thread
            logger.info("伏笔注册表加载成功: %d 条伏笔", len(self._threads))
        except (json.JSONDecodeError, OSError, TypeError) as exc:
            logger.warning("伏笔注册表加载失败: %s", exc)

    def save(self) -> None:
        """原子写入注册表到磁盘。"""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 1,
            "threads": [asdict(t) for t in self._threads.values()],
        }
        tmp_path = self._path.with_suffix(".json.tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
        os.replace(tmp_path, self._path)
        logger.info("伏笔注册表保存成功: %d 条伏笔", len(self._threads))

    # ── 查询 ──────────────────────────────────────────

    def get(self, thread_id: str) -> ForeshadowingThread | None:
        """获取单条伏笔。"""
        return self._threads.get(thread_id)

    def get_planted(self) -> list[ForeshadowingThread]:
        """获取所有未解决的伏笔（planted + partially_resolved）。"""
        return [t for t in self._threads.values() if t.status in ("planted", "partially_resolved")]

    def get_resolved(self) -> list[ForeshadowingThread]:
        """获取所有已解决的伏笔。"""
        return [t for t in self._threads.values() if t.status == "resolved"]

    def get_by_arc(self, arc_id: str) -> list[ForeshadowingThread]:
        """获取某弧线相关的伏笔。"""
        return [t for t in self._threads.values() if t.arc_id == arc_id]

    # ── 更新 ──────────────────────────────────────────

    def add_thread(
        self,
        description: str,
        planted_chapter: int,
        expected_resolution: str = "",
        related_characters: list[str] | None = None,
        arc_id: str = "",
    ) -> ForeshadowingThread:
        """添加一条新伏笔。"""
        thread = ForeshadowingThread(
            id=str(uuid4())[:8],
            description=description,
            planted_chapter=planted_chapter,
            expected_resolution=expected_resolution,
            related_characters=related_characters or [],
            arc_id=arc_id,
        )
        self._threads[thread.id] = thread
        return thread

    def update_status(self, thread_id: str, status: str, resolved_chapter: int | None = None) -> None:
        """更新伏笔状态。"""
        thread = self._threads.get(thread_id)
        if thread:
            thread.status = status
            if resolved_chapter is not None:
                thread.resolved_chapter = resolved_chapter

    def apply_extraction(
        self,
        extraction: list,  # list[ForeshadowingUpdate]
        chapter_number: int,
        arc_id: str = "",
    ) -> int:
        """应用伏笔提取结果，返回新增/更新的伏笔数。

        对于 status=planted 的更新，检查是否已存在相似伏笔（避免重复）。
        对于 status=resolved 的更新，匹配已有伏笔并标记解决。
        """
        count = 0
        existing_descriptions = {t.description for t in self._threads.values()}

        for update in extraction:
            if update.status == "planted":
                # 新伏笔：检查是否已存在相似描述
                if update.description not in existing_descriptions:
                    self.add_thread(
                        description=update.description,
                        planted_chapter=chapter_number,
                        related_characters=update.related_characters,
                        arc_id=arc_id,
                    )
                    count += 1
            elif update.status in ("partially_resolved", "resolved"):
                # 推进/回收：尝试匹配已有伏笔
                matched = self._find_matching_thread(update.description)
                if matched:
                    self.update_status(
                        matched.id,
                        status=update.status,
                        resolved_chapter=chapter_number if update.status == "resolved" else None,
                    )
                    count += 1
                else:
                    # 没找到匹配，当作新伏笔记录
                    self.add_thread(
                        description=update.description,
                        planted_chapter=chapter_number,
                        related_characters=update.related_characters,
                        arc_id=arc_id,
                    )
                    count += 1

        if count > 0:
            self.save()
        return count

    def _find_matching_thread(self, description: str) -> ForeshadowingThread | None:
        """尝试匹配已有伏笔（基于关键词重叠）。"""
        desc_words = set(description)
        best_match = None
        best_score = 0.0
        for thread in self.get_planted():
            thread_words = set(thread.description)
            if not thread_words:
                continue
            overlap = len(desc_words & thread_words) / max(len(desc_words | thread_words), 1)
            if overlap > 0.4 and overlap > best_score:
                best_score = overlap
                best_match = thread
        return best_match

    # ── Prompt 注入 ──────────────────────────────────

    def build_context_for_chapter(
        self,
        max_items: int = 15,
        max_chars: int = 800,
    ) -> str:
        """构建未解决伏笔上下文，用于注入到章节生成 prompt。

        策略：最多注入 max_items 条，优先最新的 + 最古老的（防止遗忘）。
        """
        planted = self.get_planted()
        if not planted:
            return ""

        # 策略：最新 10 条 + 最古老 5 条
        if len(planted) > max_items:
            recent = planted[-10:]
            oldest = planted[:5]
            # 去重
            seen_ids = {t.id for t in recent}
            oldest = [t for t in oldest if t.id not in seen_ids]
            selected = oldest + recent
        else:
            selected = planted

        lines = ["【未解决伏笔清单】"]
        lines.append("以下伏笔已埋设但尚未回收，撰写时请注意推进或提及：")
        lines.append("")

        char_count = 0
        for t in selected:
            age = "早期" if t.planted_chapter < planted[len(planted) // 3].planted_chapter else "近期"
            block = f"◆ [{age}·第{t.planted_chapter}章] {t.description}"
            if t.related_characters:
                block += f"（涉及：{'、'.join(t.related_characters[:3])}）"
            lines.append(block)
            char_count += len(block)
            if char_count > max_chars:
                break

        return "\n".join(lines)


def get_foreshadowing_registry(workspace: str, novel_title: str) -> ForeshadowingRegistry:
    """获取伏笔注册表实例。"""
    from data.local_json_driver import _novel_dir
    path = _novel_dir(workspace, novel_title) / "foreshadowing_registry.json"
    return ForeshadowingRegistry(path)
