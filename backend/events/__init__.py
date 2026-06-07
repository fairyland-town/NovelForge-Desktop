"""backend.events — 事件驱动架构。

包含：
- EventBus: 进程内同步事件总线
- schemas: 事件 Schema 定义（BaseEvent, ChapterSaved, MetadataExtracted）
"""

from events.event_bus import EventBus

__all__ = ["EventBus"]
