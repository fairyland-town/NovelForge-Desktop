"""Tests for story_changes in metadata extraction pipeline.

Verifies:
1. Extraction prompt includes story_changes schema
2. StateExtractionHandler correctly parses story_changes
3. Full pipeline: extraction → MetadataExtracted → StoryHandler → StoryRegistry
"""

import pytest
from unittest.mock import MagicMock, patch

from events.event_bus import EventBus
from events.handlers.state_extraction_handler import StateExtractionHandler, _build_story_changes
from events.handlers.story_handler import StoryHandler
from events.schemas import ChapterSaved, MetadataExtracted, StoryChanges
from state.state_manager import StateManager


class TestExtractionPrompt:
    """Verify the extraction prompt includes story_changes."""

    def test_prompt_includes_story_changes_schema(self):
        """The extraction prompt should ask LLM to output story_changes."""
        import pathlib
        pm_path = pathlib.Path(__file__).parent.parent.parent / "engine" / "prompt_manager.py"
        source = pm_path.read_text(encoding="utf-8")
        assert '"story_changes"' in source
        assert '"new_conflicts"' in source
        assert '"resolved_conflicts"' in source
        assert '"new_dramatic_questions"' in source
        assert '"new_future_targets"' in source

    def test_prompt_mentions_five_categories(self):
        """Prompt should say 'five categories' not 'four'."""
        import pathlib
        pm_path = pathlib.Path(__file__).parent.parent.parent / "engine" / "prompt_manager.py"
        source = pm_path.read_text(encoding="utf-8")
        assert "五类信息" in source

    def test_prompt_field_description_includes_story_changes(self):
        """Field description should explain story_changes sub-fields."""
        import pathlib
        pm_path = pathlib.Path(__file__).parent.parent.parent / "engine" / "prompt_manager.py"
        source = pm_path.read_text(encoding="utf-8")
        assert "new_conflicts" in source
        assert "new_dramatic_questions" in source
        assert "new_future_targets" in source


class TestBuildStoryChanges:
    """_build_story_changes() should parse raw dict into StoryChanges."""

    def test_returns_none_for_none_input(self):
        result = _build_story_changes(None)
        assert result is None

    def test_returns_none_for_empty_dict(self):
        result = _build_story_changes({})
        assert result is not None
        assert result.new_conflicts == []
        assert result.resolved_conflicts == []
        assert result.new_dramatic_questions == []
        assert result.new_future_targets == []

    def test_parses_new_conflicts(self):
        raw = {"new_conflicts": [{"description": "war begins"}]}
        result = _build_story_changes(raw)
        assert len(result.new_conflicts) == 1
        assert result.new_conflicts[0]["description"] == "war begins"

    def test_parses_resolved_conflicts(self):
        raw = {"resolved_conflicts": [{"description": "peace treaty"}]}
        result = _build_story_changes(raw)
        assert len(result.resolved_conflicts) == 1

    def test_parses_dramatic_questions(self):
        raw = {"new_dramatic_questions": [{"question": "who wins?"}]}
        result = _build_story_changes(raw)
        assert len(result.new_dramatic_questions) == 1
        assert result.new_dramatic_questions[0]["question"] == "who wins?"

    def test_parses_future_targets(self):
        raw = {"new_future_targets": [{"target": "reach the mountain"}]}
        result = _build_story_changes(raw)
        assert len(result.new_future_targets) == 1

    def test_parses_all_fields(self):
        raw = {
            "new_conflicts": [{"description": "conflict1"}],
            "resolved_conflicts": [{"description": "resolved1"}],
            "new_dramatic_questions": [{"question": "q1"}],
            "new_future_targets": [{"target": "t1"}],
        }
        result = _build_story_changes(raw)
        assert len(result.new_conflicts) == 1
        assert len(result.resolved_conflicts) == 1
        assert len(result.new_dramatic_questions) == 1
        assert len(result.new_future_targets) == 1


