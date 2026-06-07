"""Tests for story_relevance - Relevance scoring engine."""

import pytest
from services.story_relevance import (
    RelevanceScorer,
    ScoredItem,
    select_relevant_items,
)


class TestRelevanceScorer:
    """RelevanceScorer should score items based on context relevance."""

    def test_empty_context(self):
        scorer = RelevanceScorer()
        conflict = {"description": "some conflict", "chapter_number": 1}
        result = scorer.score_conflict(conflict)
        assert result.score >= 0

    def test_character_match_boosts_score(self):
        scorer = RelevanceScorer(character_names=["Alice", "Bob"])
        c1 = {"description": "Alice fights Bob", "chapter_number": 1}
        c2 = {"description": "Charlie goes home", "chapter_number": 1}
        s1 = scorer.score_conflict(c1)
        s2 = scorer.score_conflict(c2)
        assert s1.score > s2.score

    def test_location_match_boosts_score(self):
        scorer = RelevanceScorer(location_names=["forest", "castle"])
        c1 = {"description": "battle in the forest", "chapter_number": 1}
        c2 = {"description": "battle in the city", "chapter_number": 1}
        s1 = scorer.score_conflict(c1)
        s2 = scorer.score_conflict(c2)
        assert s1.score > s2.score

    def test_recency_boosts_score(self):
        scorer = RelevanceScorer(current_chapter=50)
        c1 = {"description": "old conflict", "chapter_number": 10}
        c2 = {"description": "new conflict", "chapter_number": 48}
        s1 = scorer.score_conflict(c1)
        s2 = scorer.score_conflict(c2)
        assert s2.score > s1.score

    def test_score_range(self):
        scorer = RelevanceScorer(character_names=["Alice"])
        conflict = {"description": "Alice fights", "chapter_number": 1}
        result = scorer.score_conflict(conflict)
        assert 0 <= result.score <= 1


class TestScoreAndSort:
    """score_and_sort() should return items sorted by relevance."""

    def test_sorts_by_score(self):
        scorer = RelevanceScorer(character_names=["Alice"])
        items = [
            {"description": "Charlie goes home", "chapter_number": 1},
            {"description": "Alice fights Bob", "chapter_number": 1},
            {"description": "Bob runs away", "chapter_number": 1},
        ]
        scored = scorer.score_and_sort(items, "conflict")
        assert scored[0].item["description"] == "Alice fights Bob"

    def test_returns_all_items(self):
        scorer = RelevanceScorer()
        items = [{"description": f"conflict {i}", "chapter_number": i} for i in range(10)]
        scored = scorer.score_and_sort(items, "conflict")
        assert len(scored) == 10


class TestSelectRelevantItems:
    """select_relevant_items() should return top N items."""

    def test_returns_max_items(self):
        items = [{"description": f"conflict {i}", "chapter_number": i} for i in range(20)]
        result = select_relevant_items(items, "conflict", max_items=5)
        assert len(result) == 5

    def test_returns_all_if_fewer_than_max(self):
        items = [{"description": "c1", "chapter_number": 1}]
        result = select_relevant_items(items, "conflict", max_items=5)
        assert len(result) == 1

    def test_empty_items(self):
        result = select_relevant_items([], "conflict")
        assert result == []

    def test_character_names_boost_relevant(self):
        items = [
            {"description": "Alice fights Bob", "chapter_number": 1},
            {"description": "Charlie goes home", "chapter_number": 1},
            {"description": "Dave sleeps", "chapter_number": 1},
        ]
        result = select_relevant_items(
            items, "conflict", character_names=["Alice"], max_items=1
        )
        assert result[0]["description"] == "Alice fights Bob"
