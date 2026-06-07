"""Tests for Registry preseed endpoint - cold start support."""

import pytest
from unittest.mock import patch

from api.routes.registry import (
    _infer_relationships_from_characters,
    _extract_story_from_plot,
    _infer_type_from_context,
    _default_strength,
)


class TestInferRelationships:
    """_infer_relationships_from_characters() should infer basic relationships."""

    def test_same_faction_creates_ally(self):
        chars = [
            {"name": "Alice", "faction": "青云宗"},
            {"name": "Bob", "faction": "青云宗"},
        ]
        relations = _infer_relationships_from_characters(chars)
        assert len(relations) == 1
        assert relations[0]["type"] == "ally"
        assert relations[0]["source"] == "Alice"
        assert relations[0]["target"] == "Bob"

    def test_different_faction_no_ally(self):
        chars = [
            {"name": "Alice", "faction": "青云宗"},
            {"name": "Bob", "faction": "天剑宗"},
        ]
        relations = _infer_relationships_from_characters(chars)
        # No ally relation since different factions
        ally_rels = [r for r in relations if r["type"] == "ally"]
        assert len(ally_rels) == 0

    def test_background_story_mention_creates_relation(self):
        chars = [
            {"name": "苏尘", "background_story": "苏尘的师父是李长青，传授他剑法"},
            {"name": "李长青", "background_story": "李长青是青云宗长老"},
        ]
        relations = _infer_relationships_from_characters(chars)
        # Should find a relation between 苏尘 and 李长青
        relevant = [r for r in relations if "苏尘" in (r["source"], r["target"]) and "李长青" in (r["source"], r["target"])]
        assert len(relevant) >= 1

    def test_empty_characters_returns_empty(self):
        assert _infer_relationships_from_characters([]) == []

    def test_no_faction_no_background_returns_empty(self):
        chars = [{"name": "Alice"}, {"name": "Bob"}]
        relations = _infer_relationships_from_characters(chars)
        assert len(relations) == 0

    def test_deduplication(self):
        """Same pair should not appear twice."""
        chars = [
            {"name": "Alice", "faction": "A", "background_story": "Alice knows Bob"},
            {"name": "Bob", "faction": "A", "background_story": "Bob knows Alice"},
        ]
        relations = _infer_relationships_from_characters(chars)
        pairs = [(r["source"], r["target"]) for r in relations]
        # Should not have both (Alice, Bob) and (Bob, Alice)
        assert len(pairs) == len(set(tuple(sorted(p)) for p in pairs))


class TestInferTypeFromContext:
    """_infer_type_from_context() should classify relationships."""

    def test_master(self):
        assert _infer_type_from_context("他的师父李长青传授剑法", "李长青") == "master"

    def test_love(self):
        assert _infer_type_from_context("他的恋人林雪儿", "林雪儿") == "love"

    def test_enemy(self):
        assert _infer_type_from_context("他的仇人赵天河", "赵天河") == "enemy"

    def test_family(self):
        assert _infer_type_from_context("他的兄弟张三", "张三") == "family"

    def test_friend_default(self):
        assert _infer_type_from_context("他的伙伴王五", "王五") == "friend"

    def test_name_not_found(self):
        assert _infer_type_from_context("some text", "Unknown") == "friend"


class TestDefaultStrength:
    """_default_strength() should return correct values."""

    def test_love(self):
        assert _default_strength("love") == 90

    def test_enemy(self):
        assert _default_strength("enemy") == 95

    def test_unknown(self):
        assert _default_strength("unknown") == 50


class TestExtractStoryFromPlot:
    """_extract_story_from_plot() should extract conflicts, targets, questions."""

    def test_core_conflict(self):
        plot = {"core_conflict": "魔道入侵"}
        result = _extract_story_from_plot(plot)
        assert len(result["conflicts"]) == 1
        assert result["conflicts"][0]["description"] == "魔道入侵"

    def test_arcs_conflicts(self):
        plot = {
            "core_conflict": "主冲突",
            "arcs": [
                {"core_conflict": "弧线1冲突", "resolution": "弧线1解决"},
                {"core_conflict": "弧线2冲突", "resolution": "弧线2解决"},
            ],
        }
        result = _extract_story_from_plot(plot)
        # 1 main + 2 arc conflicts
        assert len(result["conflicts"]) == 3
        assert len(result["targets"]) == 2

    def test_theme_as_question(self):
        plot = {"theme": "成长与救赎"}
        result = _extract_story_from_plot(plot)
        assert len(result["questions"]) == 1
        assert result["questions"][0]["question"] == "成长与救赎"

    def test_volumes_arcs(self):
        """Arcs nested in volumes should also be extracted."""
        plot = {
            "core_conflict": "主冲突",
            "volumes": [
                {"arcs": [{"core_conflict": "卷1弧线冲突", "resolution": "卷1解决"}]},
            ],
        }
        result = _extract_story_from_plot(plot)
        assert len(result["conflicts"]) == 2
        assert len(result["targets"]) == 1

    def test_empty_plot(self):
        result = _extract_story_from_plot({})
        assert result["conflicts"] == []
        assert result["targets"] == []
        assert result["questions"] == []

    def test_no_duplicate_conflicts(self):
        """Arc conflict same as core conflict should not duplicate."""
        plot = {
            "core_conflict": "魔道入侵",
            "arcs": [{"core_conflict": "魔道入侵", "resolution": "击退魔道"}],
        }
        result = _extract_story_from_plot(plot)
        # Should only have 1 conflict (deduped)
        assert len(result["conflicts"]) == 1
