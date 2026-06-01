"""自动摘要刷新 — 保证 novel_summary 和 volume_summary 始终是最新的。

触发条件：每生成 N 章（默认 10 章）或每卷结束时自动刷新。
后台异步执行，不阻塞章节保存响应。
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from engine.llm_client import LLMClient

logger = logging.getLogger(__name__)

# 刷新间隔：每 10 章刷新一次
REFRESH_INTERVAL = 10


def should_refresh(chapter_number: int, interval: int = REFRESH_INTERVAL) -> bool:
    """判断是否应该触发摘要刷新。"""
    return chapter_number > 0 and chapter_number % interval == 0


async def auto_refresh_novel_summary(
    llm_client: LLMClient,
    title: str,
    genre: str,
    total_chapters: int,
    volume_summaries: list[dict],
    world_description: str = "",
    workspace: str = "",
    novel_title: str = "",
) -> dict | None:
    """异步刷新全书摘要。

    Returns:
        新的 novel_summary dict，失败返回 None。
    """
    from services.generation_service import GenerationService

    try:
        service = GenerationService(llm_client=llm_client)
        new_summary = await service.generate_novel_summary(
            title=title,
            genre=genre,
            total_chapters=total_chapters,
            volume_summaries=volume_summaries,
            world_description=world_description,
        )
        logger.info("自动刷新全书摘要成功: %d 章", total_chapters)
        return new_summary
    except Exception as exc:
        logger.warning("自动刷新全书摘要失败: %s", exc)
        return None


async def auto_refresh_volume_summary(
    llm_client: LLMClient,
    volume_number: int,
    start_chapter: int,
    end_chapter: int,
    chapter_summaries: list[dict],
    workspace: str = "",
    novel_title: str = "",
) -> dict | None:
    """异步刷新卷级摘要。

    Returns:
        新的 volume_summary dict，失败返回 None。
    """
    from services.generation_service import GenerationService

    try:
        service = GenerationService(llm_client=llm_client)
        new_summary = await service.generate_volume_summary(
            volume_number=volume_number,
            start_chapter=start_chapter,
            end_chapter=end_chapter,
            chapter_summaries=chapter_summaries,
        )
        logger.info("自动刷新卷级摘要成功: 第%d卷", volume_number)
        return new_summary
    except Exception as exc:
        logger.warning("自动刷新卷级摘要失败: %s", exc)
        return None


def schedule_refresh(
    refresh_coro,
) -> None:
    """在后台调度异步刷新任务，不阻塞当前请求。"""
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(refresh_coro)
    except RuntimeError:
        # 没有运行中的事件循环，跳过
        logger.debug("无运行中的事件循环，跳过自动摘要刷新")
