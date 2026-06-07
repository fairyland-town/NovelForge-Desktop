"""Tests for Registry Update Handlers - CharacterHandler, StoryHandler."""

import pytest
from unittest.mock import patch, MagicMock

from events.event_bus import EventBus
from events.handlers.character_handler import CharacterHandler, _infer_relation_type
from events.handlers.story_handler import StoryHandler
from events.schemas import (
    ChapterStateExtraction,
    CharacterStateChange,
    MetadataExtracted,
    StoryChanges,
)


@pytest.fixture
def event_bus():
    return EventBus()


def make_metadata_extracted(
    chapter_number=1,
    character_changes=None,
    story_changes=None,
):
    ext = ChapterStateExtraction(
        character_changes=character_changes or [],
        story_changes=story_changes,
    )
    return MetadataExtracted(
        workspace="test_ws",
        novel_title="test_novel",
        timestamp="2026-06-06T00:00:00Z",
        chapter_number=chapter_number,
        extraction=ext,
    )


class TestCharacterHandler:
    """CharacterHandler should update CharacterRegistry and RelationshipRegistry."""

    def test_updates_character_registry(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            event = make_metadata_extracted(
                chapter_number=10,
                character_changes=[
                    CharacterStateChange(
                        name="Alice",
                        status="injured",
                        location="forest",
                        relationships={"Bob": "friend"},
                    )
                ],
            )
            handler = CharacterHandler()
            handler(event)

            from state.state_manager import StateManager
            sm = StateManager("test_ws", "test_novel")
            char_reg = sm.get_character_registry()
            alice = char_reg.get("Alice")
            assert alice is not None

    def test_updates_relationship_registry(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            event = make_metadata_extracted(
                chapter_number=10,
                character_changes=[
                    CharacterStateChange(
                        name="Alice",
                        relationships={"Bob": "close friend"},
                    )
                ],
            )
            handler = CharacterHandler()
            handler(event)

            from state.state_manager import StateManager
            sm = StateManager("test_ws", "test_novel")
            rel_reg = sm.get_relationship_registry()
            relations = rel_reg.get_relations_for("Alice")
            assert len(relations) == 1
            assert relations[0]["target"] == "Bob"

    def test_no_changes_skips(self, tmp_path):
        """Handler does nothing when there are no character changes."""
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            event = make_metadata_extracted(chapter_number=10)
            handler = CharacterHandler()
            handler(event)  # Should not raise

    def test_handler_failure_does_not_propagate(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            event = make_metadata_extracted(
                chapter_number=10,
                character_changes=[CharacterStateChange(name="Alice")],
            )
            handler = CharacterHandler()
            # Force an error by making apply_extraction fail
            with patch("data.character_registry.CharacterRegistry.apply_extraction", side_effect=Exception("boom")):
                handler(event)  # Should not raise


class TestInferRelationType:
    """_infer_relation_type should classify relation descriptions."""

    def test_love(self):
        assert _infer_relation_type("lover") == "love"
        assert _infer_relation_type("恋人") == "love"

    def test_master(self):
        assert _infer_relation_type("master") == "master"
        assert _infer_relation_type("师父") == "master"

    def test_enemy(self):
        assert _infer_relation_type("enemy") == "enemy"
        assert _infer_relation_type("仇人") == "enemy"

    def test_friend_default(self):
        assert _infer_relation_type("companion") == "friend"
        assert _infer_relation_type("伙伴") == "friend"


class TestStoryHandler:
    """StoryHandler should update StoryRegistry."""

    def test_adds_conflicts(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            event = make_metadata_extracted(
                chapter_number=10,
                story_changes=StoryChanges(
                    new_conflicts=[{"description": "war begins"}],
                ),
            )
            handler = StoryHandler()
            handler(event)

            from state.state_manager import StateManager
            sm = StateManager("test_ws", "test_novel")
            story_reg = sm.get_story_registry()
            assert len(story_reg.get_active_conflicts()) == 1

    def test_adds_dramatic_questions(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            event = make_metadata_extracted(
                chapter_number=10,
                story_changes=StoryChanges(
                    new_dramatic_questions=[{"question": "who wins?"}],
                ),
            )
            handler = StoryHandler()
            handler(event)

            from state.state_manager import StateManager
            sm = StateManager("test_ws", "test_novel")
            story_reg = sm.get_story_registry()
            assert len(story_reg.get_dramatic_questions()) == 1

    def test_adds_future_targets(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            event = make_metadata_extracted(
                chapter_number=10,
                story_changes=StoryChanges(
                    new_future_targets=[{"target": "reach the mountain"}],
                ),
            )
            handler = StoryHandler()
            handler(event)

            from state.state_manager import StateManager
            sm = StateManager("test_ws", "test_novel")
            story_reg = sm.get_story_registry()
            assert len(story_reg.get_future_targets()) == 1

    def test_no_story_changes_skips(self, tmp_path):
        """Handler does nothing when story_changes is None."""
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            event = make_metadata_extracted(chapter_number=10)
            handler = StoryHandler()
            handler(event)  # Should not raise

    def test_handler_failure_does_not_propagate(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            event = make_metadata_extracted(
                chapter_number=10,
                story_changes=StoryChanges(new_conflicts=[{"description": "war"}]),
            )
            handler = StoryHandler()
            with patch.object(handler, "_handle", side_effect=Exception("boom")):
                handler(event)  # Should not raise


class TestEventBusIntegration:
    """Handlers should work when registered on EventBus."""

    def test_full_pipeline(self, tmp_path):
        """ChapterSaved → StateExtraction → MetadataExtracted → Handlers."""
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            bus = EventBus()

            # Register handlers
            story_handler = StoryHandler()
            bus.subscribe(MetadataExtracted, story_handler)

            # Simulate MetadataExtracted
            event = make_metadata_extracted(
                chapter_number=10,
                story_changes=StoryChanges(
                    new_conflicts=[{"description": "test conflict"}],
                ),
            )
            bus.publish(event)

            # Verify
            from state.state_manager import StateManager
            sm = StateManager("test_ws", "test_novel")
            assert len(sm.get_story_registry().get_active_conflicts()) == 1
