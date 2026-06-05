"""Tests for ForeshadowingLifecycleManager - state transitions and event processing."""
import pytest
from pathlib import Path


class TestForeshadowingLifecycleManagerStateTransitions:
    """LifecycleManager should enforce valid state transitions."""

    def test_new_foreshadowing_starts_as_open(self, tmp_path):
        """New foreshadowing should have status 'open' and progress 0."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        manager = ForeshadowingLifecycleManager(repo)

        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
        })
        assert item["status"] == "open"
        assert item["progress"] == 0

    def test_open_to_hinted_transition(self, tmp_path):
        """open -> hinted should succeed with progress 20."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        manager = ForeshadowingLifecycleManager(repo)

        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
        })

        updated = manager.advance_status(item["id"], "hinted", chapter_number=5)
        assert updated["status"] == "hinted"
        assert updated["progress"] == 20
        assert updated["last_mentioned"] == 5
        assert updated["mention_count"] == 2

    def test_hinted_to_partial_transition(self, tmp_path):
        """hinted -> partial should succeed with progress 50."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        manager = ForeshadowingLifecycleManager(repo)

        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
        })

        manager.advance_status(item["id"], "hinted", chapter_number=5)
        updated = manager.advance_status(item["id"], "partial", chapter_number=10)
        assert updated["status"] == "partial"
        assert updated["progress"] == 50
        assert updated["last_mentioned"] == 10
        assert updated["mention_count"] == 3

    def test_partial_to_resolved_transition(self, tmp_path):
        """partial -> resolved should succeed with progress 100."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        manager = ForeshadowingLifecycleManager(repo)

        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
        })

        manager.advance_status(item["id"], "hinted", chapter_number=5)
        manager.advance_status(item["id"], "partial", chapter_number=10)
        updated = manager.advance_status(item["id"], "resolved", chapter_number=50)
        assert updated["status"] == "resolved"
        assert updated["progress"] == 100
        assert updated["resolved_chapter"] == 50

    def test_open_to_abandoned_transition(self, tmp_path):
        """open -> abandoned should succeed."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        manager = ForeshadowingLifecycleManager(repo)

        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
        })

        updated = manager.advance_status(item["id"], "abandoned")
        assert updated["status"] == "abandoned"

    def test_invalid_transition_raises_error(self, tmp_path):
        """Invalid state transitions should raise ValueError."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        manager = ForeshadowingLifecycleManager(repo)

        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
        })

        # resolved -> open is invalid
        manager.advance_status(item["id"], "resolved", chapter_number=50)
        with pytest.raises(ValueError, match="Invalid state transition"):
            manager.advance_status(item["id"], "open", chapter_number=60)

    def test_resolved_to_any_is_invalid(self, tmp_path):
        """resolved cannot transition to any other state."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        manager = ForeshadowingLifecycleManager(repo)

        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
        })

        manager.advance_status(item["id"], "resolved", chapter_number=50)

        for target in ["open", "hinted", "partial", "abandoned"]:
            with pytest.raises(ValueError, match="Invalid state transition"):
                manager.advance_status(item["id"], target, chapter_number=60)


class TestForeshadowingLifecycleManagerProgress:
    """LifecycleManager should calculate progress based on status."""

    def test_progress_auto_calculated_on_status_change(self, tmp_path):
        """Progress should auto-calculate based on status."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        manager = ForeshadowingLifecycleManager(repo)

        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
        })

        # open = 0
        assert item["progress"] == 0

        # hinted = 20
        updated = manager.advance_status(item["id"], "hinted", chapter_number=5)
        assert updated["progress"] == 20

        # partial = 50
        updated = manager.advance_status(item["id"], "partial", chapter_number=10)
        assert updated["progress"] == 50

        # resolved = 100
        updated = manager.advance_status(item["id"], "resolved", chapter_number=50)
        assert updated["progress"] == 100

    def test_ai_can_override_progress(self, tmp_path):
        """AI can set custom progress within valid range."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        manager = ForeshadowingLifecycleManager(repo)

        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
        })

        # Set custom progress for partial status
        updated = manager.advance_status(
            item["id"], "hinted", chapter_number=5, progress_override=30
        )
        assert updated["progress"] == 30

    def test_progress_override_must_be_valid(self, tmp_path):
        """Progress override must be within valid range for the status."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        manager = ForeshadowingLifecycleManager(repo)

        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
        })

        # hinted status range: 10-30
        with pytest.raises(ValueError, match="Progress.*out of range"):
            manager.advance_status(
                item["id"], "hinted", chapter_number=5, progress_override=50
            )


