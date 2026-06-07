from __future__ import annotations
"""随机脑洞灵感库管理 — 动态加载、消耗与后台异步 AI 补货。

底层使用 LocalJsonDriver（StorageDriver 的本地 JSON 默认实现），
保存时自动在 JSON 最外层包裹 metadata。
"""

import asyncio
import json
import logging
from pathlib import Path
from typing import Any

from data.local_json_driver import LocalJsonDriver
from engine.llm_client import LLMClient, LLMClientError
from engine.prompt_manager import PromptManager

logger = logging.getLogger(__name__)

_IDEAS_FILE = Path(__file__).resolve().parent / "random_ideas.json"

# ── 补货阈值：当某个 style 的剩余预设 ≤ 此值时触发补货 ──
REPLENISH_THRESHOLD = 3
# ── 每次补货生成的目标新增量 ──
REPLENISH_BATCH_SIZE = 1


class RandomIdeasManager:
    """脑洞灵感库管理器（单例模式）。

    职责：
    - 首次启动时从 random_ideas.json 加载预设到内存
    - 对外提供查询、消耗接口
    - 消耗后异步触发 AI 补货，append 到内存列表
    - 支持物理删除（阅后即焚）

    底层使用 LocalJsonDriver 进行带 metadata 包裹的持久化。
    支持 workspace 数据隔离：每个 workspace 的脑洞数据独立管理。
    """

    def __init__(self) -> None:
        self._ideas: list[dict[str, Any]] = []
        self._current_workspace: str = ""
        self._lock = asyncio.Lock()
        self._driver = LocalJsonDriver()
        self._load_from_disk("")

    # ------------------------------------------------------------------
    # 磁盘 I/O（通过 LocalJsonDriver）
    # ------------------------------------------------------------------

    def _ensure_workspace_loaded(self, workspace: str, novel_title: str = "") -> None:
        """确保当前内存中加载的是指定 workspace 的数据。"""
        if self._current_workspace != workspace:
            self._load_from_disk(workspace, novel_title)

    def _load_from_disk(self, workspace: str, novel_title: str = "") -> None:
        """从 JSON 文件加载预设脑洞到内存。"""
        self._current_workspace = workspace
        data = self._driver.load_ideas(workspace, novel_title)
        if data is None:
            logger.warning("random_ideas.json 不存在，使用空列表 (workspace=%s)", workspace)
            self._ideas = []
            return
        self._ideas = data
        logger.info("已加载 %d 条随机脑洞预设 (workspace=%s)", len(self._ideas), workspace)

    def _save_to_disk(self, workspace: str, novel_title: str = "") -> None:
        """将当前内存中的脑洞列表写回磁盘（带 metadata 包裹）。"""
        try:
            self._driver.save_ideas(self._ideas, workspace, novel_title)
        except OSError as exc:
            logger.error("写入 random_ideas.json 失败: %s", exc)

    # ------------------------------------------------------------------
    # 公共查询接口
    # ------------------------------------------------------------------

    def get_all(self, workspace: str = "", novel_title: str = "") -> list[dict[str, Any]]:
        """返回全部脑洞列表（浅拷贝，防止外部篡改）。"""
        self._ensure_workspace_loaded(workspace, novel_title)
        return list(self._ideas)

    def get_by_style(self, style: str, workspace: str = "", novel_title: str = "") -> list[dict[str, Any]]:
        """按目标风格 / targetPresetId 筛选脑洞。"""
        self._ensure_workspace_loaded(workspace, novel_title)
        return [i for i in self._ideas if i.get("targetPresetId") == style]

    def count_by_style(self, style: str, workspace: str = "", novel_title: str = "") -> int:
        """统计某风格下的脑洞数量。"""
        self._ensure_workspace_loaded(workspace, novel_title)
        return sum(1 for i in self._ideas if i.get("targetPresetId") == style)

    # ------------------------------------------------------------------
    # 消耗 & 补货入口
    # ------------------------------------------------------------------

    async def consume(self, idea_id: str, style: str, workspace: str = "", novel_title: str = "") -> None:
        """消耗一条脑洞（标记 + 触发后台异步补货）。

        此方法不阻塞调用方，补货在后台 Task 中执行。
        即使补货失败也不影响主流程。

        注意：此方法仅触发补货，不物理删除脑洞。
        物理删除由 delete_idea() 在完结/重置时执行。
        """
        logger.info("脑洞被消耗: id=%s, style=%s, workspace=%s", idea_id, style, workspace)
        asyncio.create_task(self._replenish_if_needed(style, workspace, novel_title))

    # ------------------------------------------------------------------
    # 「阅后即焚」物理删除
    # ------------------------------------------------------------------

    async def delete_idea(self, idea_id: str, workspace: str = "", novel_title: str = "") -> bool:
        """物理删除一条脑洞（阅后即焚）。

        在小说正式完结或重置时调用，将最初被消耗的老脑洞
        从内存列表和磁盘 JSON 文件中彻底删除。

        Returns:
            True 表示成功删除，False 表示未找到该 id。
        """
        self._ensure_workspace_loaded(workspace, novel_title)
        async with self._lock:
            before = len(self._ideas)
            self._ideas = [i for i in self._ideas if i.get("id") != idea_id]
            if len(self._ideas) < before:
                self._save_to_disk(workspace, novel_title)
                logger.info(
                    "脑洞已物理删除（阅后即焚）: id=%s, 剩余 %d 条, workspace=%s",
                    idea_id,
                    len(self._ideas),
                    workspace,
                )
                return True
            logger.warning("脑洞删除失败: id=%s 不存在", idea_id)
            return False

    # ------------------------------------------------------------------
    # AI 补货
    # ------------------------------------------------------------------

    async def _replenish_if_needed(self, style: str, workspace: str = "", novel_title: str = "") -> None:
        """检查该风格是否需要补货，如需则异步调用 LLM 生成新脑洞。"""
        async with self._lock:
            count = self.count_by_style(style, workspace, novel_title)
            if count > REPLENISH_THRESHOLD:
                logger.info(
                    "风格 [%s] 剩余 %d 条，无需补货（阈值 %d）",
                    style,
                    count,
                    REPLENISH_THRESHOLD,
                )
                return

            logger.info("风格 [%s] 剩余 %d 条，触发 AI 补货", style, count)
            try:
                new_idea = await self._call_llm_replenish(style)
            except Exception as exc:
                logger.exception("AI 补货失败: %s", exc)
                return

            if new_idea:
                self._ideas.append(new_idea)
                self._save_to_disk(workspace, novel_title)
                logger.info("补货成功: 风格 [%s] 新增 1 条脑洞", style)

    async def _call_llm_replenish(self, style: str) -> dict[str, Any] | None:
        """调用 LLM 生成一条同风格全新脑洞，返回 IdeaItem dict。"""
        llm = LLMClient()
        pm = PromptManager()

        # 获取同风格的已有脑洞作为 Few-Shot 示例
        same_style_ideas = self.get_by_style(style)
        examples = [
            {
                "name": i.get("name", ""),
                "description": i.get("description", ""),
                "world_description": i.get("world_description", ""),
            }
            for i in same_style_ideas[:3]  # 取前 3 条作为示例，避免 Token 溢出
        ]

        system_prompt = pm.build_replenish_system_prompt()
        user_prompt = pm.build_replenish_user_prompt(style=style, examples=examples)

        try:
            raw, _usage = await llm.generate(
                prompt=user_prompt,
                system_prompt=system_prompt,
            )
        except LLMClientError as exc:
            logger.error("补货 LLM 调用失败: %s", exc)
            return None

        # 解析返回的 JSON
        cleaned = raw.strip()
        # 尝试抽取 JSON
        import re

        m = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if m:
            cleaned = m.group(0)
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            logger.warning("补货 LLM 返回非 JSON，降级: %s", raw[:200])
            return None

        # 构建标准的 IdeaItem
        import uuid

        new_idea = {
            "id": f"ai_replenish_{uuid.uuid4().hex[:8]}",
            "name": data.get("name", f"✨ AI 生成脑洞"),
            "emoji": data.get("emoji", "🤖"),
            "description": data.get("description", ""),
            "targetPresetId": style,
            "world_description": data.get(
                "world_description", f"【AI 补货脑洞】\n{data.get('description', '')}"
            ),
        }

        # 字段完整性校验
        if not new_idea["description"] or not new_idea["world_description"]:
            logger.warning("补货生成的脑洞缺少关键字段，丢弃")
            return None

        return new_idea


# ── 全局单例 ─────────────────────────────────────
_global_manager: RandomIdeasManager | None = None


def get_random_ideas_manager() -> RandomIdeasManager:
    """获取全局单例。"""
    global _global_manager
    if _global_manager is None:
        _global_manager = RandomIdeasManager()
    return _global_manager
