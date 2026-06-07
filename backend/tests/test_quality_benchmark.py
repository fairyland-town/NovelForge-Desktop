"""Tests for QualityBenchmark - automated quality evaluation."""

import pytest
from unittest.mock import patch

from services.quality_benchmark import QualityBenchmark, QualityReport, DimensionScore
from state.state_manager import StateManager


@pytest.fixture
def sm(tmp_path):
    with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
        yield StateManager("test_ws", "test_novel")


@pytest.fixture
def benchmark(sm):
    return QualityBenchmark("test_ws", "test_novel")


class TestDimensionScore:
    """DimensionScore should hold score and details."""

    def test_defaults(self):
        dim = DimensionScore(name="test", score=7.0)
        assert dim.name == "test"
        assert dim.score == 7.0
        assert dim.details == []
        assert dim.suggestions == []


class TestQualityReport:
    """QualityReport should calculate overall score."""

    def test_overall_score_average(self):
        report = QualityReport(chapter_number=1)
        report.dimensions = [
            DimensionScore(name="a", score=8.0),
            DimensionScore(name="b", score=6.0),
        ]
        assert report.overall_score == 7.0

    def test_overall_score_empty(self):
        report = QualityReport(chapter_number=1)
        assert report.overall_score == 0.0

    def test_summary_format(self):
        report = QualityReport(chapter_number=1)
        report.dimensions = [
            DimensionScore(name="人物一致性", score=8.0, details=["detail1"]),
        ]
        summary = report.summary()
        assert "第1章质量评分报告" in summary
        assert "人物一致性" in summary
        assert "8.0/10" in summary


class TestQualityBenchmark:
    """QualityBenchmark should evaluate chapters."""

    def test_evaluate_chapter_returns_report(self, benchmark, sm):
        # Set up some test data
        char_reg = sm.get_character_registry()
        char_reg.update_character("苏尘", 1, status="alive", location="黑石城")

        report = benchmark.evaluate_chapter(1, "苏尘在黑石城遇到了林雪儿。")
        assert isinstance(report, QualityReport)
        assert report.chapter_number == 1
        assert len(report.dimensions) == 5

    def test_evaluate_empty_chapter(self, benchmark):
        report = benchmark.evaluate_chapter(1, "")
        assert isinstance(report, QualityReport)
        assert report.overall_score >= 0

    def test_all_dimensions_present(self, benchmark, sm):
        report = benchmark.evaluate_chapter(1, "测试内容")
        dim_names = [d.name for d in report.dimensions]
        assert "人物一致性" in dim_names
        assert "关系一致性" in dim_names
        assert "冲突延续性" in dim_names
        assert "伏笔回收率" in dim_names
        assert "剧情推进率" in dim_names

    def test_scores_in_range(self, benchmark, sm):
        report = benchmark.evaluate_chapter(1, "苏尘在黑石城修炼。")
        for dim in report.dimensions:
            assert 0 <= dim.score <= 10, f"{dim.name} score {dim.score} out of range"

    def test_character_consistency_with_registry(self, benchmark, sm):
        """Character mentioned in content and registry should score higher."""
        char_reg = sm.get_character_registry()
        char_reg.update_character("苏尘", 1, status="alive", location="黑石城")

        report = benchmark.evaluate_chapter(1, "苏尘在黑石城修炼。")
        char_dim = next(d for d in report.dimensions if d.name == "人物一致性")
        assert char_dim.score >= 7.0

    def test_conflict_continuity_with_active_conflicts(self, benchmark, sm):
        """Active conflicts mentioned in content should score higher."""
        story_reg = sm.get_story_registry()
        story_reg.add_conflict("demon invasion", chapter_number=10)

        report = benchmark.evaluate_chapter(42, "The demon invasion army approaches the city.")
        conflict_dim = next(d for d in report.dimensions if d.name == "冲突延续性")
        assert conflict_dim.score >= 7.0
