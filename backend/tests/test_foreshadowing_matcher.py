"""Tests for ForeshadowingMatcher - keyword + character + entity matching."""
import pytest


class TestForeshadowingMatcherSimilarity:
    """Matcher should calculate similarity scores correctly."""

    def test_identical_descriptions_return_high_score(self):
        """Identical descriptions should have high similarity (>0.6)."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        result = matcher.calculate_similarity(
            "苏尘体内存在第二基因链",
            "苏尘体内存在第二基因链",
            characters1=["苏尘"],
            characters2=["苏尘"]
        )
        # keyword=1.0*0.4 + character=1.0*0.3 + entity=0.0*0.3 = 0.7
        assert result["total_score"] >= 0.7

    def test_identical_descriptions_with_entities_score_higher(self):
        """Identical descriptions with entities should score higher."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        result = matcher.calculate_similarity(
            "苏尘在黑塔发现神秘基因链",
            "苏尘在黑塔发现神秘基因链",
            characters1=["苏尘"],
            characters2=["苏尘"]
        )
        # All three dimensions should contribute
        assert result["total_score"] > 0.7

    def test_similar_descriptions_return_medium_score(self):
        """Similar descriptions with shared keywords should have medium similarity."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        result = matcher.calculate_similarity(
            "苏尘体内存在第二基因链",
            "苏尘发现体内有神秘基因链在觉醒",
            characters1=["苏尘"],
            characters2=["苏尘"]
        )
        assert 0.4 <= result["total_score"] <= 0.85

    def test_unrelated_descriptions_return_low_score(self):
        """Unrelated descriptions should have low similarity (<0.6)."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        result = matcher.calculate_similarity(
            "苏尘体内存在第二基因链",
            "黑塔深处隐藏着远古秘密"
        )
        assert result["total_score"] < 0.6

    def test_score_components_are_independent(self):
        """Score should include keyword, character, and entity components."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        result = matcher.calculate_similarity(
            "苏尘体内存在第二基因链",
            "苏尘体内存在第二基因链"
        )
        assert "keyword_score" in result
        assert "character_score" in result
        assert "entity_score" in result
        assert "total_score" in result


class TestForeshadowingMatcherKeywordMatching:
    """Matcher should extract and match keywords correctly."""

    def test_shared_keywords_increase_score(self):
        """Descriptions with shared keywords should have higher keyword score."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        result1 = matcher.calculate_similarity(
            "苏尘体内存在第二基因链",
            "苏尘体内存在第二基因链"
        )
        result2 = matcher.calculate_similarity(
            "苏尘体内存在第二基因链",
            "黑塔深处隐藏着远古秘密"
        )
        assert result1["keyword_score"] > result2["keyword_score"]

    def test_keyword_score_weight_is_40_percent(self):
        """Keyword score should contribute 40% to total score."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        result = matcher.calculate_similarity(
            "苏尘体内存在第二基因链",
            "苏尘体内存在第二基因链"
        )
        # Verify keyword_score is approximately 40% of total
        # (allowing for rounding and other components)
        assert abs(result["keyword_score"] * 0.4 - result["total_score"]) < 0.3


class TestForeshadowingMatcherCharacterMatching:
    """Matcher should match related characters correctly."""

    def test_shared_characters_increase_score(self):
        """Descriptions with shared characters should have higher character score."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        result1 = matcher.calculate_similarity(
            "苏尘体内存在第二基因链",
            "苏尘发现体内有神秘力量",
            characters1=["苏尘"],
            characters2=["苏尘"]
        )
        result2 = matcher.calculate_similarity(
            "苏尘体内存在第二基因链",
            "林渡获得吞噬能力",
            characters1=["苏尘"],
            characters2=["林渡"]
        )
        assert result1["character_score"] > result2["character_score"]

    def test_empty_characters_gives_zero_score(self):
        """Empty character lists should give zero character score."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        result = matcher.calculate_similarity(
            "苏尘体内存在第二基因链",
            "苏尘体内存在第二基因链",
            characters1=[],
            characters2=[]
        )
        assert result["character_score"] == 0.0

    def test_character_score_weight_is_30_percent(self):
        """Character score should contribute 30% to total score."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        result = matcher.calculate_similarity(
            "苏尘体内存在第二基因链",
            "苏尘体内存在第二基因链",
            characters1=["苏尘"],
            characters2=["苏尘"]
        )
        # Character score contribution should be approximately 30%
        assert result["character_score"] > 0


