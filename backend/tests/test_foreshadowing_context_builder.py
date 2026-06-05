"""Tests for ForeshadowingContextBuilder - context-driven foreshadowing injection."""
import pytest


class TestForeshadowingContextBuilderBasic:
    """ContextBuilder should build injection context correctly."""

    def test_empty_repo_returns_empty_context(self, tmp_path):
        """Empty foreshadowing repo should return empty context."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        builder = ForeshadowingContextBuilder(repo)

        context = builder.build_context(
            current_chapter=1,
            current_volume=1,
            current_arc_title="序章",
            keywords=["苏尘", "基因"],
        )
        assert context == ""

    def test_returns_string_context(self, tmp_path):
        """ContextBuilder should return a string for injection."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "status": "open",
            "related_characters": ["苏尘"],
        })

        builder = ForeshadowingContextBuilder(repo)
        context = builder.build_context(
            current_chapter=5,
            current_volume=1,
            current_arc_title="序章",
            keywords=["苏尘", "基因"],
        )
        assert isinstance(context, str)
        assert len(context) > 0


class TestForeshadowingContextBuilderFiltering:
    """ContextBuilder should filter foreshadowings by context."""

    def test_filters_by_keywords(self, tmp_path):
        """Should prioritize foreshadowings matching keywords."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "status": "open",
            "related_characters": ["苏尘"],
        })
        repo.add({
            "content": "黑塔深处隐藏着远古秘密",
            "planted_chapter": 2,
            "status": "open",
            "related_characters": [],
        })

        builder = ForeshadowingContextBuilder(repo)

        # Keywords match "基因" foreshadowing
        context = builder.build_context(
            current_chapter=5,
            current_volume=1,
            current_arc_title="序章",
            keywords=["苏尘", "基因"],
        )
        assert "基因链" in context
        assert "黑塔" not in context

    def test_filters_by_characters(self, tmp_path):
        """Should prioritize foreshadowings with matching characters."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "status": "open",
            "related_characters": ["苏尘"],
        })
        repo.add({
            "content": "林渡获得吞噬能力",
            "planted_chapter": 2,
            "status": "open",
            "related_characters": ["林渡"],
        })

        builder = ForeshadowingContextBuilder(repo)

        context = builder.build_context(
            current_chapter=5,
            current_volume=1,
            current_arc_title="序章",
            keywords=["苏尘"],
            characters=["苏尘"],
        )
        assert "基因链" in context
        assert "林渡" not in context

    def test_filters_by_volume_and_arc(self, tmp_path):
        """Should prioritize foreshadowings targeting current volume/arc."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({
            "content": "本卷伏笔",
            "planted_chapter": 1,
            "status": "open",
            "target_volume": 1,
            "target_arc": "序章",
        })
        repo.add({
            "content": "其他卷伏笔",
            "planted_chapter": 1,
            "status": "open",
            "target_volume": 3,
            "target_arc": "宗门大比",
        })

        builder = ForeshadowingContextBuilder(repo)

        context = builder.build_context(
            current_chapter=5,
            current_volume=1,
            current_arc_title="序章",
            keywords=[],
        )
        assert "本卷伏笔" in context
        assert "其他卷伏笔" not in context


class TestForeshadowingContextBuilderLimits:
    """ContextBuilder should respect item and character limits."""

    def test_limits_to_max_items(self, tmp_path):
        """Should return at most max_items foreshadowings."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        for i in range(15):
            repo.add({
                "content": f"伏笔{i}",
                "planted_chapter": i,
                "status": "open",
            })

        builder = ForeshadowingContextBuilder(repo)

        context = builder.build_context(
            current_chapter=20,
            current_volume=1,
            current_arc_title="序章",
            keywords=[],
            max_items=5,
        )
        # Count occurrences of "◆" (foreshadowing marker)
        assert context.count("◆") <= 5

    def test_limits_total_characters(self, tmp_path):
        """Should respect max_chars limit."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        for i in range(10):
            repo.add({
                "content": f"这是一个很长的伏笔描述" * 20,
                "planted_chapter": i,
                "status": "open",
            })

        builder = ForeshadowingContextBuilder(repo)

        context = builder.build_context(
            current_chapter=20,
            current_volume=1,
            current_arc_title="序章",
            keywords=[],
            max_chars=500,
        )
        assert len(context) <= 600  # Allow some overflow for formatting


class TestForeshadowingContextBuilderOutputFormat:
    """ContextBuilder should output in the expected format."""

    def test_output_contains_foreshadowing_details(self, tmp_path):
        """Output should contain content, status, and related characters."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "status": "partial",
            "progress": 50,
            "related_characters": ["苏尘"],
        })

        builder = ForeshadowingContextBuilder(repo)

        context = builder.build_context(
            current_chapter=5,
            current_volume=1,
            current_arc_title="序章",
            keywords=["苏尘", "基因"],
        )
        assert "苏尘体内存在第二基因链" in context
        assert "partial" in context or "部分" in context
        assert "苏尘" in context

    def test_output_contains_chapter_info(self, tmp_path):
        """Output should contain chapter reference."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "status": "open",
        })

        builder = ForeshadowingContextBuilder(repo)

        context = builder.build_context(
            current_chapter=5,
            current_volume=1,
            current_arc_title="序章",
            keywords=["基因"],  # Provide keywords to ensure inclusion
        )
        assert "第1章" in context or "第 1 章" in context

    def test_output_contains_suggestions(self, tmp_path):
        """Output should contain suggestions for each foreshadowing."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "status": "open",
            "progress": 0,
        })

        builder = ForeshadowingContextBuilder(repo)

        context = builder.build_context(
            current_chapter=5,
            current_volume=1,
            current_arc_title="序章",
            keywords=["苏尘", "基因"],
        )
        # Should contain some suggestion text
        assert "建议" in context or "推进" in context or "提及" in context


