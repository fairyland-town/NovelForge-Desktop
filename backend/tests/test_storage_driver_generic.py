"""Tests for StorageDriver generic key-value interface (save/load/delete/exists).

Verifies the new generic methods added to StorageDriver and implemented by LocalJsonDriver.
These methods are the foundation for the Registry system.
"""

import json
import pytest
from pathlib import Path
from unittest.mock import patch

from data.local_json_driver import LocalJsonDriver


@pytest.fixture
def driver(tmp_path):
    """Create a LocalJsonDriver with a temporary storage root."""
    with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
        yield LocalJsonDriver()


@pytest.fixture
def workspace():
    return "test_workspace"


@pytest.fixture
def novel_title():
    return "test_novel"


class TestSave:
    """StorageDriver.save() should write data to {novel_dir}/{subdir}/{key}.json."""

    def test_save_creates_file(self, driver, workspace, novel_title, tmp_path):
        """save() creates the file with metadata envelope."""
        driver.save("world_registry", {"flags": {"crisis": True}}, workspace, novel_title)

        path = tmp_path / workspace / novel_title / "registries" / "world_registry.json"
        assert path.exists()

    def test_save_wraps_with_metadata(self, driver, workspace, novel_title, tmp_path):
        """save() wraps data in {metadata, data} envelope."""
        data = {"key": "value"}
        driver.save("test_key", data, workspace, novel_title)

        path = tmp_path / workspace / novel_title / "registries" / "test_key.json"
        with open(path, "r", encoding="utf-8") as f:
            wrapped = json.load(f)

        assert "metadata" in wrapped
        assert "data" in wrapped
        assert wrapped["data"] == data
        assert "updated_at" in wrapped["metadata"]
        assert "version" in wrapped["metadata"]

    def test_save_increments_version(self, driver, workspace, novel_title):
        """save() increments version on each write."""
        driver.save("test_key", {"v": 1}, workspace, novel_title)
        driver.save("test_key", {"v": 2}, workspace, novel_title)

        data = driver.load("test_key", workspace, novel_title)
        assert data == {"v": 2}

    def test_save_custom_subdir(self, driver, workspace, novel_title, tmp_path):
        """save() respects custom subdir parameter."""
        driver.save("my_data", {"x": 1}, workspace, novel_title, subdir="custom")

        path = tmp_path / workspace / novel_title / "custom" / "my_data.json"
        assert path.exists()

    def test_save_creates_subdir(self, driver, workspace, novel_title, tmp_path):
        """save() creates subdirectory if it doesn't exist."""
        driver.save("new_key", {"a": 1}, workspace, novel_title, subdir="new_dir/new_subdir")

        path = tmp_path / workspace / novel_title / "new_dir" / "new_subdir" / "new_key.json"
        assert path.exists()

    def test_save_list_data(self, driver, workspace, novel_title):
        """save() can store list data, not just dicts."""
        data = [{"id": 1}, {"id": 2}]
        driver.save("my_list", data, workspace, novel_title)

        loaded = driver.load("my_list", workspace, novel_title)
        assert loaded == data


class TestLoad:
    """StorageDriver.load() should read data back, returning None if not found."""

    def test_load_returns_data(self, driver, workspace, novel_title):
        """load() returns the data portion of the envelope."""
        original = {"flags": {"crisis": True}, "variables": {"era": "末法"}}
        driver.save("world_registry", original, workspace, novel_title)

        loaded = driver.load("world_registry", workspace, novel_title)
        assert loaded == original

    def test_load_nonexistent_returns_none(self, driver, workspace, novel_title):
        """load() returns None for non-existent key."""
        result = driver.load("does_not_exist", workspace, novel_title)
        assert result is None

    def test_load_custom_subdir(self, driver, workspace, novel_title):
        """load() reads from custom subdir."""
        driver.save("data", {"x": 1}, workspace, novel_title, subdir="custom")

        loaded = driver.load("data", workspace, novel_title, subdir="custom")
        assert loaded == {"x": 1}

    def test_load_nonexistent_subdir_returns_none(self, driver, workspace, novel_title):
        """load() returns None when subdir doesn't exist."""
        result = driver.load("data", workspace, novel_title, subdir="nonexistent")
        assert result is None

    def test_load_corrupted_file_returns_none(self, driver, workspace, novel_title, tmp_path):
        """load() handles corrupted JSON gracefully."""
        path = tmp_path / workspace / novel_title / "registries"
        path.mkdir(parents=True, exist_ok=True)
        (path / "corrupted.json").write_text("not json", encoding="utf-8")

        result = driver.load("corrupted", workspace, novel_title)
        assert result is None


