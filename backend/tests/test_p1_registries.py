"""Tests for P1 registries - WorldRegistry, FactionRegistry, LocationRegistry."""

import pytest
from unittest.mock import patch

from state.state_manager import StateManager


@pytest.fixture
def sm(tmp_path):
    with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
        yield StateManager("test_ws", "test_novel")


# ── WorldRegistry ──────────────────────────────────────

class TestWorldRegistry:
    def test_get_world_state(self, sm):
        reg = sm.get_world_registry()
        state = reg.get_world_state()
        assert "global_flags" in state
        assert "world_variables" in state
        assert "world_events" in state

    def test_set_global_flag(self, sm):
        reg = sm.get_world_registry()
        reg.set_global_flag("crisis", True, chapter_number=10)
        assert reg.get_global_flag("crisis") is True

    def test_update_world_state(self, sm):
        reg = sm.get_world_registry()
        reg.update_world_state({"era": "末法"}, chapter_number=10)
        assert reg.get_world_variable("era") == "末法"

    def test_record_world_event(self, sm):
        reg = sm.get_world_registry()
        event = reg.record_world_event("天降陨石", chapter_number=10)
        assert event["description"] == "天降陨石"
        assert event["chapter_number"] == 10
        assert len(reg.get_world_events()) == 1

    def test_persistence(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            sm1 = StateManager("ws", "novel")
            sm1.get_world_registry().set_global_flag("war", True, 10)
            sm2 = StateManager("ws", "novel")
            assert sm2.get_world_registry().get_global_flag("war") is True


# ── FactionRegistry ──────────────────────────────────────

class TestFactionRegistry:
    def test_create_faction(self, sm):
        reg = sm.get_faction_registry()
        f = reg.create_faction("青云宗", leader="李长青", chapter_number=10)
        assert f["name"] == "青云宗"
        assert f["leader"] == "李长青"
        assert f["status"] == "active"

    def test_get_faction(self, sm):
        reg = sm.get_faction_registry()
        f = reg.create_faction("青云宗")
        found = reg.get_faction(f["id"])
        assert found is not None
        assert found["name"] == "青云宗"

    def test_get_faction_by_name(self, sm):
        reg = sm.get_faction_registry()
        reg.create_faction("青云宗")
        found = reg.get_faction_by_name("青云宗")
        assert found is not None

    def test_list_factions(self, sm):
        reg = sm.get_faction_registry()
        reg.create_faction("青云宗")
        reg.create_faction("天剑宗")
        assert len(reg.list_factions()) == 2

    def test_list_factions_by_status(self, sm):
        reg = sm.get_faction_registry()
        reg.create_faction("青云宗")
        f2 = reg.create_faction("天剑宗")
        reg.update_faction(f2["id"], {"status": "destroyed"})
        assert len(reg.list_factions(status="active")) == 1

    def test_add_member(self, sm):
        reg = sm.get_faction_registry()
        f = reg.create_faction("青云宗")
        reg.add_member(f["id"], "苏尘")
        assert "苏尘" in reg.get_faction(f["id"])["members"]

    def test_remove_member(self, sm):
        reg = sm.get_faction_registry()
        f = reg.create_faction("青云宗")
        reg.add_member(f["id"], "苏尘")
        reg.remove_member(f["id"], "苏尘")
        assert "苏尘" not in reg.get_faction(f["id"])["members"]

    def test_set_alliance(self, sm):
        reg = sm.get_faction_registry()
        f1 = reg.create_faction("青云宗")
        f2 = reg.create_faction("天剑宗")
        reg.set_alliance(f1["id"], f2["id"])
        assert "天剑宗" in reg.get_faction(f1["id"])["allies"]
        assert "青云宗" in reg.get_faction(f2["id"])["allies"]

    def test_set_enemy(self, sm):
        reg = sm.get_faction_registry()
        f1 = reg.create_faction("青云宗")
        f2 = reg.create_faction("魔道联盟")
        reg.set_enemy(f1["id"], f2["id"])
        assert "魔道联盟" in reg.get_faction(f1["id"])["enemies"]
        assert "青云宗" in reg.get_faction(f2["id"])["enemies"]

    def test_persistence(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            sm1 = StateManager("ws", "novel")
            sm1.get_faction_registry().create_faction("青云宗")
            sm2 = StateManager("ws", "novel")
            assert len(sm2.get_faction_registry().list_factions()) == 1


# ── LocationRegistry ──────────────────────────────────────

class TestLocationRegistry:
    def test_create_location(self, sm):
        reg = sm.get_location_registry()
        loc = reg.create_location("黑石城", "city", chapter_number=10)
        assert loc["name"] == "黑石城"
        assert loc["type"] == "city"

    def test_get_location(self, sm):
        reg = sm.get_location_registry()
        loc = reg.create_location("黑石城")
        found = reg.get_location(loc["id"])
        assert found is not None

    def test_get_location_by_name(self, sm):
        reg = sm.get_location_registry()
        reg.create_location("黑石城")
        found = reg.get_location_by_name("黑石城")
        assert found is not None

    def test_list_locations(self, sm):
        reg = sm.get_location_registry()
        reg.create_location("黑石城", "city")
        reg.create_location("青云山", "sect")
        assert len(reg.list_locations()) == 2
        assert len(reg.list_locations(location_type="city")) == 1

    def test_record_location_event(self, sm):
        reg = sm.get_location_registry()
        loc = reg.create_location("黑石城")
        event = reg.record_location_event(loc["id"], "魔道入侵", chapter_number=20)
        assert event is not None
        assert event["description"] == "魔道入侵"

    def test_set_owner(self, sm):
        reg = sm.get_location_registry()
        loc = reg.create_location("黑石城")
        reg.set_owner(loc["id"], "青云宗")
        assert reg.get_location(loc["id"])["owner"] == "青云宗"

    def test_persistence(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            sm1 = StateManager("ws", "novel")
            sm1.get_location_registry().create_location("黑石城")
            sm2 = StateManager("ws", "novel")
            assert len(sm2.get_location_registry().list_locations()) == 1
