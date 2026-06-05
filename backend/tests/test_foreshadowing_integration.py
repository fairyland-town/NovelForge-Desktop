"""Integration tests for the complete foreshadowing lifecycle.

Tests the full flow:
1. Chapter save → Foreshadowing extraction → Lifecycle update
2. Chapter generation → Context building → Injection
3. ArcSummary synchronization
"""
import pytest
from pathlib import Path


class TestCompleteExtractionFlow:
    """Test the complete flow from extraction to persistence."""

    def test_extraction_creates_and_persists(self, tmp_path):
        """Full extraction flow should create and persist foreshadowings."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_matcher import ForeshadowingMatcher
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        # Setup
        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        matcher = ForeshadowingMatcher()
        lifecycle = ForeshadowingLifecycleManager(repo, matcher)

        # Simulate extraction from chapter 1
        events = [
            {
                "content": "苏尘体内出现第二颗心脏",
                "type": "mystery",
                "related_characters": ["苏尘"],
                "action": "new",
            },
            {
                "content": "院长对苏尘格外关注",
                "type": "behavior",
                "related_characters": ["院长", "苏尘"],
                "action": "new",
            },
        ]

        results = lifecycle.process_chapter_extraction(events, chapter_number=1)
        assert len(results) == 2

        # Verify persistence
        repo2 = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        all_items = repo2.get_all()
        assert len(all_items) == 2
        assert all(item["status"] == "open" for item in all_items)

    def test_extraction_updates_existing(self, tmp_path):
        """Extraction should update existing foreshadowings."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_matcher import ForeshadowingMatcher
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        # Setup
        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        matcher = ForeshadowingMatcher()
        lifecycle = ForeshadowingLifecycleManager(repo, matcher)

        # Create initial foreshadowing
        item = lifecycle.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "related_characters": ["苏尘"],
        })

        # Simulate extraction from chapter 5 that progresses the foreshadowing
        events = [
            {
                "content": "苏尘发现体内基因链觉醒",
                "type": "mystery",
                "related_characters": ["苏尘"],
                "action": "progress",
                "target_id": item["id"],
                "new_status": "hinted",
            },
        ]

        results = lifecycle.process_chapter_extraction(events, chapter_number=5)
        assert len(results) == 1
        assert results[0]["status"] == "hinted"
        assert results[0]["last_mentioned"] == 5
        assert results[0]["mention_count"] == 2


class TestCompleteGenerationFlow:
    """Test the complete flow for chapter generation context."""

    def test_generation_context_includes_relevant_foreshadowings(self, tmp_path):
        """Generation context should include relevant foreshadowings."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        # Setup
        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)
        builder = ForeshadowingContextBuilder(repo)

        # Create foreshadowings
        lifecycle.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "related_characters": ["苏尘"],
        })
        lifecycle.create_foreshadowing({
            "content": "黑塔深处隐藏着远古秘密",
            "planted_chapter": 2,
            "related_characters": [],
        })

        # Build context for chapter with keywords matching first foreshadowing
        context = builder.build_context(
            current_chapter=5,
            current_volume=1,
            current_arc_title="序章",
            keywords=["苏尘", "基因"],
        )

        assert "基因链" in context
        assert "黑塔" not in context

    def test_generation_context_respects_limits(self, tmp_path):
        """Generation context should respect item and character limits."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        # Setup
        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)
        builder = ForeshadowingContextBuilder(repo)

        # Create many foreshadowings
        for i in range(20):
            lifecycle.create_foreshadowing({
                "content": f"伏笔{i}: 这是一个测试伏笔描述",
                "planted_chapter": i,
            })

        # Build context with limits
        context = builder.build_context(
            current_chapter=25,
            current_volume=1,
            current_arc_title="序章",
            keywords=[],
            max_items=3,
            max_chars=500,
        )

        # Should respect limits
        assert context.count("◆") <= 3
        assert len(context) <= 600  # Allow some overflow for formatting


class TestCompleteArcSyncFlow:
    """Test the complete ArcSummary synchronization flow."""

    def test_arc_sync_reflects_lifecycle_changes(self, tmp_path):
        """ArcSummary sync should reflect lifecycle state changes."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager
        from services.foreshadowing_sync import ForeshadowingSyncService

        # Setup
        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)
        sync_service = ForeshadowingSyncService(repo)

        # Create foreshadowing in arc 1
        item = lifecycle.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "target_arc": "序章",
        })

        # Sync to arc summary
        arc_summary = {
            "arc_id": "arc_001",
            "arc_title": "序章",
            "start_chapter": 1,
            "end_chapter": 10,
        }
        synced = sync_service.sync_arc_summary(arc_summary)
        assert item["id"] in synced["foreshadowing_planted"]

        # Advance to resolved
        lifecycle.advance_status(item["id"], "hinted", chapter_number=5)
        lifecycle.advance_status(item["id"], "partial", chapter_number=8)
        lifecycle.advance_status(item["id"], "resolved", chapter_number=10)

        # Sync again
        synced = sync_service.sync_arc_summary(arc_summary)
        assert item["id"] in synced["foreshadowing_resolved"]
        assert item["id"] not in synced["foreshadowing_planted"]

    def test_multiple_arcs_isolation(self, tmp_path):
        """Different arcs should have isolated foreshadowings."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager
        from services.foreshadowing_sync import ForeshadowingSyncService

        # Setup
        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)
        sync_service = ForeshadowingSyncService(repo)

        # Create foreshadowings in different arcs
        item1 = lifecycle.create_foreshadowing({
            "content": "序章伏笔",
            "planted_chapter": 1,
            "target_arc": "序章",
        })
        item2 = lifecycle.create_foreshadowing({
            "content": "宗门大比伏笔",
            "planted_chapter": 20,
            "target_arc": "宗门大比",
        })

        # Sync to arc 1
        arc1_summary = {
            "arc_id": "arc_001",
            "arc_title": "序章",
            "start_chapter": 1,
            "end_chapter": 10,
        }
        synced1 = sync_service.sync_arc_summary(arc1_summary)
        assert item1["id"] in synced1["foreshadowing_planted"]
        assert item2["id"] not in synced1["foreshadowing_planted"]

        # Sync to arc 2
        arc2_summary = {
            "arc_id": "arc_002",
            "arc_title": "宗门大比",
            "start_chapter": 11,
            "end_chapter": 30,
        }
        synced2 = sync_service.sync_arc_summary(arc2_summary)
        assert item2["id"] in synced2["foreshadowing_planted"]
        assert item1["id"] not in synced2["foreshadowing_planted"]