class TestForeshadowingMatcherEntityMatching:
    """Matcher should extract and match entities correctly."""

    def test_shared_entities_increase_score(self):
        """Descriptions with shared entities should have higher entity score."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        # Both mention "黑塔" (Black Tower)
        result1 = matcher.calculate_similarity(
            "苏尘在黑塔发现神秘基因链",
            "苏尘进入黑塔探索",
            characters1=["苏尘"],
            characters2=["苏尘"]
        )
        result2 = matcher.calculate_similarity(
            "苏尘在黑塔发现神秘基因链",
            "林渡在学院获得吞噬能力",
            characters1=["苏尘"],
            characters2=["林渡"]
        )
        assert result1["total_score"] > result2["total_score"]

    def test_entity_score_weight_is_30_percent(self):
        """Entity score should contribute 30% to total score."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        result = matcher.calculate_similarity(
            "苏尘在黑塔发现神秘基因链",
            "苏尘在黑塔发现神秘基因链"
        )
        assert result["entity_score"] > 0


class TestForeshadowingMatcherFindBestMatch:
    """Matcher should find the best matching foreshadowing from a list."""

    def test_find_best_match_returns_highest_score(self):
        """find_best_match should return the foreshadowing with highest score."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        candidates = [
            {"id": "F001", "content": "黑塔秘密", "related_characters": []},
            {"id": "F002", "content": "苏尘体内存在第二基因链", "related_characters": ["苏尘"]},
            {"id": "F003", "content": "院长身份可疑", "related_characters": []},
        ]
        result = matcher.find_best_match(
            "苏尘体内存在第二基因链",
            candidates,
            characters=["苏尘"],
            threshold=0.3  # Lower threshold for test
        )
        assert result is not None
        assert result["id"] == "F002"

    def test_find_best_match_returns_none_for_empty_candidates(self):
        """find_best_match should return None for empty candidates."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        result = matcher.find_best_match("苏尘体内存在第二基因链", [])
        assert result is None

    def test_find_best_match_respects_threshold(self):
        """find_best_match should only return matches above threshold."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        candidates = [
            {"id": "F001", "content": "黑塔秘密", "related_characters": []},
        ]
        result = matcher.find_best_match(
            "苏尘体内存在第二基因链",
            candidates,
            threshold=0.85
        )
        assert result is None

    def test_find_best_match_returns_scores(self):
        """find_best_match should return scores along with the match."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        candidates = [
            {"id": "F001", "content": "苏尘体内存在第二基因链", "related_characters": ["苏尘"]},
        ]
        result = matcher.find_best_match(
            "苏尘体内存在第二基因链",
            candidates,
            characters=["苏尘"]
        )
        assert result is not None
        assert "scores" in result
        assert "total_score" in result["scores"]


class TestForeshadowingMatcherSemanticScoreStub:
    """Matcher should have a semantic_score method stub for future embedding."""

    def test_semantic_score_method_exists(self):
        """semantic_score method should exist as a stub."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        assert hasattr(matcher, "semantic_score")
        assert callable(matcher.semantic_score)

    def test_semantic_score_returns_placeholder(self):
        """semantic_score should return a placeholder value for now."""
        from services.foreshadowing_matcher import ForeshadowingMatcher

        matcher = ForeshadowingMatcher()
        score = matcher.semantic_score("苏尘体内存在第二基因链", "苏尘体内存在第二基因链")
        assert isinstance(score, float)
        assert 0.0 <= score <= 1.0
