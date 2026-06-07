"""Tests for StateExtractionHandler - ChapterSaved → MetadataExtracted."""

import pytest
from unittest.mock import MagicMock

from events.event_bus import EventBus
from events.handlers.state_extraction_handler import StateExtractionHandler
from events.schemas import ChapterSaved, MetadataExtracted


@pytest.fixture
def event_bus():
    return EventBus()


def make_chapter_saved(chapter_number=1, content="test content"):
    return ChapterSaved(
        workspace="ws",
        novel_title="novel",
        timestamp="2026-06-06T00:00:00Z",
        chapter_number=chapter_number,
        chapter_data={"title": f"Ch{chapter_number}", "content": content},
    )


class TestStateExtractionHandler:
    """StateExtractionHandler should extract metadata and publish MetadataExtracted."""

    def test_publishes_metadata_extracted(self, event_bus):
        """Handler publishes MetadataExtracted after extraction."""
        extraction_fn = MagicMock(return_value={
            "character_changes": [{"name": "Alice", "status": "alive"}],
            "foreshadowing_updates": [{"description": "mystery", "status": "planted"}],
        })
        handler = StateExtractionHandler(event_bus, extraction_fn=extraction_fn)

        metadata_handler = MagicMock()
        event_bus.subscribe(MetadataExtracted, metadata_handler)

        event = make_chapter_saved(42)
        handler(event)

        metadata_handler.assert_called_once()
        metadata_event = metadata_handler.call_args[0][0]
        assert metadata_event.chapter_number == 42
        assert metadata_event.workspace == "ws"
        assert metadata_event.novel_title == "novel"

    def test_extraction_fn_called_with_correct_args(self, event_bus):
        """extraction_fn receives chapter_data and chapter_number."""
        extraction_fn = MagicMock(return_value={
            "character_changes": [],
            "foreshadowing_updates": [],
        })
        handler = StateExtractionHandler(event_bus, extraction_fn=extraction_fn)

        event = make_chapter_saved(42, "chapter content")
        handler(event)

        extraction_fn.assert_called_once()
        args = extraction_fn.call_args[0]
        assert args[0]["content"] == "chapter content"
        assert args[1] == 42

    def test_character_changes_parsed(self, event_bus):
        """Character changes are correctly parsed into CharacterStateChange objects."""
        extraction_fn = MagicMock(return_value={
            "character_changes": [
                {
                    "name": "Alice",
                    "status": "injured",
                    "location": "forest",
                    "key_items": ["sword"],
                    "relationships": {"Bob": "friend"},
                    "significant_events": ["fought dragon"],
                }
            ],
            "foreshadowing_updates": [],
        })
        handler = StateExtractionHandler(event_bus, extraction_fn=extraction_fn)

        metadata_handler = MagicMock()
        event_bus.subscribe(MetadataExtracted, metadata_handler)

        handler(make_chapter_saved())

        event = metadata_handler.call_args[0][0]
        change = event.extraction.character_changes[0]
        assert change.name == "Alice"
        assert change.status == "injured"
        assert change.location == "forest"
        assert change.key_items == ["sword"]

    def test_foreshadowing_updates_parsed(self, event_bus):
        """Foreshadowing updates are correctly parsed."""
        extraction_fn = MagicMock(return_value={
            "character_changes": [],
            "foreshadowing_updates": [
                {
                    "description": "mysterious door",
                    "status": "planted",
                    "scale": "large",
                    "priority": "high",
                    "related_characters": ["Alice"],
                }
            ],
        })
        handler = StateExtractionHandler(event_bus, extraction_fn=extraction_fn)

        metadata_handler = MagicMock()
        event_bus.subscribe(MetadataExtracted, metadata_handler)

        handler(make_chapter_saved())

        event = metadata_handler.call_args[0][0]
        update = event.extraction.foreshadowing_updates[0]
        assert update.description == "mysterious door"
        assert update.scale == "large"

    def test_story_changes_parsed(self, event_bus):
        """Story changes are correctly parsed into StoryChanges."""
        extraction_fn = MagicMock(return_value={
            "character_changes": [],
            "foreshadowing_updates": [],
            "story_changes": {
                "new_conflicts": [{"desc": "war"}],
                "new_dramatic_questions": [{"q": "who wins?"}],
            },
        })
        handler = StateExtractionHandler(event_bus, extraction_fn=extraction_fn)

        metadata_handler = MagicMock()
        event_bus.subscribe(MetadataExtracted, metadata_handler)

        handler(make_chapter_saved())

        event = metadata_handler.call_args[0][0]
        assert event.extraction.story_changes is not None
        assert len(event.extraction.story_changes.new_conflicts) == 1

    def test_handler_failure_does_not_propagate(self, event_bus):
        """Handler exceptions are caught and logged, not propagated."""
        extraction_fn = MagicMock(side_effect=ValueError("LLM failed"))
        handler = StateExtractionHandler(event_bus, extraction_fn=extraction_fn)

        # Should not raise
        handler(make_chapter_saved())


class TestRegistration:
    """Handler should integrate with EventBus subscribe/publish."""

    def test_handler_registered_as_subscriber(self, event_bus):
        """Handler can be registered via event_bus.subscribe."""
        extraction_fn = MagicMock(return_value={
            "character_changes": [],
            "foreshadowing_updates": [],
        })
        handler = StateExtractionHandler(event_bus, extraction_fn=extraction_fn)
        event_bus.subscribe(ChapterSaved, handler)

        metadata_handler = MagicMock()
        event_bus.subscribe(MetadataExtracted, metadata_handler)

        event_bus.publish(make_chapter_saved())

        metadata_handler.assert_called_once()