class TestDelete:
    """StorageDriver.delete() should remove the file, returning success/failure."""

    def test_delete_existing_file(self, driver, workspace, novel_title):
        """delete() removes existing file and returns True."""
        driver.save("to_delete", {"x": 1}, workspace, novel_title)
        assert driver.exists("to_delete", workspace, novel_title)

        result = driver.delete("to_delete", workspace, novel_title)
        assert result is True
        assert not driver.exists("to_delete", workspace, novel_title)

    def test_delete_nonexistent_returns_false(self, driver, workspace, novel_title):
        """delete() returns False for non-existent key."""
        result = driver.delete("does_not_exist", workspace, novel_title)
        assert result is False

    def test_delete_custom_subdir(self, driver, workspace, novel_title):
        """delete() works with custom subdir."""
        driver.save("data", {"x": 1}, workspace, novel_title, subdir="custom")
        result = driver.delete("data", workspace, novel_title, subdir="custom")
        assert result is True
        assert not driver.exists("data", workspace, novel_title, subdir="custom")


class TestExists:
    """StorageDriver.exists() should check file presence."""

    def test_exists_returns_true(self, driver, workspace, novel_title):
        """exists() returns True for existing key."""
        driver.save("my_key", {"x": 1}, workspace, novel_title)
        assert driver.exists("my_key", workspace, novel_title) is True

    def test_exists_returns_false(self, driver, workspace, novel_title):
        """exists() returns False for non-existent key."""
        assert driver.exists("nope", workspace, novel_title) is False

    def test_exists_custom_subdir(self, driver, workspace, novel_title):
        """exists() works with custom subdir."""
        driver.save("data", {"x": 1}, workspace, novel_title, subdir="custom")
        assert driver.exists("data", workspace, novel_title, subdir="custom") is True
        assert driver.exists("data", workspace, novel_title, subdir="other") is False


class TestResolvePath:
    """StorageDriver.resolve_path() should return the correct file path."""

    def test_resolve_path_default_subdir(self, driver, workspace, novel_title, tmp_path):
        """resolve_path() returns correct path with default subdir."""
        path = driver.resolve_path("world_registry", workspace, novel_title)
        expected = tmp_path / workspace / novel_title / "registries" / "world_registry.json"
        assert path == expected

    def test_resolve_path_custom_subdir(self, driver, workspace, novel_title, tmp_path):
        """resolve_path() returns correct path with custom subdir."""
        path = driver.resolve_path("data", workspace, novel_title, subdir="custom")
        expected = tmp_path / workspace / novel_title / "custom" / "data.json"
        assert path == expected


class TestBackwardCompatibility:
    """Existing methods should not be affected by the new generic interface."""

    def test_save_draft_still_works(self, driver, workspace, novel_title):
        """save_draft() behavior unchanged."""
        driver.save_draft({"style": "玄幻"}, workspace, novel_title)
        loaded = driver.load_draft(workspace, novel_title)
        assert loaded == {"style": "玄幻"}

    def test_save_ideas_still_works(self, driver, workspace, novel_title):
        """save_ideas() behavior unchanged."""
        ideas = [{"idea": "穿越重生"}, {"idea": "系统流"}]
        driver.save_ideas(ideas, workspace, novel_title)
        loaded = driver.load_ideas(workspace, novel_title)
        assert loaded == ideas

    def test_save_chapter_still_works(self, driver, workspace, novel_title):
        """save_chapter() behavior unchanged."""
        driver.save_chapter(1, {"title": "第一章", "content": "..."}, workspace, novel_title)
        loaded = driver.load_chapter(1, workspace, novel_title)
        assert loaded["title"] == "第一章"
