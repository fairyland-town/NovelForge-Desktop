"""Tests for ForeshadowingRepository - the single source of truth for foreshadowing data."""
import json
import pytest
import tempfile
from pathlib import Path


class TestForeshadowingRepositoryInitialization:
    """Repository should initialize correctly from empty or existing files."""

    def test_initialize_from_empty_file(self, tmp_path):
        """Repository initializes with empty items when file doesn't exist."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        assert repo.get_all() == []

    def test_initialize_from_existing_file(self, tmp_path):
        """Repository loads existing data from file."""
        from services.foreshadowing_repository import ForeshadowingRepository

        # Create a file with one foreshadowing
        data = {
            "version": 3,
            "items": [
                {
                    "id": "F001",
                    "content": "苏尘体内存在第二基因链",
                    "status": "open",
                    "planted_chapter": 1,
                }
            ]
        }
        filepath = tmp_path / "foreshadowing.json"
        filepath.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        repo = ForeshadowingRepository(filepath)
        items = repo.get_all()
        assert len(items) == 1
        assert items[0]["id"] == "F001"

    def test_initialize_from_corrupted_file(self, tmp_path):
        """Repository handles corrupted file gracefully."""
        from services.foreshadowing_repository import ForeshadowingRepository

        filepath = tmp_path / "foreshadowing.json"
        filepath.write_text("not valid json", encoding="utf-8")

        repo = ForeshadowingRepository(filepath)
        assert repo.get_all() == []


class TestForeshadowingRepositoryAdd:
    """Repository should add new foreshadowing items correctly."""

    def test_add_returns_item_with_id(self, tmp_path):
        """Adding a foreshadowing returns item with generated id."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        item = repo.add({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "status": "open",
        })
        assert "id" in item
        assert item["id"].startswith("F")
        assert item["content"] == "苏尘体内存在第二基因链"

    def test_add_persists_to_file(self, tmp_path):
        """Adding a foreshadowing persists to disk."""
        from services.foreshadowing_repository import ForeshadowingRepository

        filepath = tmp_path / "foreshadowing.json"
        repo = ForeshadowingRepository(filepath)
        repo.add({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "status": "open",
        })

        # Reload from disk
        repo2 = ForeshadowingRepository(filepath)
        assert len(repo2.get_all()) == 1

    def test_add_multiple_items(self, tmp_path):
        """Adding multiple foreshadowing items works correctly."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({"content": "伏笔1", "planted_chapter": 1, "status": "open"})
        repo.add({"content": "伏笔2", "planted_chapter": 2, "status": "open"})
        repo.add({"content": "伏笔3", "planted_chapter": 3, "status": "open"})

        assert len(repo.get_all()) == 3


class TestForeshadowingRepositoryGetById:
    """Repository should retrieve items by ID."""

    def test_get_by_id_returns_correct_item(self, tmp_path):
        """get_by_id returns the correct foreshadowing."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        item = repo.add({"content": "伏笔1", "planted_chapter": 1, "status": "open"})

        retrieved = repo.get_by_id(item["id"])
        assert retrieved["content"] == "伏笔1"

    def test_get_by_id_returns_none_for_missing(self, tmp_path):
        """get_by_id returns None for non-existent ID."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        assert repo.get_by_id("nonexistent") is None


class TestForeshadowingRepositoryUpdate:
    """Repository should update foreshadowing items correctly."""

    def test_update_modifies_fields(self, tmp_path):
        """Update modifies specified fields."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        item = repo.add({"content": "伏笔1", "planted_chapter": 1, "status": "open"})

        updated = repo.update(item["id"], {"status": "hinted", "content": "伏笔1更新"})
        assert updated["status"] == "hinted"
        assert updated["content"] == "伏笔1更新"

    def test_update_increments_version(self, tmp_path):
        """Update increments version number."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        item = repo.add({"content": "伏笔1", "planted_chapter": 1, "status": "open"})

        updated = repo.update(item["id"], {"status": "hinted"})
        assert updated["version"] == 2

    def test_update_persists_to_file(self, tmp_path):
        """Update persists changes to disk."""
        from services.foreshadowing_repository import ForeshadowingRepository

        filepath = tmp_path / "foreshadowing.json"
        repo = ForeshadowingRepository(filepath)
        item = repo.add({"content": "伏笔1", "planted_chapter": 1, "status": "open"})

        repo.update(item["id"], {"status": "hinted"})

        # Reload from disk
        repo2 = ForeshadowingRepository(filepath)
        retrieved = repo2.get_by_id(item["id"])
        assert retrieved["status"] == "hinted"

    def test_update_returns_none_for_missing(self, tmp_path):
        """Update returns None for non-existent ID."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        assert repo.update("nonexistent", {"status": "hinted"}) is None


