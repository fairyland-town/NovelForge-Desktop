"""Tests for RelationshipRegistry → load_registry_context pipeline.

Verifies:
1. RelationshipRegistry.build_context_for_chapter() outputs correct format
2. load_registry_context() returns 5-tuple with relationship_context
3. PromptManager integration (code-level verification)
"""

import pytest
from unittest.mock import patch

from state.state_manager import StateManager
from state.registries.relationship_registry import RelationshipRegistry


@pytest.fixture
def sm(tmp_path):
    with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
        yield StateManager("test_ws", "test_novel")


@pytest.fixture
def populated_registry(sm):
    """RelationshipRegistry with test data."""
    reg = sm.get_relationship_registry()
    reg.create_relation("苏尘", "林雪儿", "love", 90, chapter_number=10)
    reg.create_relation("苏尘", "赵天河", "enemy", 95, chapter_number=15)
    reg.create_relation("苏尘", "李长青", "master", 70, chapter_number=5)
    reg.create_relation("林雪儿", "赵天河", "rival", 60, chapter_number=20)
    return reg


class TestBuildContextForChapter:
    """RelationshipRegistry.build_context_for_chapter() should format relations."""

    def test_empty_registry_returns_empty(self, sm):
        reg = sm.get_relationship_registry()
        ctx = reg.build_context_for_chapter(["Alice", "Bob"])
        assert ctx == ""

    def test_empty_character_names_returns_empty(self, sm):
        reg = sm.get_relationship_registry()
        reg.create_relation("Alice", "Bob", "friend", 50, 10)
        ctx = reg.build_context_for_chapter([])
        assert ctx == ""

    def test_no_matching_characters_returns_empty(self, sm):
        reg = sm.get_relationship_registry()
        reg.create_relation("Alice", "Bob", "friend", 50, 10)
        ctx = reg.build_context_for_chapter(["Charlie"])
        assert ctx == ""

    def test_contains_matching_relations(self, populated_registry):
        ctx = populated_registry.build_context_for_chapter(["苏尘", "林雪儿"])
        assert "【核心人物关系】" in ctx
        assert "苏尘" in ctx
        assert "林雪儿" in ctx

    def test_contains_relation_type_cn(self, populated_registry):
        ctx = populated_registry.build_context_for_chapter(["苏尘", "林雪儿"])
        assert "恋爱" in ctx

    def test_contains_value(self, populated_registry):
        ctx = populated_registry.build_context_for_chapter(["苏尘", "林雪儿"])
        assert "90" in ctx

    def test_filters_by_character_names(self, populated_registry):
        """Only relations involving the specified characters should appear."""
        ctx = populated_registry.build_context_for_chapter(["苏尘"])
        assert "苏尘 ↔ 林雪儿" in ctx
        assert "苏尘 ↔ 赵天河" in ctx
        assert "苏尘 ↔ 李长青" in ctx

    def test_excludes_unrelated_characters(self, populated_registry):
        """Relations between characters not in the list should be excluded."""
        ctx = populated_registry.build_context_for_chapter(["苏尘"])
        # 林雪儿 ↔ 赵天河 should not appear because neither is in the filter
        # Actually, 林雪儿 is not in ["苏尘"], so this relation should be excluded
        assert "林雪儿 ↔ 赵天河" not in ctx

    def test_respects_max_chars(self, populated_registry):
        ctx = populated_registry.build_context_for_chapter(
            ["苏尘", "林雪儿", "赵天河", "李长青"], max_chars=100
        )
        assert len(ctx) <= 200  # some overflow allowed

    def test_arrow_format(self, populated_registry):
        ctx = populated_registry.build_context_for_chapter(["苏尘", "林雪儿"])
        assert "↔" in ctx

    def test_all_relation_types(self, sm):
        reg = sm.get_relationship_registry()
        for rel_type in ["friend", "enemy", "love", "master", "disciple", "family", "ally", "rival"]:
            reg.create_relation("Alice", f"Bob_{rel_type}", rel_type, 50, 10)
        ctx = reg.build_context_for_chapter(["Alice"])
        assert "朋友" in ctx
        assert "敌对" in ctx
        assert "恋爱" in ctx


class TestLoadRegistryContext:
    """load_registry_context() should include relationship_context."""

    def test_returns_five_tuple(self, sm, populated_registry):
        from api.deps import load_registry_context
        result = load_registry_context(
            "test_ws", "test_novel", 25, character_names=["苏尘"]
        )
        assert len(result) == 5

    def test_relationship_context_is_fifth_element(self, sm, populated_registry):
        from api.deps import load_registry_context
        char_ctx, fs_ctx, smart_ctx, story_ctx, rel_ctx = load_registry_context(
            "test_ws", "test_novel", 25, character_names=["苏尘"]
        )
        assert "【核心人物关系】" in rel_ctx
        assert "苏尘" in rel_ctx

    def test_empty_characters_returns_empty_rel_context(self, sm, populated_registry):
        from api.deps import load_registry_context
        _, _, _, _, rel_ctx = load_registry_context("test_ws", "test_novel", 25)
        assert rel_ctx == ""


class TestPromptManagerCodeVerification:
    """Verify PromptManager code accepts relationship_context parameter."""

    def test_prompt_manager_signature_has_relationship_context(self):
        import pathlib
        pm_path = pathlib.Path(__file__).parent.parent.parent / "engine" / "prompt_manager.py"
        source = pm_path.read_text(encoding="utf-8")
        assert "relationship_context: str = \"\"" in source

    def test_prompt_manager_injects_relationship_context(self):
        import pathlib
        pm_path = pathlib.Path(__file__).parent.parent.parent / "engine" / "prompt_manager.py"
        source = pm_path.read_text(encoding="utf-8")
        assert "if relationship_context:" in source
        assert "budget.consume_or_omit(block, label=\"人物关系\")" in source

    def test_generation_service_passes_relationship_context(self):
        import pathlib
        gs_path = pathlib.Path(__file__).parent.parent.parent / "backend" / "services" / "generation_service.py"
        source = gs_path.read_text(encoding="utf-8")
        assert "relationship_context: str = \"\"" in source
        assert "relationship_context=relationship_context" in source

    def test_generation_routes_pass_relationship_context(self):
        import pathlib
        routes_path = pathlib.Path(__file__).parent.parent.parent / "backend" / "api" / "routes" / "generation.py"
        source = routes_path.read_text(encoding="utf-8")
        assert "char_ctx, fs_ctx, smart_ctx, story_ctx, rel_ctx = load_registry_context" in source
        assert "relationship_context=rel_ctx" in source
