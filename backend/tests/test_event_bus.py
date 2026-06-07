"""Tests for EventBus - synchronous in-process event bus."""

import logging
import pytest
from unittest.mock import MagicMock

from events.event_bus import EventBus


@pytest.fixture
def bus():
    return EventBus()


class TestSubscribe:
    """EventBus.subscribe() should register handlers."""

    def test_subscribe_single_handler(self, bus):
        """subscribe() registers a handler for an event type."""
        handler = MagicMock()
        bus.subscribe(dict, handler)
        bus.publish({"key": "value"})
        handler.assert_called_once_with({"key": "value"})

    def test_subscribe_multiple_handlers(self, bus):
        """subscribe() supports multiple handlers for the same event type."""
        h1 = MagicMock()
        h2 = MagicMock()
        bus.subscribe(dict, h1)
        bus.subscribe(dict, h2)
        bus.publish({"x": 1})
        h1.assert_called_once()
        h2.assert_called_once()

    def test_subscribe_no_duplicates(self, bus):
        """subscribe() does not register the same handler twice."""
        handler = MagicMock()
        bus.subscribe(dict, handler)
        bus.subscribe(dict, handler)
        bus.publish({"x": 1})
        handler.assert_called_once()

    def test_subscribe_different_event_types(self, bus):
        """subscribe() registers handlers per event type independently."""
        dict_handler = MagicMock()
        list_handler = MagicMock()
        bus.subscribe(dict, dict_handler)
        bus.subscribe(list, list_handler)
        bus.publish({"x": 1})
        dict_handler.assert_called_once()
        list_handler.assert_not_called()


class TestPublish:
    """EventBus.publish() should dispatch events synchronously."""

    def test_publish_calls_handler_with_event(self, bus):
        """publish() passes the event object to the handler."""
        handler = MagicMock()
        event = {"data": "test"}
        bus.subscribe(dict, handler)
        bus.publish(event)
        handler.assert_called_once_with(event)

    def test_publish_no_handlers(self, bus):
        """publish() does nothing when no handlers are registered."""
        bus.publish({"x": 1})  # should not raise

    def test_publish_calls_handlers_in_order(self, bus):
        """publish() calls handlers in registration order."""
        call_order = []
        h1 = MagicMock(side_effect=lambda e: call_order.append(1))
        h2 = MagicMock(side_effect=lambda e: call_order.append(2))
        bus.subscribe(dict, h1)
        bus.subscribe(dict, h2)
        bus.publish({"x": 1})
        assert call_order == [1, 2]


class TestHandlerIsolation:
    """EventBus should isolate handler failures."""

    def test_failing_handler_does_not_affect_others(self, bus):
        """A handler that raises does not prevent other handlers from running."""
        failing = MagicMock(side_effect=ValueError("boom"))
        succeeding = MagicMock()
        bus.subscribe(dict, failing)
        bus.subscribe(dict, succeeding)
        bus.publish({"x": 1})
        succeeding.assert_called_once()

    def test_failing_handler_is_logged(self, bus, caplog):
        """A handler that raises logs the exception."""
        failing = MagicMock(side_effect=ValueError("boom"))
        bus.subscribe(dict, failing)
        with caplog.at_level(logging.ERROR):
            bus.publish({"x": 1})
        assert "boom" in caplog.text


class TestUnsubscribe:
    """EventBus.unsubscribe() should remove handlers."""

    def test_unsubscribe_removes_handler(self, bus):
        """unsubscribe() stops the handler from receiving events."""
        handler = MagicMock()
        bus.subscribe(dict, handler)
        bus.unsubscribe(dict, handler)
        bus.publish({"x": 1})
        handler.assert_not_called()

    def test_unsubscribe_nonexistent_handler(self, bus):
        """unsubscribe() does not raise for unregistered handler."""
        handler = MagicMock()
        bus.unsubscribe(dict, handler)  # should not raise


class TestClear:
    """EventBus.clear() should remove all handlers."""

    def test_clear_removes_all_handlers(self, bus):
        handler = MagicMock()
        bus.subscribe(dict, handler)
        bus.clear()
        bus.publish({"x": 1})
        handler.assert_not_called()


class TestPydanticEvent:
    """EventBus should work with Pydantic model events."""

    def test_publish_pydantic_model(self, bus):
        """publish() works with Pydantic BaseModel instances."""
        from pydantic import BaseModel

        class TestEvent(BaseModel):
            name: str
            value: int

        handler = MagicMock()
        bus.subscribe(TestEvent, handler)
        event = TestEvent(name="test", value=42)
        bus.publish(event)
        handler.assert_called_once_with(event)
        assert handler.call_args[0][0].name == "test"
