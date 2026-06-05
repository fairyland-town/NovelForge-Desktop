"""Tests for ForeshadowingValidator - post-generation verification."""
import pytest


class TestForeshadowingValidatorBasic:
    """Validator should verify foreshadowing status after chapter generation."""

    def test_validator_identifies_advanced_foreshadowings(self, tmp_path):
        """Validator should identify foreshadowings that were advanced."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager
        from services.foreshadowing_validator import ForeshadowingValidator

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)
        validator = ForeshadowingValidator(repo)

        # Create foreshadowing
        item = lifecycle.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "related_characters": ["苏尘"],
        })

        # Simulate chapter content that mentions the foreshadowing
        chapter_content = "苏尘感受到体内基因链的异动，第二颗心脏开始跳动。"

        # Verify
        result = validator.verify_chapter(
            chapter_content=chapter_content,
            chapter_number=5,
            related_characters=["苏尘"],
        )

        assert len(result["advanced"]) >= 1
        assert item["id"] in [r["id"] for r in result["advanced"]]

    def test_validator_identifies_resolved_foreshadowings(self, tmp_path):
        """Validator should identify foreshadowings that were resolved."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager
        from services.foreshadowing_validator import ForeshadowingValidator

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)
        validator = ForeshadowingValidator(repo)

        # Create foreshadowing in partial status
        item = lifecycle.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "related_characters": ["苏尘"],
        })
        lifecycle.advance_status(item["id"], "hinted", chapter_number=5)
        lifecycle.advance_status(item["id"], "partial", chapter_number=10)

        # Simulate chapter content that resolves the foreshadowing
        chapter_content = "苏尘终于明白，第二基因链来自远古神族血脉。真相大白。"

        # Verify with resolution flag
        result = validator.verify_chapter(
            chapter_content=chapter_content,
            chapter_number=50,
            related_characters=["苏尘"],
            resolved_foreshadowing_ids=[item["id"]],
        )

        assert len(result["resolved"]) >= 1
        assert item["id"] in [r["id"] for r in result["resolved"]]

    def test_validator_identifies_forgotten_foreshadowings(self, tmp_path):
        """Validator should identify foreshadowings that were forgotten."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager
        from services.foreshadowing_validator import ForeshadowingValidator

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)
        validator = ForeshadowingValidator(repo)

        # Create foreshadowing
        item = lifecycle.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "related_characters": ["苏尘"],
        })

        # Simulate chapter content that does NOT mention the foreshadowing
        chapter_content = "今天天气很好，苏尘去食堂吃饭。"

        # Verify
        result = validator.verify_chapter(
            chapter_content=chapter_content,
            chapter_number=5,
            related_characters=["苏尘"],
        )

        # Should be in "unchanged" or "forgotten"
        all_ids = (
            [r["id"] for r in result["advanced"]] +
            [r["id"] for r in result["resolved"]] +
            [r["id"] for r in result["unchanged"]]
        )
        assert item["id"] in all_ids


class TestForeshadowingValidatorAutoUpdate:
    """Validator should auto-update foreshadowing status."""

    def test_validator_updates_last_mentioned(self, tmp_path):
        """Validator should update last_mentioned for advanced foreshadowings."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager
        from services.foreshadowing_validator import ForeshadowingValidator

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)
        validator = ForeshadowingValidator(repo)

        # Create foreshadowing
        item = lifecycle.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "related_characters": ["苏尘"],
        })

        # Verify chapter that mentions it
        chapter_content = "苏尘感受到体内基因链的异动。"
        validator.verify_chapter(
            chapter_content=chapter_content,
            chapter_number=5,
            related_characters=["苏尘"],
        )

        # Check that last_mentioned was updated
        updated = repo.get_by_id(item["id"])
        assert updated["last_mentioned"] == 5

    def test_validator_increments_mention_count(self, tmp_path):
        """Validator should increment mention_count for advanced foreshadowings."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager
        from services.foreshadowing_validator import ForeshadowingValidator

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)
        validator = ForeshadowingValidator(repo)

        # Create foreshadowing
        item = lifecycle.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "related_characters": ["苏尘"],
        })
        initial_count = item["mention_count"]

        # Verify chapter that mentions it
        chapter_content = "苏尘感受到体内基因链的异动。"
        validator.verify_chapter(
            chapter_content=chapter_content,
            chapter_number=5,
            related_characters=["苏尘"],
        )

        # Check that mention_count was incremented
        updated = repo.get_by_id(item["id"])
        assert updated["mention_count"] == initial_count + 1


class TestForeshadowingValidatorIntegration:
    """Validator should integrate with the complete lifecycle."""

    def test_validator_after_lifecycle_updates(self, tmp_path):
        """Validator should work after lifecycle state changes."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_lifecycle import ForeshadowingLifecycleManager
        from services.foreshadowing_validator import ForeshadowingValidator

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        lifecycle = ForeshadowingLifecycleManager(repo)
        validator = ForeshadowingValidator(repo)

        # Create and advance foreshadowing
        item = lifecycle.create_foreshadowing({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "related_characters": ["苏尘"],
        })
        lifecycle.advance_status(item["id"], "hinted", chapter_number=5)

        # Verify chapter
        chapter_content = "苏尘感受到体内基因链的异动。"
        result = validator.verify_chapter(
            chapter_content=chapter_content,
            chapter_number=10,
            related_characters=["苏尘"],
        )

        # Should be in advanced (since it was mentioned again)
        assert item["id"] in [r["id"] for r in result["advanced"]]

        # Check final state
        updated = repo.get_by_id(item["id"])
        assert updated["last_mentioned"] == 10
        assert updated["mention_count"] == 3  # initial + hinted + verify
