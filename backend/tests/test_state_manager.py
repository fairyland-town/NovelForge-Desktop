"""Tests for StateManager - unified state management entry point."""

import pytest
from unittest.mock import patch

from state.state_manager import StateManager


@pytest.fixture
def sm(tmp_path):
    """Create a StateManager with mocked storage root."""
    with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
        yield StateManager("test_ws", "test_novel")


class TestInit:
    """StateManager should initialize correctly."""

    def test_workspace_and_novel_title(self, sm):
        assert sm.workspace == "test_ws"
        assert sm.novel_title == "test_novel"

    def test_storage_is_storage_driver(self, sm):
        from data.storage_driver import StorageDriver
        assert isinstance(sm.storage, StorageDriver)


class TestGetCharacterRegistry:
    """StateManager.get_character_registry() should wrap existing CharacterRegistry."""

    def test_returns_character_registry(self, sm):
        from data.character_registry import CharacterRegistry
        registry = sm.get_character_registry()
        assert isinstance(registry, CharacterRegistry)

    def test_lazy_load_returns_same_instance(self, sm):
        """Same instance returned on repeated calls."""
        r1 = sm.get_character_registry()
        r2 = sm.get_character_registry()
        assert r1 is r2

    def test_registry_path_correct(self, sm, tmp_path):
        """Registry file is under the correct workspace/novel directory."""
        registry = sm.get_character_registry()
        expected_dir = tmp_path / "test_ws" / "test_novel"
        assert str(expected_dir) in str(registry._path)


class TestRegistryIsolation:
    """Different StateManager instances should have independent registries."""

    def test_different_sm_different_character_registries(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            sm1 = StateManager("ws1", "novel1")
            sm2 = StateManager("ws2", "novel2")
            r1 = sm1.get_character_registry()
            r2 = sm2.get_character_registry()
            assert r1 is not r2
            assert str(r1._path) != str(r2._path)