class TestForeshadowingLifecycleManagerMentionTracking:
    """LifecycleManager should track mention count and last mentioned chapter."""

    def test_mention_count_increments(self, tmp_path):
        """Each status change should increment mention_count."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        manager = ForeshadowingLifecycleManager(repo)

        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
        })
        assert item["mention_count"] == 1

        updated = manager.advance_status(item["id"], "hinted", chapter_number=5)
        assert updated["mention_count"] == 2

        updated = manager.advance_status(item["id"], "partial", chapter_number=10)
        assert updated["mention_count"] == 3

    def test_last_mentioned_updates(self, tmp_path):
        """Each status change should update last_mentioned."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        manager = ForeshadowingLifecycleManager(repo)

        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
        })
        assert item["last_mentioned"] == 1

        updated = manager.advance_status(item["id"], "hinted", chapter_number=5)
        assert updated["last_mentioned"] == 5

        updated = manager.advance_status(item["id"], "partial", chapter_number=10)
        assert updated["last_mentioned"] == 10


class TestForeshadowingLifecycleManagerBatchProcessing:
    """LifecycleManager should process batch events correctly."""

    def test_process_chapter_extraction_creates_new(self, tmp_path):
        """Unmatched extractions should create new foreshadowing."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_matcher import ForeshadowingMatcher
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        matcher = ForeshadowingMatcher()
        manager = ForeshadowingLifecycleManager(repo, matcher)

        events = [
            {
                "content": "苏尘体内存在第二基因链",
                "type": "mystery",
                "related_characters": ["苏尘"],
                "action": "new",
            }
        ]

        results = manager.process_chapter_extraction(events, chapter_number=1)
        assert len(results) == 1
        assert results[0]["status"] == "open"
        assert results[0]["content"] == "苏尘体内存在第二基因链"

    def test_process_chapter_extraction_updates_existing(self, tmp_path):
        """Matched extractions should update existing foreshadowing."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_matcher import ForeshadowingMatcher
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        matcher = ForeshadowingMatcher()
        manager = ForeshadowingLifecycleManager(repo, matcher)

        # Create initial foreshadowing
        item = manager.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "related_characters": ["苏尘"],
        })

        # Process extraction that matches
        events = [
            {
                "content": "苏尘发现体内基因链觉醒",
                "type": "mystery",
                "related_characters": ["苏尘"],
                "action": "progress",
                "target_id": item["id"],
                "new_status": "hinted",
            }
        ]

        results = manager.process_chapter_extraction(events, chapter_number=5)
        assert len(results) == 1
        assert results[0]["status"] == "hinted"
        assert results[0]["last_mentioned"] == 5

    def test_process_chapter_extraction_handles_errors(self, tmp_path):
        """Failed extractions should not affect other extractions."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_matcher import ForeshadowingMatcher
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        matcher = ForeshadowingMatcher()
        manager = ForeshadowingLifecycleManager(repo, matcher)

        events = [
            {
                "content": "伏笔1",
                "type": "mystery",
                "related_characters": [],
                "action": "new",
            },
            {
                "content": "伏笔2",
                "type": "mystery",
                "related_characters": [],
                "action": "progress",
                "target_id": "nonexistent",  # This will fail
                "new_status": "hinted",
            },
            {
                "content": "伏笔3",
                "type": "mystery",
                "related_characters": [],
                "action": "new",
            },
        ]

        results = manager.process_chapter_extraction(events, chapter_number=1)
        # Should process the valid ones, skip the invalid
        assert len(results) == 2
