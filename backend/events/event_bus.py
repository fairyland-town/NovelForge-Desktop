"""进程内同步事件总线。

设计约束（参见 ADR-012）：
- 纯同步，不使用 asyncio
- 每个 handler 用 try/except 包裹，失败不影响其他 handler
- 全局单例，在 FastAPI lifespan 中创建
- 通过 app.state.event_bus 访问
- EventBus 只负责发布和订阅，不做依赖注入
"""

import logging
from collections import defaultdict
from typing import Any, Callable

logger = logging.getLogger(__name__)


class EventBus:
    """进程内同步事件总线。

    用法：
        bus = EventBus()

        # 订阅
        bus.subscribe(ChapterSaved, my_handler)

        # 发布
        bus.publish(ChapterSaved(workspace="a", novel_title="b", ...))

    handler 签名为 handler(event)，不做依赖注入。
    handler 自行从 event 属性中获取所需上下文。
    """

    def __init__(self) -> None:
        # event_type -> list[handler]
        self._handlers: dict[type, list[Callable]] = defaultdict(list)

    @staticmethod
    def _handler_name(handler: Callable) -> str:
        """获取 handler 名称，兼容 MagicMock 等无 __name__ 的对象。"""
        return getattr(handler, "__name__", handler.__class__.__name__)

    def subscribe(self, event_type: type, handler: Callable) -> None:
        """注册事件处理器。

        Args:
            event_type: 事件类型（类）。
            handler: 处理函数，签名为 handler(event)。
        """
        if handler not in self._handlers[event_type]:
            self._handlers[event_type].append(handler)
            logger.debug("EventBus: 注册 handler %s -> %s", event_type.__name__, self._handler_name(handler))

    def unsubscribe(self, event_type: type, handler: Callable) -> None:
        """取消注册事件处理器。

        Args:
            event_type: 事件类型（类）。
            handler: 之前注册的处理函数。
        """
        try:
            self._handlers[event_type].remove(handler)
            logger.debug("EventBus: 取消注册 handler %s -> %s", event_type.__name__, self._handler_name(handler))
        except ValueError:
            logger.warning("EventBus: handler %s 未注册在 %s", self._handler_name(handler), event_type.__name__)

    def publish(self, event: Any) -> None:
        """同步分发事件给所有订阅者。

        每个 handler 用 try/except 包裹，单个 handler 失败不影响其他 handler。
        异常被 logging 记录，不吞掉。

        Args:
            event: 事件实例。
        """
        event_type = type(event)
        handlers = self._handlers.get(event_type, [])
        if not handlers:
            logger.debug("EventBus: 无 handler 注册在 %s", event_type.__name__)
            return

        logger.info("EventBus: 发布 %s -> %d 个 handler", event_type.__name__, len(handlers))
        for handler in handlers:
            try:
                handler(event)
            except Exception:
                logger.exception(
                    "EventBus: handler %s 处理 %s 时异常",
                    self._handler_name(handler),
                    event_type.__name__,
                )

    def clear(self) -> None:
        """清除所有注册（用于测试）。"""
        self._handlers.clear()