class TestForeshadowingRepositoryDelete:
    """Repository should delete foreshadowing items correctly."""

    def test_delete_removes_item(self, tmp_path):
        """Delete removes the foreshadowing from storage."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        item = repo.add({"content": "伏笔1", "planted_chapter": 1, "status": "open"})

        assert repo.delete(item["id"]) is True
        assert repo.get_by_id(item["id"]) is None
        assert len(repo.get_all()) == 0

    def test_delete_persists_to_file(self, tmp_path):
        """Delete persists removal to disk."""
        from services.foreshadowing_repository import ForeshadowingRepository

        filepath = tmp_path / "foreshadowing.json"
        repo = ForeshadowingRepository(filepath)
        item = repo.add({"content": "伏笔1", "planted_chapter": 1, "status": "open"})

        repo.delete(item["id"])

        # Reload from disk
        repo2 = ForeshadowingRepository(filepath)
        assert len(repo2.get_all()) == 0

    def test_delete_returns_false_for_missing(self, tmp_path):
        """Delete returns False for non-existent ID."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        assert repo.delete("nonexistent") is False


class TestForeshadowingRepositoryQueryMethods:
    """Repository should provide query methods for different statuses."""

    def test_get_open_returns_only_open_and_hinted(self, tmp_path):
        """get_open returns items with status open or hinted."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({"content": "伏笔1", "planted_chapter": 1, "status": "open"})
        repo.add({"content": "伏笔2", "planted_chapter": 2, "status": "hinted"})
        repo.add({"content": "伏笔3", "planted_chapter": 3, "status": "partial"})
        repo.add({"content": "伏笔4", "planted_chapter": 4, "status": "resolved"})
        repo.add({"content": "伏笔5", "planted_chapter": 5, "status": "abandoned"})

        open_items = repo.get_open()
        assert len(open_items) == 3  # open, hinted, partial

    def test_get_resolved_returns_only_resolved(self, tmp_path):
        """get_resolved returns items with status resolved."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({"content": "伏笔1", "planted_chapter": 1, "status": "open"})
        repo.add({"content": "伏笔2", "planted_chapter": 2, "status": "resolved"})
        repo.add({"content": "伏笔3", "planted_chapter": 3, "status": "resolved"})

        resolved_items = repo.get_resolved()
        assert len(resolved_items) == 2

    def test_get_stale_returns_old_unmentioned(self, tmp_path):
        """get_stale returns items not mentioned for specified chapters."""
        from services.foreshadowing_repository import ForeshadowingRepository

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({
            "content": "伏笔1",
            "planted_chapter": 1,
            "status": "open",
            "last_mentioned": 1,
            "scale": "small",
        })
        repo.add({
            "content": "伏笔2",
            "planted_chapter": 1,
            "status": "open",
            "last_mentioned": 55,
            "scale": "small",
        })

        # At chapter 80, stale_threshold=30:
        # Item 1: 80-1=79 >= 30 -> stale
        # Item 2: 80-55=25 < 30 -> not stale
        stale_items = repo.get_stale(current_chapter=80, stale_threshold=30)
        assert len(stale_items) == 1
        assert stale_items[0]["content"] == "伏笔1"
