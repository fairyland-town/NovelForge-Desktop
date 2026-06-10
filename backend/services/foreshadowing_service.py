"""统一伏笔服务 — 融合检测、提取、推荐、注入、CRUD 为一体。

职责：
- 伏笔数据的持久化（JSON 文件）
- 伏笔 CRUD 操作
- 从章节中检测/提取伏笔（AI 驱动）
- 伏笔回收点推荐（AI 驱动）
- 构建章节生成 prompt 的伏笔上下文注入
- 伏笔回收提醒

数据存储：{workspace}/{novel_title}/foreshadowing.json
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from engine.llm_client import LLMClient, LLMClientError
from engine.prompt_manager import PromptManager

logger = logging.getLogger(__name__)


class ForeshadowingService:
    """统一伏笔服务。

    按 workspace + novel_title 隔离，持久化到 foreshadowing.json。
    """

    def __init__(self, registry_path: Path, llm_client: LLMClient | None = None) -> None:
        self._path = registry_path
        self._llm = llm_client or LLMClient()
        self._items: dict[str, dict] = {}
        self._load()

    # ── 持久化 ──────────────────────────────────────────

    def _load(self) -> None:
        """从磁盘加载伏笔数据。"""
        if not self._path.exists():
            return
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for item in data.get("items", []):
                self._items[item["id"]] = item
            logger.info("伏笔数据加载成功: %d 条", len(self._items))
        except (json.JSONDecodeError, OSError, TypeError) as exc:
            logger.warning("伏笔数据加载失败: %s", exc)

    def save(self) -> None:
        """原子写入伏笔数据到磁盘。"""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": 2,
            "items": list(self._items.values()),
        }
        tmp_path = self._path.with_suffix(".json.tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
        os.replace(tmp_path, self._path)
        logger.info("伏笔数据保存成功: %d 条", len(self._items))

    # ── 查询 ──────────────────────────────────────────

    def get_all(self) -> list[dict]:
        """获取所有伏笔。"""
        return list(self._items.values())

    def get_by_id(self, fs_id: str) -> dict | None:
        """获取单条伏笔。"""
        return self._items.get(fs_id)

    def get_open(self) -> list[dict]:
        """获取所有未解决的伏笔（open + partially_resolved）。"""
        return [item for item in self._items.values()
                if item.get("status") in ("open", "partially_resolved")]

    def get_resolved(self) -> list[dict]:
        """获取所有已回收的伏笔。"""
        return [item for item in self._items.values()
                if item.get("status") == "resolved"]

    # ── CRUD ──────────────────────────────────────────

    def add(self, data: dict) -> dict:
        """添加一条新伏笔。"""
        now = datetime.now(timezone.utc).isoformat()
        item = {
            "id": data.get("id") or str(uuid4()),
            "content": data.get("content", ""),
            "planted_chapter": data.get("planted_chapter", 1),
            "planted_text": data.get("planted_text", ""),
            "status": data.get("status", "open"),
            "scale": data.get("scale", "medium"),
            "priority": data.get("priority", "medium"),
            "target_volume": data.get("target_volume"),
            "target_arc": data.get("target_arc"),
            "target_milestone": data.get("target_milestone"),
            "target_chapter_hint": data.get("target_chapter_hint"),
            "recommend_reason": data.get("recommend_reason", ""),
            "related_characters": data.get("related_characters", []),
            "resolved_chapter": data.get("resolved_chapter"),
            "source": data.get("source", "ai_detected"),
            "notes": data.get("notes", ""),
            "version": 1,
            "created_at": data.get("created_at") or now,
            "updated_at": now,
        }
        self._items[item["id"]] = item
        self.save()
        return item

    def update(self, fs_id: str, updates: dict) -> dict | None:
        """更新伏笔。"""
        item = self._items.get(fs_id)
        if not item:
            return None
        now = datetime.now(timezone.utc).isoformat()
        # 只更新允许的字段
        allowed_fields = {
            "content", "scale", "priority", "status",
            "target_volume", "target_arc", "target_milestone", "target_chapter_hint",
            "recommend_reason", "related_characters", "notes",
            "resolved_chapter", "planted_chapter", "planted_text",
        }
        for key in allowed_fields:
            if key in updates:
                item[key] = updates[key]
        item["updated_at"] = now
        item["version"] = item.get("version", 1) + 1
        self.save()
        return item

    def delete(self, fs_id: str) -> bool:
        """删除伏笔。"""
        if fs_id in self._items:
            del self._items[fs_id]
            self.save()
            return True
        return False

    def delete_by_chapter(self, chapter_number: int) -> int:
        """删除与指定章节关联的所有伏笔（planted_chapter 或 resolved_chapter 匹配）。

        Returns:
            删除的伏笔数量。
        """
        to_delete = [
            fs_id for fs_id, item in self._items.items()
            if item.get("planted_chapter") == chapter_number
            or item.get("resolved_chapter") == chapter_number
        ]
        for fs_id in to_delete:
            del self._items[fs_id]
        if to_delete:
            self.save()
            logger.info("删除章节 %d 时清理了 %d 条伏笔", chapter_number, len(to_delete))
        return len(to_delete)

    def resolve(self, fs_id: str, chapter_number: int) -> dict | None:
        """标记伏笔为已回收。"""
        return self.update(fs_id, {
            "status": "resolved",
            "resolved_chapter": chapter_number,
        })

    # ── AI 检测 ──────────────────────────────────────────

    async def detect_from_chapter(
        self,
        chapter_content: str,
        chapter_number: int,
        plot: Any = None,
    ) -> list[dict]:
        """从章节内容中检测伏笔（AI 驱动）。

        用于用户手动扫描旧章节。

        Args:
            chapter_content: 章节正文
            chapter_number: 章节号
            plot: PlotOutline 对象（可选，传入时同时推荐回收目标）

        Returns:
            检测到的伏笔列表（尚未保存，由调用方决定是否 add）
        """
        # 构建已有伏笔列表（避免重复）
        existing = [{"content": item.get("content", "")} for item in self._items.values()]
        logger.info("伏笔检测开始: 第%d章, 已有%d条伏笔, 内容长度%d字",
                     chapter_number, len(existing), len(chapter_content))

        # 获取卷弧线信息（有 plot 时同时推荐回收目标）
        volume_info = self._get_volume_info(plot) if plot else ""
        arc_info = self._get_arc_info(plot) if plot else ""

        system_prompt, user_prompt = PromptManager.build_foreshadowing_detection_prompt(
            chapter_content=chapter_content,
            chapter_number=chapter_number,
            existing_foreshadowing=existing,
            volume_info=volume_info,
            arc_info=arc_info,
        )

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
            logger.info("伏笔检测 LLM 返回: %s", raw[:500])
        except LLMClientError as exc:
            logger.warning("伏笔检测 LLM 调用失败: %s", exc)
            return []

        data = self._parse_json(raw, "foreshadowing_detection")
        foreshadowing_list = data.get("foreshadowing", [])
        logger.info("伏笔检测解析结果: %d 条伏笔", len(foreshadowing_list))

        # 添加章节号和来源信息
        for fs in foreshadowing_list:
            fs["planted_chapter"] = chapter_number
            fs["source"] = "ai_detected"
            fs["status"] = "open"

        return foreshadowing_list

    # ── 自动提取（章节保存时触发）────────────────────────

    async def extract_from_chapter(
        self,
        chapter_content: str,
        chapter_number: int,
    ) -> list[dict]:
        """章节保存后自动提取伏笔。

        与 detect_from_chapter 的区别：
        - 同时提取 related_characters
        - 自动匹配已有伏笔并更新状态（partially_resolved / resolved）
        - 自动保存到数据文件

        Returns:
            新增/更新的伏笔列表
        """
        # 获取已有未解决伏笔的描述（用于引导 AI 判断是否推进）
        open_items = self.get_open()
        existing_descriptions = [item.get("content", "") for item in open_items]

        system_prompt, user_prompt = PromptManager.build_foreshadowing_detection_prompt(
            chapter_content=chapter_content,
            chapter_number=chapter_number,
            existing_foreshadowing=[{"content": d} for d in existing_descriptions],
        )

        # 在 user_prompt 中追加 related_characters 提取要求
        user_prompt += (
            "\n\n另外，请同时识别每个伏笔涉及的角色，输出格式增加 related_characters 字段：\n"
            '{"foreshadowing": [\n'
            '  {"content": "...", "scale": "small/medium/large", "priority": "high/medium/low", '
            '"planted_text": "...", "related_characters": ["角色A", "角色B"]}\n'
            "]}"
        )

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            logger.warning("伏笔自动提取失败: %s", exc)
            return []

        data = self._parse_json(raw, "foreshadowing_extraction")
        foreshadowing_list = data.get("foreshadowing", [])

        changes: list[dict] = []

        for fs in foreshadowing_list:
            content = fs.get("content", "").strip()
            if not content:
                continue

            # 检查是否与已有伏笔重复
            matched = self._find_matching_item(content)
            if matched:
                # 已有伏笔，检查是否推进
                old_status = matched.get("status", "open")
                if old_status == "open":
                    # 从 open → partially_resolved
                    updated = self.update(matched["id"], {
                        "status": "partially_resolved",
                        "related_characters": list(set(
                            matched.get("related_characters", []) +
                            fs.get("related_characters", [])
                        )),
                    })
                    if updated:
                        changes.append(updated)
                # 如果已经是 partially_resolved，也更新关联角色
                elif old_status == "partially_resolved":
                    updated = self.update(matched["id"], {
                        "related_characters": list(set(
                            matched.get("related_characters", []) +
                            fs.get("related_characters", [])
                        )),
                    })
                    if updated:
                        changes.append(updated)
            else:
                # 新伏笔，添加
                new_item = self.add({
                    "content": content,
                    "planted_chapter": chapter_number,
                    "planted_text": fs.get("planted_text", ""),
                    "scale": fs.get("scale", "medium"),
                    "priority": fs.get("priority", "medium"),
                    "related_characters": fs.get("related_characters", []),
                    "source": "ai_detected",
                    "status": "open",
                })
                changes.append(new_item)

        return changes

    # ── 伏笔匹配 ─────────────────────────────────────────

    def _find_matching_item(self, description: str) -> dict | None:
        """尝试匹配已有伏笔（基于字符级 Jaccard 相似度）。"""
        desc_chars = set(description)
        best_match = None
        best_score = 0.0
        for item in self.get_open():
            item_chars = set(item.get("content", ""))
            if not item_chars:
                continue
            overlap = len(desc_chars & item_chars) / max(len(desc_chars | item_chars), 1)
            if overlap > 0.4 and overlap > best_score:
                best_score = overlap
                best_match = item
        return best_match

    # ── AI 推荐 ──────────────────────────────────────────

    async def recommend_recovery(
        self,
        foreshadowing_content: str,
        foreshadowing_scale: str,
        current_chapter: int,
        plot: Any,
    ) -> dict:
        """为伏笔推荐回收点（AI 驱动）。

        Args:
            foreshadowing_content: 伏笔内容
            foreshadowing_scale: 伏笔规模（small/medium/large）
            current_chapter: 当前章节号
            plot: PlotOutline 对象

        Returns:
            推荐结果字典 {target_volume, target_arc, target_milestone, target_chapter_hint, recommend_reason}
        """
        volume_info = self._get_volume_info(plot)
        arc_info = self._get_arc_info(plot)

        system_prompt, user_prompt = PromptManager.build_foreshadowing_recommend_prompt(
            foreshadowing_content=foreshadowing_content,
            foreshadowing_scale=foreshadowing_scale,
            current_chapter=current_chapter,
            plot_context=PromptManager.build_plot_context(plot, max_len=2000),
            volume_info=volume_info,
            arc_info=arc_info,
        )

        try:
            raw, _usage = await self._llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            logger.warning("伏笔回收推荐失败: %s", exc)
            return {}

        return self._parse_json(raw, "foreshadowing_recommend")

    def _get_volume_info(self, plot: Any) -> str:
        """获取卷结构信息文本。"""
        if not hasattr(plot, "volumes") or not plot.volumes:
            return "暂无卷结构信息"
        lines: list[str] = []
        for vol in plot.volumes:
            lines.append(f"第{vol.order}卷：{vol.title}（{vol.estimated_chapters}章）")
            if vol.summary:
                lines.append(f"  概要：{vol.summary[:100]}")
        return "\n".join(lines)

    def _get_arc_info(self, plot: Any) -> str:
        """获取弧线信息文本。"""
        if not hasattr(plot, "arcs") or not plot.arcs:
            return "暂无弧线信息"
        lines: list[str] = []
        for arc in plot.arcs:
            lines.append(
                f"弧线{arc.order}：{arc.title}（第{arc.start_chapter}-{arc.start_chapter + arc.planned_chapters - 1}章）"
            )
            if arc.core_conflict:
                lines.append(f"  核心冲突：{arc.core_conflict[:80]}")
            if arc.phases:
                for phase in arc.phases:
                    lines.append(f"  阶段{phase.phase_order}：{phase.title}")
        return "\n".join(lines)

    # ── Prompt 注入 ──────────────────────────────────────

    def build_context_for_chapter(
        self,
        current_chapter: int = 1,
        current_volume: int | None = None,
        current_arc_title: str | None = None,
        max_items: int = 15,
        max_chars: int = 800,
    ) -> str:
        """构建伏笔上下文，用于注入到章节生成 prompt。

        包含两部分：
        1. 未解决伏笔清单
        2. 伏笔回收提醒（根据 scale/target 智能判断）

        策略：最多注入 max_items 条，优先最新的 + 最古老的（防止遗忘）。
        """
        open_items = self.get_open()
        if not open_items:
            return ""

        # ── 第一部分：未解决伏笔清单 ──
        # 策略：最新 10 条 + 最古老 5 条
        if len(open_items) > max_items:
            # 按 planted_chapter 排序
            sorted_items = sorted(open_items, key=lambda x: x.get("planted_chapter", 0))
            recent = sorted_items[-10:]
            oldest = sorted_items[:5]
            seen_ids = {t["id"] for t in recent}
            oldest = [t for t in oldest if t["id"] not in seen_ids]
            selected = oldest + recent
        else:
            selected = open_items

        lines = ["【未解决伏笔清单】"]
        lines.append("以下伏笔已埋设但尚未回收，撰写时请注意推进或提及：")
        lines.append("")

        char_count = 0
        for item in selected:
            age = "早期" if item.get("planted_chapter", 1) < open_items[len(open_items) // 3].get("planted_chapter", 1) else "近期"
            block = f"◆ [{age}·第{item.get('planted_chapter', '?')}章] {item.get('content', '')}"
            related = item.get("related_characters", [])
            if related:
                block += f"（涉及：{'、'.join(related[:3])}）"
            lines.append(block)
            char_count += len(block)
            if char_count > max_chars:
                break

        # ── 第二部分：回收提醒 ──
        reminder = self._build_reminder_internal(
            open_items=open_items,
            current_chapter=current_chapter,
            current_volume=current_volume,
            current_arc_title=current_arc_title,
        )
        if reminder:
            lines.append("")
            lines.append(reminder)

        return "\n".join(lines)

    def build_reminder_block(
        self,
        current_chapter: int,
        plot: Any,
    ) -> str:
        """构建伏笔回收提醒提示块（供独立调用）。

        根据当前章节和剧情大纲，智能判断哪些伏笔需要提醒回收。
        """
        open_items = self.get_open()
        if not open_items:
            return ""

        # 从 plot 中推断当前卷和弧线
        current_volume = None
        current_arc_title = None

        if hasattr(plot, "arcs") and plot.arcs:
            for arc in plot.arcs:
                if arc.start_chapter <= current_chapter < arc.start_chapter + arc.planned_chapters:
                    current_arc_title = arc.title
                    current_volume = arc.volume_order
                    break

        return self._build_reminder_internal(
            open_items=open_items,
            current_chapter=current_chapter,
            current_volume=current_volume,
            current_arc_title=current_arc_title,
        )

    def _build_reminder_internal(
        self,
        open_items: list[dict],
        current_chapter: int,
        current_volume: int | None = None,
        current_arc_title: str | None = None,
    ) -> str:
        """内部方法：构建回收提醒文本。"""
        reminders: list[str] = []

        for item in open_items:
            scale = item.get("scale", "medium")
            target_volume = item.get("target_volume")
            target_arc = item.get("target_arc")
            planted_chapter = item.get("planted_chapter", 1)
            content = item.get("content", "")
            priority = item.get("priority", "medium")
            related = item.get("related_characters", [])

            should_remind = False
            reason = ""

            if scale == "small":
                if current_volume and target_volume and current_volume > target_volume:
                    should_remind = True
                    reason = "已跨卷，建议尽快回收"
                elif current_chapter - planted_chapter > 30:
                    should_remind = True
                    reason = f"已埋设 {current_chapter - planted_chapter} 章，建议回收"

            elif scale == "medium":
                if target_arc and current_arc_title and target_arc == current_arc_title:
                    should_remind = True
                    reason = "当前弧线即将结束，建议回收"
                elif current_chapter - planted_chapter > 50:
                    should_remind = True
                    reason = f"已埋设 {current_chapter - planted_chapter} 章，建议推进"

            elif scale == "large":
                if target_volume and current_volume and current_volume >= target_volume:
                    should_remind = True
                    reason = "已到达目标回收卷"
                elif current_chapter - planted_chapter > 100:
                    should_remind = True
                    reason = f"已埋设 {current_chapter - planted_chapter} 章，需要关注"

            if should_remind:
                priority_label = {"high": "高", "medium": "中", "low": "低"}.get(priority, "中")
                line = f"- [{priority_label}优先级] 「{content}」（第{planted_chapter}章埋设，{reason}）"
                if related:
                    line += f" [涉及：{'、'.join(related[:2])}]"
                reminders.append(line)

        if not reminders:
            return ""

        lines: list[str] = []
        lines.append("【伏笔回收提醒】")
        lines.append("以下伏笔需要在当前阶段关注回收：")
        lines.extend(reminders)
        lines.append("")
        lines.append("请根据剧情自然推进，可选择本章回收或后续章节安排。")

        return "\n".join(lines)

    # ── 工具方法 ──────────────────────────────────────────

    @staticmethod
    def _parse_json(raw: str, label: str = "") -> dict:
        """安全解析 LLM 返回的 JSON（委托给共享工具模块）。"""
        from utils.json_extractor import parse_llm_json
        try:
            result = parse_llm_json(raw, label)
            logger.info("%s JSON 解析成功, keys=%s", label, list(result.keys()) if isinstance(result, dict) else "list")
            return result if isinstance(result, dict) else {}
        except ValueError:
            logger.warning("%s JSON 解析失败, 原始内容前200字: %s", label, raw[:200])
            return {}


def get_foreshadowing_service(workspace: str, novel_title: str) -> ForeshadowingService:
    """获取伏笔服务实例。"""
    from data.local_json_driver import _novel_dir
    path = _novel_dir(workspace, novel_title) / "foreshadowing.json"
    return ForeshadowingService(path)
