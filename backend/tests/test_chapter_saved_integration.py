"""Tests for ChapterSaved event integration in StorageDriver."""

import pytest
from unittest.mock import MagicMock, patch

from data.local_json_driver import LocalJsonDriver
from events.event_bus import EventBus


@pytest.fixture
def event_bus():
    return EventBus()


@pytest.fixture
def driver_with_bus(tmp_path, event_bus):
    with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
        yield LocalJsonDriver(event_bus=event_bus)


@pytest.fixture
def driver_without_bus(tmp_path):
    with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
        yield LocalJsonDriver()


class TestChapterSavedEvent:
    """save_chapter() should publish ChapterSaved event after success."""

    def test_event_published_on_save(self, driver_with_bus, event_bus):
        """ChapterSaved event is published when save succeeds."""
        handler = MagicMock()
        from events.schemas import ChapterSaved
        event_bus.subscribe(ChapterSaved, handler)

        driver_with_bus.save_chapter(1, {"title": "Ch1", "content": "..."}, "ws", "novel")

        handler.assert_called_once()
        event = handler.call_args[0][0]
        assert event.chapter_number == 1
        assert event.workspace == "ws"
        assert event.novel_title == "novel"
        assert event.chapter_data["title"] == "Ch1"

    def test_event_not_published_without_bus(self, driver_without_bus):
        """No error when event_bus is None."""
        driver_without_bus.save_chapter(1, {"title": "Ch1", "content": "..."}, "ws", "novel")
        # Should not raise

    def test_event_has_timestamp(self, driver_with_bus, event_bus):
        """ChapterSaved event includes timestamp."""
        handler = MagicMock()
        from events.schemas import ChapterSaved
        event_bus.subscribe(ChapterSaved, handler)

        driver_with_bus.save_chapter(1, {"title": "Ch1"}, "ws", "novel")

        event = handler.call_args[0][0]
        assert event.timestamp is not None
        assert "T" in event.timestamp  # ISO format

    def test_handler_failure_does_not_affect_save(self, driver_with_bus, event_bus):
        """If event handler raises, the save still succeeded."""
        from events.schemas import ChapterSaved
        event_bus.subscribe(ChapterSaved, MagicMock(side_effect=ValueError("boom")))

        # Should not raise
        driver_with_bus.save_chapter(1, {"title": "Ch1", "content": "..."}, "ws", "novel")

        # Data should still be saved
        loaded = driver_with_bus.load_chapter(1, "ws", "novel")
        assert loaded["title"] == "Ch1"


class TestBackwardCompatibility:
    """save_chapter() behavior unchanged when no event_bus."""

    def test_save_chapter_still_works(self, driver_without_bus):
        """Normal save_chapter works without event_bus."""
        driver_without_bus.save_chapter(1, {"title": "Ch1", "content": "text"}, "ws", "novel")
        loaded = driver_without_bus.load_chapter(1, "ws", "novel")
        assert loaded["title"] == "Ch1"
        assert loaded["content"] == "text"

    def test_other_methods_unaffected(self, driver_with_bus):
        """save_draft, save_ideas etc. don't publish events."""
        handler = MagicMock()
        from events.schemas import ChapterSaved
        driver_with_bus._event_bus.subscribe(ChapterSaved, handler)

        driver_with_bus.save_draft({"style": "玄幻"}, "ws", "novel")
        handler.assert_not_called()  # Only save_chapter publishes
