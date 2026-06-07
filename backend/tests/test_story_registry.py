"""Tests for StoryRegistry - runtime story state layer."""

import pytest
from unittest.mock import patch

from state.state_manager import StateManager


@pytest.fixture
def registry(tmp_path):
    """Create a StoryRegistry via StateManager."""
    with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
        sm = StateManager("test_ws", "test_novel")
        yield sm.get_story_registry()


class TestConflicts:
    """StoryRegistry should manage conflicts."""

    def test_add_conflict(self, registry):
        conflict = registry.add_conflict("魔道入侵", chapter_number=10)
        assert conflict["description"] == "魔道入侵"
        assert conflict["chapter_number"] == 10
        assert conflict["source"] == "metadata_extraction"
        assert "id" in conflict

    def test_get_active_conflicts(self, registry):
        registry.add_conflict("冲突1", 10)
        registry.add_conflict("冲突2", 20)
        active = registry.get_active_conflicts()
        assert len(active) == 2

    def test_resolve_conflict(self, registry):
        conflict = registry.add_conflict("魔道入侵", 10)
        result = registry.resolve_conflict(conflict["id"], 50)
        assert result is True
        assert len(registry.get_active_conflicts()) == 0
        assert len(registry.get_resolved_conflicts()) == 1
        assert registry.get_resolved_conflicts()[0]["resolved_chapter"] == 50

    def test_resolve_nonexistent_conflict(self, registry):
        result = registry.resolve_conflict("nonexistent", 50)
        assert result is False


class TestDramaticQuestions:
    """StoryRegistry should manage dramatic questions."""

    def test_add_dramatic_question(self, registry):
        dq = registry.add_dramatic_question("苏尘能否突破?", chapter_number=10)
        assert dq["question"] == "苏尘能否突破?"
        assert dq["chapter_number"] == 10

    def test_get_dramatic_questions(self, registry):
        registry.add_dramatic_question("问题1", 10)
        registry.add_dramatic_question("问题2", 20)
        questions = registry.get_dramatic_questions()
        assert len(questions) == 2

    def test_resolve_dramatic_question(self, registry):
        dq = registry.add_dramatic_question("苏尘能否突破?", 10)
        result = registry.resolve_dramatic_question(dq["id"], 50)
        assert result is True
        assert len(registry.get_dramatic_questions()) == 0

    def test_resolve_nonexistent_question(self, registry):
        result = registry.resolve_dramatic_question("nonexistent", 50)
        assert result is False


class TestFutureTargets:
    """StoryRegistry should manage future targets."""

    def test_add_future_target(self, registry):
        ft = registry.add_future_target("苏尘前往青云宗", chapter_number=10)
        assert ft["target"] == "苏尘前往青云宗"
        assert ft["chapter_number"] == 10

    def test_get_future_targets(self, registry):
        registry.add_future_target("目标1", 10)
        registry.add_future_target("目标2", 20)
        targets = registry.get_future_targets()
        assert len(targets) == 2

    def test_remove_future_target(self, registry):
        ft = registry.add_future_target("苏尘前往青云宗", 10)
        result = registry.remove_future_target(ft["id"])
        assert result is True
        assert len(registry.get_future_targets()) == 0

    def test_remove_nonexistent_target(self, registry):
        result = registry.remove_future_target("nonexistent")
        assert result is False


class TestPersistence:
    """StoryRegistry should persist data across instances."""

    def test_data_persists(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            sm = StateManager("ws", "novel")
            reg = sm.get_story_registry()
            reg.add_conflict("冲突1", 10)
            # Create new instance
            sm2 = StateManager("ws", "novel")
            reg2 = sm2.get_story_registry()
            assert len(reg2.get_active_conflicts()) == 1


class TestChapterNumberTracking:
    """All records should include chapter_number (ADR-014)."""

    def test_conflict_has_chapter_number(self, registry):
        conflict = registry.add_conflict("test", chapter_number=42)
        assert conflict["chapter_number"] == 42

    def test_dramatic_question_has_chapter_number(self, registry):
        dq = registry.add_dramatic_question("test", chapter_number=42)
        assert dq["chapter_number"] == 42

    def test_future_target_has_chapter_number(self, registry):
        ft = registry.add_future_target("test", chapter_number=42)
        assert ft["chapter_number"] == 42
