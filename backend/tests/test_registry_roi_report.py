"""Tests for registry_roi_report - ROI analysis tool."""

import pytest
from unittest.mock import patch, MagicMock

from tools.registry_roi_report import (
    run_roi_analysis,
    generate_roi_report,
    _calculate_avg_scores,
)
from services.quality_benchmark import QualityReport, DimensionScore


class TestCalculateAvgScores:
    """_calculate_avg_scores() should calculate dimension averages."""

    def test_empty(self):
        assert _calculate_avg_scores([]) == {}

    def test_single_report(self):
        r = QualityReport(chapter_number=1)
        r.dimensions = [
            DimensionScore(name="人物一致性", score=8.0),
            DimensionScore(name="关系一致性", score=7.0),
        ]
        scores = _calculate_avg_scores([r])
        assert scores["人物一致性"] == 8.0
        assert scores["关系一致性"] == 7.0

    def test_multiple_reports(self):
        r1 = QualityReport(chapter_number=1)
        r1.dimensions = [DimensionScore(name="人物一致性", score=8.0)]
        r2 = QualityReport(chapter_number=2)
        r2.dimensions = [DimensionScore(name="人物一致性", score=6.0)]
        scores = _calculate_avg_scores([r1, r2])
        assert scores["人物一致性"] == 7.0


class TestRunRoiAnalysis:
    """run_roi_analysis() should compare Registry ON vs OFF."""

    def test_no_chapters(self, tmp_path):
        with patch("tools.registry_roi_report._get_chapters", return_value=[]):
            result = run_roi_analysis("ws", "novel")
            assert "error" in result

    def test_with_chapters(self, tmp_path):
        with patch("tools.registry_roi_report._get_chapters", return_value=[{"chapter_number": 1}]):
            with patch("tools.registry_roi_report._get_chapter_content", return_value="test content"):
                with patch("tools.registry_roi_report._evaluate_with_registry", return_value=[]):
                    with patch("tools.registry_roi_report._evaluate_without_registry", return_value=[]):
                        with patch("tools.registry_roi_report._get_metrics_summary", return_value={}):
                            result = run_roi_analysis("ws", "novel")
                            assert result["chapters_evaluated"] == 1


class TestGenerateReport:
    """generate_roi_report() should produce markdown report."""

    def test_empty_results(self, tmp_path):
        report = generate_roi_report([], str(tmp_path / "test.md"))
        assert "Registry ROI Report" in report

    def test_with_results(self, tmp_path):
        results = [{
            "workspace": "ws",
            "novel_title": "novel",
            "chapters_evaluated": 10,
            "overall_on": 7.5,
            "overall_off": 5.0,
            "overall_gain": 2.5,
            "overall_pct": 50.0,
            "dimensions": {
                "人物一致性": {"on": 8.0, "off": 6.0, "gain": 2.0, "pct": 33.3},
            },
            "metrics": {"count": 10, "avg_elapsed": 5.0, "avg_prompt_tokens": 4500, "avg_completion_tokens": 3000, "avg_total_tokens": 7500},
        }]
        report = generate_roi_report(results, str(tmp_path / "test.md"))
        assert "ws/novel" in report
        assert "7.5" in report
        assert "50.0%" in report
