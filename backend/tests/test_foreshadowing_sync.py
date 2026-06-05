"""Tests for ForeshadowingSyncService - ArcSummary synchronization."""
import pytest


class TestForeshadowingSyncServiceBasic:
    """SyncService should synchronize ArcSummary with ForeshadowingRepository."""

    def test_sync_planted_foreshadowings_to_arc(self, tmp_path):
        """Should sync planted foreshadowings to ArcSummary."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_sync import ForeshadowingSyncService

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        sync_service = ForeshadowingSyncService(repo)

        # Add foreshadowing planted in arc 1
        item = repo.add({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "status": "open",
            "target_arc": "序章",
        })

        # Create arc summary
        arc_summary = {
            "arc_id": "arc_001",
            "arc_title": "序章",
            "start_chapter": 1,
            "end_chapter": 10,
        }

        # Sync
        synced = sync_service.sync_arc_summary(arc_summary)
        assert "foreshadowing_planted" in synced
        assert item["id"] in synced["foreshadowing_planted"]

    def test_sync_resolved_foreshadowings_to_arc(self, tmp_path):
        """Should sync resolved foreshadowings to ArcSummary."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_sync import ForeshadowingSyncService

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        sync_service = ForeshadowingSyncService(repo)

        # Add resolved foreshadowing
        item = repo.add({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "status": "resolved",
            "resolved_chapter": 5,
        })

        # Create arc summary
        arc_summary = {
            "arc_id": "arc_001",
            "arc_title": "序章",
            "start_chapter": 1,
            "end_chapter": 10,
        }

        # Sync
        synced = sync_service.sync_arc_summary(arc_summary)
        assert "foreshadowing_resolved" in synced
        assert item["id"] in synced["foreshadowing_resolved"]

    def test_sync_preserves_existing_arc_data(self, tmp_path):
        """Sync should preserve existing ArcSummary data."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_sync import ForeshadowingSyncService

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        sync_service = ForeshadowingSyncService(repo)

        # Create arc summary with existing data
        arc_summary = {
            "arc_id": "arc_001",
            "arc_title": "序章",
            "start_chapter": 1,
            "end_chapter": 10,
            "summary": "这是一个测试摘要",
            "key_events": ["事件1", "事件2"],
            "character_arcs": ["角色发展1"],
        }

        # Sync
        synced = sync_service.sync_arc_summary(arc_summary)
        assert synced["summary"] == "这是一个测试摘要"
        assert synced["key_events"] == ["事件1", "事件2"]
        assert synced["character_arcs"] == ["角色发展1"]


class TestForeshadowingSyncServiceQuery:
    """SyncService should query foreshadowings by arc."""

    def test_get_foreshadowings_for_arc(self, tmp_path):
        """Should return foreshadowings for a specific arc."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_sync import ForeshadowingSyncService

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        sync_service = ForeshadowingSyncService(repo)

        # Add foreshadowings for different arcs
        item1 = repo.add({
            "content": "序章伏笔",
            "planted_chapter": 1,
            "status": "open",
            "target_arc": "序章",
        })
        repo.add({
            "content": "宗门大比伏笔",
            "planted_chapter": 20,
            "status": "open",
            "target_arc": "宗门大比",
        })

        # Query for specific arc
        arc_items = sync_service.get_foreshadowings_for_arc("序章")
        assert len(arc_items) == 1
        assert arc_items[0]["id"] == item1["id"]

    def test_get_foreshadowings_for_arc_includes_resolved(self, tmp_path):
        """Should include resolved foreshadowings in arc query."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_sync import ForeshadowingSyncService

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        sync_service = ForeshadowingSyncService(repo)

        # Add resolved foreshadowing
        repo.add({
            "id": "F001",
            "content": "已回收伏笔",
            "planted_chapter": 1,
            "status": "resolved",
            "resolved_chapter": 5,
        })

        # Query should include resolved
        arc_items = sync_service.get_foreshadowings_for_arc(None)
        assert len(arc_items) >= 1


class TestForeshadowingSyncServiceVolume:
    """SyncService should handle volume-based queries."""

    def test_get_foreshadowings_for_volume(self, tmp_path):
        """Should return foreshadowings for a specific volume."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_sync import ForeshadowingSyncService

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        sync_service = ForeshadowingSyncService(repo)

        # Add foreshadowings for different volumes
        item1 = repo.add({
            "content": "第一卷伏笔",
            "planted_chapter": 1,
            "status": "open",
            "target_volume": 1,
        })
        repo.add({
            "content": "第三卷伏笔",
            "planted_chapter": 50,
            "status": "open",
            "target_volume": 3,
        })

        # Query for specific volume
        vol_items = sync_service.get_foreshadowings_for_volume(1)
        assert len(vol_items) == 1
        assert vol_items[0]["id"] == item1["id"]


class TestForeshadowingSyncServiceIntegration:
    """SyncService should integrate with the foreshadowing lifecycle."""

    def test_sync_after_lifecycle_update(self, tmp_path):
        """Sync should reflect lifecycle state changes."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager
        from services.foreshadowing_sync import ForeshadowingSyncService

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)
        sync_service = ForeshadowingSyncService(repo)

        # Create foreshadowing
        item = lifecycle.create_foreshadowing({
            "content": "测试伏笔",
            "planted_chapter": 1,
            "target_arc": "序章",
        })

        # Advance to resolved
        lifecycle.advance_status(item["id"], "hinted", chapter_number=5)
        lifecycle.advance_status(item["id"], "partial", chapter_number=10)
        lifecycle.advance_status(item["id"], "resolved", chapter_number=50)

        # Sync to arc
        arc_summary = {
            "arc_id": "arc_001",
            "arc_title": "序章",
            "start_chapter": 1,
            "end_chapter": 60,
        }
        synced = sync_service.sync_arc_summary(arc_summary)

        # Should appear in resolved
        assert item["id"] in synced["foreshadowing_resolved"]