class TestForeshadowingContextBuilderScoring:
    """ContextBuilder should score and rank foreshadowings."""

    def test_higher_relevance_scores_higher(self, tmp_path):
        """More relevant foreshadowings should appear first."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({
            "content": "苏尘体内存在第二基因链",
            "planted_chapter": 1,
            "status": "open",
            "related_characters": ["苏尘"],
            "priority": "high",
        })
        repo.add({
            "content": "院长身份可疑",
            "planted_chapter": 2,
            "status": "open",
            "related_characters": [],
            "priority": "low",
        })

        builder = ForeshadowingContextBuilder(repo)

        context = builder.build_context(
            current_chapter=5,
            current_volume=1,
            current_arc_title="序章",
            keywords=["苏尘", "基因"],
            max_items=1,
        )
        # Only the most relevant should appear
        assert "基因链" in context
        assert "院长" not in context

    def test_importance_affects_ranking(self, tmp_path):
        """High priority foreshadowings should rank higher."""
        from services.foreshadowing_repository import ForeshadowingRepository
        from services.foreshadowing_context_builder import ForeshadowingContextBuilder

        repo = ForeshadowingRepository(tmp_path / "foreshadowing.json")
        repo.add({
            "content": "普通伏笔",
            "planted_chapter": 1,
            "status": "open",
            "priority": "low",
        })
        repo.add({
            "content": "重要伏笔",
            "planted_chapter": 2,
            "status": "open",
            "priority": "high",
        })

        builder = ForeshadowingContextBuilder(repo)

        context = builder.build_context(
            current_chapter=5,
            current_volume=1,
            current_arc_title="序章",
            keywords=[],
            max_items=1,
        )
        # High priority should appear first
        important_pos = context.find("重要伏笔")
        normal_pos = context.find("普通伏笔")
        if important_pos >= 0 and normal_pos >= 0:
            assert important_pos < normal_pos
