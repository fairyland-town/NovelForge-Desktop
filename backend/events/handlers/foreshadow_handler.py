"""ForeshadowHandler — 监听 MetadataExtracted，更新 Foreshadowing。

流程：
1. 接收 MetadataExtracted 事件
2. 创建 StateManager
3. 调用现有 ForeshadowingService 更新逻辑
"""

from __future__ import annotations

import logging

from events.schemas import MetadataExtracted
from state.state_manager import StateManager

logger = logging.getLogger(__name__)


class ForeshadowHandler:
    """MetadataExtracted → Foreshadowing。

    用法：
        handler = ForeshadowHandler()
        event_bus.subscribe(MetadataExtracted, handler)
    """

    def __call__(self, event: MetadataExtracted) -> None:
        """处理 MetadataExtracted 事件。"""
        try:
            self._handle(event)
        except Exception:
            logger.exception(
                "ForeshadowHandler: 处理章节 %d 时异常",
                event.chapter_number,
            )

    def _handle(self, event: MetadataExtracted) -> None:
        """实际处理逻辑。"""
        updates = event.extraction.foreshadowing_updates
        if not updates:
            return

        try:
            from services.foreshadowing_service import get_foreshadowing_service
            fs_service = get_foreshadowing_service(event.workspace, event.novel_title)

            for update in updates:
                fs_service.apply_extraction(
                    {
                        "description": update.description,
                        "status": update.status,
                        "scale": update.scale,
                        "priority": update.priority,
                        "related_characters": update.related_characters,
                        "target_volume": update.target_volume,
                        "target_arc": update.target_arc,
                        "target_milestone": update.target_milestone,
                        "target_chapter_hint": update.target_chapter_hint,
                        "recommend_reason": update.recommend_reason,
                    },
                    event.chapter_number,
                )

            logger.info(
                "ForeshadowHandler: 章节 %d 更新完成 (%d 伏笔更新)",
                event.chapter_number,
                len(updates),
            )
        except ImportError:
            logger.warning("ForeshadowHandler: ForeshadowingService 不可用，跳过")
        except Exception:
            logger.exception("ForeshadowHandler: 更新伏笔时异常")
