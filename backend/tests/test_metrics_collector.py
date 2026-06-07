"""Tests for MetricsCollector - generation metrics tracking."""

import pytest
from unittest.mock import patch

from services.metrics_collector import MetricsCollector
from data.local_json_driver import LocalJsonDriver


@pytest.fixture
def collector(tmp_path):
    with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
        storage = LocalJsonDriver()
        yield MetricsCollector(storage, "test_ws", "test_novel")


class TestRecord:
    """MetricsCollector.record() should store metrics."""

    def test_record_basic(self, collector):
        record = collector.record(chapter_number=1, elapsed=5.2)
        assert record["chapter_number"] == 1
        assert record["elapsed"] == 5.2
        assert record["total_tokens"] == 0

    def test_record_with_tokens(self, collector):
        record = collector.record(
            chapter_number=1, elapsed=5.2, prompt_tokens=4500, completion_tokens=3000
        )
        assert record["prompt_tokens"] == 4500
        assert record["completion_tokens"] == 3000
        assert record["total_tokens"] == 7500

    def test_record_with_quality_score(self, collector):
        record = collector.record(chapter_number=1, elapsed=5.2, quality_score=7.5)
        assert record["quality_score"] == 7.5

    def test_record_updates_existing(self, collector):
        collector.record(chapter_number=1, elapsed=5.2)
        record = collector.record(chapter_number=1, elapsed=6.0, quality_score=8.0)
        assert record["elapsed"] == 6.0
        assert record["quality_score"] == 8.0
        assert len(collector.get_all()) == 1


class TestGetAll:
    """MetricsCollector.get_all() should return all records."""

    def test_empty(self, collector):
        assert collector.get_all() == []

    def test_multiple(self, collector):
        collector.record(chapter_number=1, elapsed=5.0)
        collector.record(chapter_number=2, elapsed=6.0)
        assert len(collector.get_all()) == 2


class TestGetForChapter:
    """MetricsCollector.get_for_chapter() should return specific record."""

    def test_existing(self, collector):
        collector.record(chapter_number=1, elapsed=5.0)
        record = collector.get_for_chapter(1)
        assert record is not None
        assert record["elapsed"] == 5.0

    def test_nonexistent(self, collector):
        assert collector.get_for_chapter(999) is None


class TestGetSummary:
    """MetricsCollector.get_summary() should return aggregated metrics."""

    def test_empty(self, collector):
        summary = collector.get_summary()
        assert summary["count"] == 0

    def test_with_data(self, collector):
        collector.record(chapter_number=1, elapsed=5.0, prompt_tokens=4000, completion_tokens=3000)
        collector.record(chapter_number=2, elapsed=7.0, prompt_tokens=5000, completion_tokens=3000)
        summary = collector.get_summary()
        assert summary["count"] == 2
        assert summary["avg_elapsed"] == 6.0
        assert summary["avg_prompt_tokens"] == 4500
        assert summary["avg_total_tokens"] == 7500

    def test_with_quality_scores(self, collector):
        collector.record(chapter_number=1, elapsed=5.0, quality_score=7.0)
        collector.record(chapter_number=2, elapsed=5.0, quality_score=8.0)
        summary = collector.get_summary()
        assert summary["avg_quality_score"] == 7.5


class TestPersistence:
    """Data should persist across instances."""

    def test_persists(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            storage = LocalJsonDriver()
            c1 = MetricsCollector(storage, "ws", "novel")
            c1.record(chapter_number=1, elapsed=5.0)

            c2 = MetricsCollector(storage, "ws", "novel")
            assert len(c2.get_all()) == 1
