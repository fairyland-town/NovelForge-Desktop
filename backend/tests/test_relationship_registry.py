"""Tests for RelationshipRegistry - independent relationship graph system."""

import pytest
from unittest.mock import patch

from state.state_manager import StateManager


@pytest.fixture
def registry(tmp_path):
    """Create a RelationshipRegistry via StateManager."""
    with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
        sm = StateManager("test_ws", "test_novel")
        yield sm.get_relationship_registry()


class TestCreateRelation:
    """RelationshipRegistry should create relations."""

    def test_create_relation(self, registry):
        r = registry.create_relation("苏尘", "林雪儿", "love", 90, chapter_number=10)
        assert r["source"] == "苏尘"
        assert r["target"] == "林雪儿"
        assert r["type"] == "love"
        assert r["value"] == 90
        assert r["chapter_number"] == 10

    def test_create_duplicate_updates(self, registry):
        """Creating the same relation again should update, not duplicate."""
        registry.create_relation("Alice", "Bob", "love", 90, 10)
        r = registry.create_relation("Alice", "Bob", "love", 80, 20)
        assert r["value"] == 80
        assert r["chapter_number"] == 20
        # Debug: check internal state
        all_rels = registry._load()["relations"]
        assert len(all_rels) == 1, f"Expected 1 relation in storage, got {len(all_rels)}: {all_rels}"
        found = registry.get_relations_for("Alice")
        assert len(found) == 1, f"Expected 1 match for Alice, got {len(found)}. All rels: {all_rels}"


class TestUpdateRelation:
    """RelationshipRegistry should update relations."""

    def test_update_existing(self, registry):
        registry.create_relation("苏尘", "林雪儿", "love", 90, 10)
        r = registry.update_relation("苏尘", "林雪儿", "love", 80, 20)
        assert r is not None
        assert r["value"] == 80
        assert r["chapter_number"] == 20

    def test_update_nonexistent(self, registry):
        r = registry.update_relation("A", "B", "friend", 50)
        assert r is None


class TestDeleteRelation:
    """RelationshipRegistry should delete relations."""

    def test_delete_existing(self, registry):
        registry.create_relation("苏尘", "林雪儿", "love", 90, 10)
        result = registry.delete_relation("苏尘", "林雪儿", "love")
        assert result is True
        assert len(registry.get_relations_for("苏尘")) == 0

    def test_delete_nonexistent(self, registry):
        result = registry.delete_relation("A", "B", "friend")
        assert result is False


class TestGetRelation:
    """RelationshipRegistry should query single relations."""

    def test_get_existing(self, registry):
        registry.create_relation("苏尘", "林雪儿", "love", 90, 10)
        r = registry.get_relation("苏尘", "林雪儿", "love")
        assert r is not None
        assert r["value"] == 90

    def test_get_nonexistent(self, registry):
        r = registry.get_relation("A", "B", "friend")
        assert r is None


class TestGetRelationsFor:
    """RelationshipRegistry should query all relations for a character."""

    def test_as_source(self, registry):
        registry.create_relation("苏尘", "林雪儿", "love", 90, 10)
        registry.create_relation("苏尘", "李长青", "master", 70, 10)
        relations = registry.get_relations_for("苏尘")
        assert len(relations) == 2

    def test_as_target(self, registry):
        registry.create_relation("林雪儿", "苏尘", "love", 90, 10)
        relations = registry.get_relations_for("苏尘")
        assert len(relations) == 1

    def test_mixed_source_target(self, registry):
        registry.create_relation("苏尘", "林雪儿", "love", 90, 10)
        registry.create_relation("李长青", "苏尘", "master", 70, 10)
        relations = registry.get_relations_for("苏尘")
        assert len(relations) == 2

    def test_no_relations(self, registry):
        relations = registry.get_relations_for("unknown")
        assert len(relations) == 0


class TestGetRelationsByType:
    """RelationshipRegistry should query by relation type."""

    def test_filter_by_type(self, registry):
        registry.create_relation("苏尘", "林雪儿", "love", 90, 10)
        registry.create_relation("苏尘", "李长青", "master", 70, 10)
        registry.create_relation("林雪儿", "苏尘", "love", 85, 10)
        love_relations = registry.get_relations_by_type("love")
        assert len(love_relations) == 2
        master_relations = registry.get_relations_by_type("master")
        assert len(master_relations) == 1

    def test_empty_type(self, registry):
        relations = registry.get_relations_by_type("enemy")
        assert len(relations) == 0


class TestPersistence:
    """Relations should persist across instances."""

    def test_data_persists(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            sm = StateManager("ws", "novel")
            reg = sm.get_relationship_registry()
            reg.create_relation("A", "B", "friend", 50, 10)
            # New instance
            sm2 = StateManager("ws", "novel")
            reg2 = sm2.get_relationship_registry()
            assert len(reg2.get_relations_for("A")) == 1


class TestChapterNumberTracking:
    """All records should include chapter_number (ADR-014)."""

    def test_relation_has_chapter_number(self, registry):
        r = registry.create_relation("A", "B", "friend", 50, chapter_number=42)
        assert r["chapter_number"] == 42
