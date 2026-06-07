"""Tests for benchmark_runner - automated quality evaluation tool."""

import pytest
from unittest.mock import patch

from services.benchmark_runner import (
    run_baseline,
    generate_report,
    run_ab_comparison,
)
from services.quality_benchmark import QualityReport


class TestRunBaseline:
    """run_baseline() should evaluate chapters."""

    def test_returns_reports_empty_chapters(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            with patch("services.benchmark_runner._get_chapters", return_value=[]):
                reports = run_baseline("ws", "novel")
                assert reports == []


class TestGenerateReport:
    """generate_report() should produce markdown report."""

    def test_empty_reports(self, tmp_path):
        report = generate_report({}, str(tmp_path / "test.md"))
        assert "Quality Benchmark" in report

    def test_with_reports(self, tmp_path):
        r = QualityReport(chapter_number=1)
        r.dimensions = [
            type("Dim", (), {"name": "人物一致性", "score": 8.0, "details": [], "suggestions": []})(),
            type("Dim", (), {"name": "关系一致性", "score": 7.0, "details": [], "suggestions": []})(),
        ]
        reports = {"ws/novel": [r]}
        report = generate_report(reports, str(tmp_path / "test.md"))
        assert "ws/novel" in report
        assert "8.0" in report


class TestRunABComparison:
    """run_ab_comparison() should check registry data availability."""

    def test_no_data_returns_cannot_compare(self, tmp_path):
        with patch("data.local_json_driver.get_storage_root", return_value=tmp_path):
            result = run_ab_comparison("ws", "novel")
            assert result["can_compare"] is False
            assert "message" in result
