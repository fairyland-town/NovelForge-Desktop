"""Tests for StoryRegistry → load_registry_context pipeline.

Verifies:
1. StoryRegistry.build_context_for_chapter() outputs correct format
2. load_registry_context() returns 4-tuple with story_context
3. PromptManager integration (code-level verification, not runtime due to engine mocks)
"""

import pytest
from unittest.mock import patch

from state.state_manager import StateManager
from state.registries.story_registry import StoryRegistry


@pytest.fixture
def sm(tmp_path):
    with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
        yield StateManager("test_ws", "test_novel")


@pytest.fixture
def populated_registry(sm):
    """StoryRegistry with test data."""
    reg = sm.get_story_registry()
    reg.add_conflict("魔道入侵青云宗", chapter_number=10)
    reg.add_conflict("苏尘体内封印松动", chapter_number=15)
    reg.add_dramatic_question("苏尘能否突破金丹期?", chapter_number=10)
    reg.add_future_target("苏尘前往北荒寻找解药", chapter_number=20)
    return reg


class TestBuildContextForChapter:
    """StoryRegistry.build_context_for_chapter() should format story state."""

    def test_empty_registry_returns_empty(self, sm):
        reg = sm.get_story_registry()
        ctx = reg.build_context_for_chapter()
        assert ctx == ""

    def test_contains_active_conflicts(self, populated_registry):
        ctx = populated_registry.build_context_for_chapter()
        assert "【当前核心冲突】" in ctx
        assert "魔道入侵青云宗" in ctx
        assert "苏尘体内封印松动" in ctx

    def test_contains_dramatic_questions(self, populated_registry):
        ctx = populated_registry.build_context_for_chapter()
        assert "【当前戏剧问题】" in ctx
        assert "苏尘能否突破金丹期?" in ctx

    def test_contains_future_targets(self, populated_registry):
        ctx = populated_registry.build_context_for_chapter()
        assert "【未来剧情目标】" in ctx
        assert "苏尘前往北荒寻找解药" in ctx

    def test_contains_chapter_numbers(self, populated_registry):
        ctx = populated_registry.build_context_for_chapter()
        assert "第10章" in ctx
        assert "第15章" in ctx
        assert "第20章" in ctx

    def test_respects_max_chars(self, populated_registry):
        ctx = populated_registry.build_context_for_chapter(max_chars=100)
        assert len(ctx) <= 200  # some overflow allowed for truncation message

    def test_resolved_conflicts_not_shown(self, sm):
        reg = sm.get_story_registry()
        c = reg.add_conflict("冲突1", 10)
        reg.resolve_conflict(c["id"], 20)
        ctx = reg.build_context_for_chapter()
        # Resolved conflicts should not appear in active conflicts section
        assert "【当前核心冲突】" not in ctx

    def test_output_format_sections(self, populated_registry):
        """Output should have the three main sections."""
        ctx = populated_registry.build_context_for_chapter()
        assert "【故事当前状态】" in ctx
        assert "【当前核心冲突】" in ctx
        assert "【当前戏剧问题】" in ctx
        assert "【未来剧情目标】" in ctx


class TestLoadRegistryContext:
    """load_registry_context() should include story_context."""

    def test_returns_five_tuple(self, sm, populated_registry):
        from api.deps import load_registry_context
        result = load_registry_context("test_ws", "test_novel", 25)
        assert len(result) == 5

    def test_story_context_is_fourth_element(self, sm, populated_registry):
        from api.deps import load_registry_context
        char_ctx, fs_ctx, smart_ctx, story_ctx, rel_ctx = load_registry_context(
            "test_ws", "test_novel", 25
        )
        assert "【当前核心冲突】" in story_ctx
        assert "魔道入侵青云宗" in story_ctx

    def test_empty_registry_returns_empty_story_context(self, sm):
        from api.deps import load_registry_context
        _, _, _, story_ctx, _ = load_registry_context("test_ws", "test_novel", 25)
        assert story_ctx == ""

    def test_story_context_independent_of_other_contexts(self, sm, populated_registry):
        """story_context should be populated even if other contexts are empty."""
        from api.deps import load_registry_context
        char_ctx, fs_ctx, smart_ctx, story_ctx, rel_ctx = load_registry_context(
            "test_ws", "test_novel", 25
        )
        # char_ctx and smart_ctx may be empty (no character names, no outline)
        # but story_ctx should be populated
        assert story_ctx != ""


class TestPromptManagerCodeVerification:
    """Verify PromptManager code accepts story_context parameter."""

    def test_prompt_manager_signature_has_story_context(self):
        """PromptManager.build_chapter_system_prompt should accept story_context."""
        import inspect
        import importlib.util
        import pathlib

        # Read the source file directly
        pm_path = pathlib.Path(__file__).parent.parent.parent / "engine" / "prompt_manager.py"
        source = pm_path.read_text(encoding="utf-8")

        # Verify the function signature includes story_context
        assert "story_context: str = \"\"" in source

    def test_prompt_manager_injects_story_context(self):
        """PromptManager should inject story_context into prompt."""
        import pathlib

        pm_path = pathlib.Path(__file__).parent.parent.parent / "engine" / "prompt_manager.py"
        source = pm_path.read_text(encoding="utf-8")

        # Verify the injection code exists
        assert "if story_context:" in source
        assert "budget.consume_or_omit(block, label=\"故事状态\")" in source

    def test_generation_service_passes_story_context(self):
        """Generation service should pass story_context to PromptManager."""
        import pathlib

        gs_path = pathlib.Path(__file__).parent.parent.parent / "backend" / "services" / "generation_service.py"
        source = gs_path.read_text(encoding="utf-8")

        # Verify story_context parameter exists
        assert "story_context: str = \"\"" in source
        assert "story_context=story_context" in source

    def test_generation_routes_pass_story_context(self):
        """Generation routes should pass story_context from load_registry_context."""
        import pathlib

        routes_path = pathlib.Path(__file__).parent.parent.parent / "backend" / "api" / "routes" / "generation.py"
        source = routes_path.read_text(encoding="utf-8")

        # Verify the 5-tuple unpacking
        assert "story_ctx" in source
        assert "story_context=story_ctx" in source
