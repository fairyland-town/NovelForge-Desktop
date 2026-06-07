"""Tests for event schemas - BaseEvent, ChapterSaved, MetadataExtracted."""

import pytest
from events.schemas import (
    BaseEvent,
    ChapterSaved,
    MetadataExtracted,
    ChapterStateExtraction,
    CharacterStateChange,
    ForeshadowingUpdate,
    StoryChanges,
)


class TestBaseEvent:
    """BaseEvent should define common fields."""

    def test_base_event_fields(self):
        event = BaseEvent(
            workspace="ws",
            novel_title="novel",
            timestamp="2026-06-06T00:00:00Z",
        )
        assert event.workspace == "ws"
        assert event.novel_title == "novel"
        assert event.timestamp == "2026-06-06T00:00:00Z"


class TestChapterSaved:
    """ChapterSaved should extend BaseEvent with chapter data."""

    def test_chapter_saved_fields(self):
        event = ChapterSaved(
            workspace="ws",
            novel_title="novel",
            timestamp="2026-06-06T00:00:00Z",
            chapter_number=1,
            chapter_data={"title": "第一章", "content": "..."},
        )
        assert event.chapter_number == 1
        assert event.chapter_data["title"] == "第一章"
        assert isinstance(event, BaseEvent)


class TestCharacterStateChange:
    """CharacterStateChange should have correct defaults."""

    def test_defaults(self):
        change = CharacterStateChange(name="Alice")
        assert change.name == "Alice"
        assert change.status == "alive"
        assert change.key_items == []
        assert change.relationships == {}
        assert change.significant_events == []


class TestForeshadowingUpdate:
    """ForeshadowingUpdate should have correct defaults."""

    def test_defaults(self):
        update = ForeshadowingUpdate(description="伏笔")
        assert update.description == "伏笔"
        assert update.status == "planted"
        assert update.scale == "small"
        assert update.priority == "medium"
        assert update.related_characters == []


class TestStoryChanges:
    """StoryChanges should have correct defaults."""

    def test_defaults(self):
        changes = StoryChanges()
        assert changes.new_conflicts == []
        assert changes.resolved_conflicts == []
        assert changes.new_dramatic_questions == []
        assert changes.new_future_targets == []


class TestChapterStateExtraction:
    """ChapterStateExtraction should combine all extraction types."""

    def test_empty_extraction(self):
        ext = ChapterStateExtraction()
        assert ext.character_changes == []
        assert ext.foreshadowing_updates == []
        assert ext.story_changes is None

    def test_with_data(self):
        ext = ChapterStateExtraction(
            character_changes=[CharacterStateChange(name="Alice")],
            foreshadowing_updates=[ForeshadowingUpdate(description="伏笔")],
            story_changes=StoryChanges(new_conflicts=[{"desc": "conflict"}]),
        )
        assert len(ext.character_changes) == 1
        assert len(ext.foreshadowing_updates) == 1
        assert ext.story_changes is not None
        assert len(ext.story_changes.new_conflicts) == 1


class TestMetadataExtracted:
    """MetadataExtracted should carry extraction data."""

    def test_metadata_extracted_fields(self):
        ext = ChapterStateExtraction(
            character_changes=[CharacterStateChange(name="Alice")],
        )
        event = MetadataExtracted(
            workspace="ws",
            novel_title="novel",
            timestamp="2026-06-06T00:00:00Z",
            chapter_number=1,
            extraction=ext,
        )
        assert event.chapter_number == 1
        assert len(event.extraction.character_changes) == 1
        assert isinstance(event, BaseEvent)