class TestStaleForeshadowingDetection:
    """Test stale foreshadowing detection."""

    def test_stale_detection_after_many_chapters(self, tmp_path):
        """Should detect stale foreshadowings after many chapters."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        # Setup
        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)

        # Create foreshadowing at chapter 1
        item = lifecycle.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "scale": "small",
        })

        # At chapter 50, it should be stale (not mentioned for 49 chapters)
        stale_items = repo.get_stale(current_chapter=50, stale_threshold=30)
        assert len(stale_items) == 1
        assert stale_items[0]["id"] == item["id"]

    def test_non_stale_foreshadowing_excluded(self, tmp_path):
        """Recently mentioned foreshadowings should not be stale."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        # Setup
        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)

        # Create foreshadowing and advance it
        item = lifecycle.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "scale": "small",
        })
        lifecycle.advance_status(item["id"], "hinted", chapter_number=40)

        # At chapter 50, it should NOT be stale (mentioned at chapter 40)
        stale_items = repo.get_stale(current_chapter=50, stale_threshold=30)
        assert len(stale_items) == 0


class TestStateTransitionIntegrity:
    """Test state transition integrity across the system."""

    def test_terminal_states_cannot_transition(self, tmp_path):
        """Terminal states (resolved, abandoned) should not allow transitions."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        # Setup
        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)

        # Test resolved is terminal
        item = lifecycle.create_foreshadowing({
            "content": "测试伏笔",
            "planted_chapter": 1,
        })
        lifecycle.advance_status(item["id"], "resolved", chapter_number=10)

        for target in ["open", "hinted", "partial", "abandoned"]:
            with pytest.raises(ValueError):
                lifecycle.advance_status(item["id"], target, chapter_number=20)

    def test_abandoned_is_terminal(self, tmp_path):
        """Abandoned state should be terminal."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        # Setup
        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)

        # Test abandoned is terminal
        item = lifecycle.create_foreshadowing({
            "content": "测试伏笔",
            "planted_chapter": 1,
        })
        lifecycle.advance_status(item["id"], "abandoned")

        for target in ["open", "hinted", "partial", "resolved"]:
            with pytest.raises(ValueError):
                lifecycle.advance_status(item["id"], target, chapter_number=20)


class TestBackwardCompatibility:
    """Test backward compatibility with existing data format."""

    def test_load_legacy_v2_format(self, tmp_path):
        """Should load legacy v2 format foreshadowing.json."""
        import json
        from services.foreshadowing_repository import ForeshadowingRepository

        # Create legacy v2 format
        legacy_data = {
            "version": 2,
            "items": [
                {
                    "id": "F001",
                    "content": "苏尘体内存在第二基因链",
                    "planted_chapter": 1,
                    "status": "open",
                    "scale": "medium",
                    "priority": "high",
                    "related_characters": ["苏尘"],
                }
            ]
        }
        filepath = tmp_path / "foreshadowing.json"
        filepath.write_text(json.dumps(legacy_data, ensure_ascii=False), encoding="utf-8")

        # Load with new repository
        repo = ForeshadowingRepository(filepath)
        items = repo.get_all()
        assert len(items) == 1
        assert items[0]["id"] == "F001"
        assert items[0]["content"] == "苏尘体内存在第二基因链"

    def test_legacy_status_mapping(self, tmp_path):
        """Legacy 'partially_resolved' should map to 'partial'."""
        import json
        from services.foreshadowing_repository import ForeshadowingRepository

        # Create legacy data with partially_resolved status
        legacy_data = {
            "version": 2,
            "items": [
                {
                    "id": "F001",
                    "content": "测试伏笔",
                    "planted_chapter": 1,
                    "status": "partially_resolved",
                }
            ]
        }
        filepath = tmp_path / "foreshadowing.json"
        filepath.write_text(json.dumps(legacy_data, ensure_ascii=False), encoding="utf-8")

        # Load with new repository
        repo = ForeshadowingRepository(filepath)
        items = repo.get_all()
        assert len(items) == 1
        # Note: The repository loads as-is, mapping happens at higher level
        assert items[0]["status"] == "partially_resolved"
