"""Tests for unified ChapterExtractionResult schema."""

import pytest
from shared.schemas import (
    ChapterExtractionResult,
    ForeshadowingExtraction,
    CharacterExtraction,
    StoryChangesExtraction,
)


class TestForeshadowingExtraction:
    """ForeshadowingExtraction should have correct defaults."""

    def test_defaults(self):
        f = ForeshadowingExtraction()
        assert f.description == ""
        assert f.status == "planted"
        assert f.scale == "small"
        assert f.priority == "medium"
        assert f.related_characters == []

    def test_with_data(self):
        f = ForeshadowingExtraction(
            description="mystery door",
            status="planted",
            scale="large",
            priority="high",
            related_characters=["Alice"],
        )
        assert f.description == "mystery door"
        assert f.scale == "large"


class TestCharacterExtraction:
    """CharacterExtraction should have correct defaults."""

    def test_defaults(self):
        c = CharacterExtraction()
        assert c.name == ""
        assert c.status == "alive"
        assert c.key_items == []
        assert c.relationships == {}

    def test_with_data(self):
        c = CharacterExtraction(
            name="Alice",
            status="injured",
            location="forest",
            key_items=["sword"],
        )
        assert c.name == "Alice"
        assert c.status == "injured"


class TestStoryChangesExtraction:
    """StoryChangesExtraction should have correct defaults."""

    def test_defaults(self):
        s = StoryChangesExtraction()
        assert s.new_conflicts == []
        assert s.resolved_conflicts == []
        assert s.new_dramatic_questions == []
        assert s.new_future_targets == []


class TestChapterExtractionResult:
    """ChapterExtractionResult should be the unified extraction schema."""

    def test_defaults(self):
        r = ChapterExtractionResult()
        assert r.summary == ""
        assert r.tension_level == 3
        assert r.foreshadowing_updates == []
        assert r.character_changes == []
        assert r.story_changes is None

    def test_full_data(self):
        r = ChapterExtractionResult(
            summary="A battle happens.",
            state_changes="Alice injured",
            scene_location="forest",
            emotional_state="tense",
            cliffhanger="enemy appears",
            pending_actions="find medicine",
            tension_level=4,
            structured_prev_summary="Core: battle\nEnd: injured",
            foreshadowing_updates=[
                ForeshadowingExtraction(description="mystery", status="planted")
            ],
            character_changes=[
                CharacterExtraction(name="Alice", status="injured")
            ],
            story_changes=StoryChangesExtraction(
                new_conflicts=[{"description": "enemy attack"}],
            ),
        )
        assert r.summary == "A battle happens."
        assert len(r.foreshadowing_updates) == 1
        assert len(r.character_changes) == 1
        assert r.story_changes is not None
        assert len(r.story_changes.new_conflicts) == 1

    def test_json_serialization(self):
        """Schema should serialize to JSON correctly."""
        r = ChapterExtractionResult(
            summary="test",
            foreshadowing_updates=[
                ForeshadowingExtraction(description="mystery", status="planted")
            ],
        )
        data = r.model_dump()
        assert data["summary"] == "test"
        assert data["foreshadowing_updates"][0]["description"] == "mystery"
        assert data["foreshadowing_updates"][0]["status"] == "planted"

    def test_json_deserialization(self):
        """Schema should deserialize from JSON correctly."""
        data = {
            "summary": "test",
            "foreshadowing_updates": [{"description": "mystery", "status": "planted"}],
            "character_changes": [{"name": "Alice", "status": "alive"}],
            "story_changes": {"new_conflicts": [{"description": "war"}]},
        }
        r = ChapterExtractionResult.model_validate(data)
        assert r.summary == "test"
        assert len(r.foreshadowing_updates) == 1
        assert r.foreshadowing_updates[0].description == "mystery"
        assert len(r.character_changes) == 1
        assert r.story_changes is not None
        assert len(r.story_changes.new_conflicts) == 1

    def test_description_not_content(self):
        """Field name must be 'description', not 'content'."""
        r = ChapterExtractionResult(
            foreshadowing_updates=[
                ForeshadowingExtraction(description="test")
            ]
        )
        data = r.model_dump()
        assert "description" in data["foreshadowing_updates"][0]
        assert "content" not in data["foreshadowing_updates"][0]