class TestStateExtractionHandlerStoryChanges:
    """StateExtractionHandler should pass story_changes through to MetadataExtracted."""

    def test_handler_passes_story_changes(self):
        """Handler should include story_changes in MetadataExtracted event."""
        event_bus = EventBus()
        extraction_fn = MagicMock(return_value={
            "character_changes": [],
            "foreshadowing_updates": [],
            "story_changes": {
                "new_conflicts": [{"description": "test conflict"}],
                "new_dramatic_questions": [{"question": "test question"}],
            },
        })
        handler = StateExtractionHandler(event_bus, extraction_fn=extraction_fn)

        metadata_handler = MagicMock()
        event_bus.subscribe(MetadataExtracted, metadata_handler)

        event = ChapterSaved(
            workspace="ws",
            novel_title="novel",
            timestamp="2026-06-06T00:00:00Z",
            chapter_number=1,
            chapter_data={"content": "test"},
        )
        handler(event)

        metadata_event = metadata_handler.call_args[0][0]
        assert metadata_event.extraction.story_changes is not None
        assert len(metadata_event.extraction.story_changes.new_conflicts) == 1
        assert len(metadata_event.extraction.story_changes.new_dramatic_questions) == 1

    def test_handler_handles_missing_story_changes(self):
        """Handler should handle extraction without story_changes gracefully."""
        event_bus = EventBus()
        extraction_fn = MagicMock(return_value={
            "character_changes": [],
            "foreshadowing_updates": [],
            # No story_changes key
        })
        handler = StateExtractionHandler(event_bus, extraction_fn=extraction_fn)

        metadata_handler = MagicMock()
        event_bus.subscribe(MetadataExtracted, metadata_handler)

        event = ChapterSaved(
            workspace="ws",
            novel_title="novel",
            timestamp="2026-06-06T00:00:00Z",
            chapter_number=1,
            chapter_data={"content": "test"},
        )
        handler(event)

        metadata_event = metadata_handler.call_args[0][0]
        assert metadata_event.extraction.story_changes is None


class TestFullPipeline:
    """Full pipeline: extraction → MetadataExtracted → StoryHandler → StoryRegistry."""

    def test_story_changes_flow_to_registry(self, tmp_path):
        """story_changes from extraction should end up in StoryRegistry."""
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            event_bus = EventBus()

            # Mock extraction that returns story_changes
            extraction_fn = MagicMock(return_value={
                "character_changes": [],
                "foreshadowing_updates": [],
                "story_changes": {
                    "new_conflicts": [{"description": "魔道入侵"}],
                    "new_dramatic_questions": [{"question": "苏尘能否突破?"}],
                    "new_future_targets": [{"target": "前往北荒"}],
                },
            })

            # Set up the pipeline
            extraction_handler = StateExtractionHandler(event_bus, extraction_fn=extraction_fn)
            story_handler = StoryHandler()

            event_bus.subscribe(ChapterSaved, extraction_handler)
            event_bus.subscribe(MetadataExtracted, story_handler)

            # Publish ChapterSaved
            event = ChapterSaved(
                workspace="test_ws",
                novel_title="test_novel",
                timestamp="2026-06-06T00:00:00Z",
                chapter_number=42,
                chapter_data={"content": "test"},
            )
            event_bus.publish(event)

            # Verify StoryRegistry has the data
            sm = StateManager("test_ws", "test_novel")
            story_reg = sm.get_story_registry()

            conflicts = story_reg.get_active_conflicts()
            assert len(conflicts) == 1
            assert conflicts[0]["description"] == "魔道入侵"
            assert conflicts[0]["chapter_number"] == 42

            questions = story_reg.get_dramatic_questions()
            assert len(questions) == 1
            assert questions[0]["question"] == "苏尘能否突破?"

            targets = story_reg.get_future_targets()
            assert len(targets) == 1
            assert targets[0]["target"] == "前往北荒"

    def test_context_reflects_registry_data(self, tmp_path):
        """StoryRegistry data should appear in build_context_for_chapter()."""
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            event_bus = EventBus()

            extraction_fn = MagicMock(return_value={
                "character_changes": [],
                "foreshadowing_updates": [],
                "story_changes": {
                    "new_conflicts": [{"description": "魔道入侵"}],
                    "new_dramatic_questions": [{"question": "苏尘能否突破?"}],
                    "new_future_targets": [{"target": "前往北荒"}],
                },
            })

            extraction_handler = StateExtractionHandler(event_bus, extraction_fn=extraction_fn)
            story_handler = StoryHandler()

            event_bus.subscribe(ChapterSaved, extraction_handler)
            event_bus.subscribe(MetadataExtracted, story_handler)

            event = ChapterSaved(
                workspace="test_ws",
                novel_title="test_novel",
                timestamp="2026-06-06T00:00:00Z",
                chapter_number=42,
                chapter_data={"content": "test"},
            )
            event_bus.publish(event)

            # Verify context output
            sm = StateManager("test_ws", "test_novel")
            ctx = sm.get_story_registry().build_context_for_chapter()
            assert "魔道入侵" in ctx
            assert "苏尘能否突破?" in ctx
            assert "前往北荒" in ctx
