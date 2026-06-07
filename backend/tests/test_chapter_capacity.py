"""Tests for chapter_capacity - capacity calculation and audit."""

import pytest
from services.chapter_capacity import (
    calculate_capacity_limit,
    calculate_capacity_score,
    count_event_types,
    soft_audit,
    hard_audit,
    EVENT_WEIGHTS,
)


class TestCapacityLimit:
    """calculate_capacity_limit() should compute capacity based on words and tension."""

    def test_3000_chars_tension_3(self):
        assert calculate_capacity_limit(3000, 3) == 5.0

    def test_3000_chars_tension_1(self):
        assert calculate_capacity_limit(3000, 1) == 4.0

    def test_3000_chars_tension_5(self):
        assert calculate_capacity_limit(3000, 5) == 7.0

    def test_2000_chars_tension_3(self):
        assert calculate_capacity_limit(2000, 3) == 3.3

    def test_5000_chars_tension_3(self):
        assert calculate_capacity_limit(5000, 3) == 8.3


class TestCapacityScore:
    """calculate_capacity_score() should sum event weights."""

    def test_single_main(self):
        items = [{"event_type": "MAIN_EVENT"}]
        assert calculate_capacity_score(items) == 3.0

    def test_main_plus_side(self):
        items = [{"event_type": "MAIN_EVENT"}, {"event_type": "SIDE_EVENT"}]
        assert calculate_capacity_score(items) == 4.0

    def test_main_plus_details(self):
        items = [{"event_type": "MAIN_EVENT"}, {"event_type": "DETAIL"}, {"event_type": "DETAIL"}]
        assert calculate_capacity_score(items) == 3.4

    def test_default_side_event(self):
        items = [{"event_type": "SIDE_EVENT"}]
        assert calculate_capacity_score(items) == 1.0

    def test_empty(self):
        assert calculate_capacity_score([]) == 0.0


class TestCountEventTypes:
    """count_event_types() should count by type."""

    def test_mixed(self):
        items = [
            {"event_type": "MAIN_EVENT"},
            {"event_type": "SIDE_EVENT"},
            {"event_type": "SIDE_EVENT"},
            {"event_type": "DETAIL"},
        ]
        counts = count_event_types(items)
        assert counts["MAIN_EVENT"] == 1
        assert counts["SIDE_EVENT"] == 2
        assert counts["DETAIL"] == 1

    def test_empty(self):
        counts = count_event_types([])
        assert counts["MAIN_EVENT"] == 0


class TestSoftAudit:
    """soft_audit() should auto-fix light violations."""

    def test_pass(self):
        items = [
            {"event_type": "MAIN_EVENT", "title": "A"},
            {"event_type": "SIDE_EVENT", "title": "B"},
            {"event_type": "SIDE_EVENT", "title": "C"},
        ]
        result = soft_audit(items, 3000, 3)
        assert result.status == "PASS"

    def test_auto_fix_no_main(self):
        items = [
            {"event_type": "SIDE_EVENT", "title": "A"},
            {"event_type": "SIDE_EVENT", "title": "B"},
        ]
        result = soft_audit(items, 3000, 3)
        assert result.status == "AUTO_FIXED"
        assert result.items[0]["event_type"] == "MAIN_EVENT"

    def test_auto_fix_multiple_main(self):
        items = [
            {"event_type": "MAIN_EVENT", "title": "A", "tension_level": 5},
            {"event_type": "MAIN_EVENT", "title": "B", "tension_level": 3},
        ]
        result = soft_audit(items, 3000, 3)
        assert result.status == "AUTO_FIXED"
        assert result.items[0]["event_type"] == "MAIN_EVENT"
        assert result.items[1]["event_type"] == "SIDE_EVENT"

    def test_auto_fix_too_many_sides(self):
        items = [
            {"event_type": "MAIN_EVENT", "title": "A"},
            {"event_type": "SIDE_EVENT", "title": "B"},
            {"event_type": "SIDE_EVENT", "title": "C"},
            {"event_type": "SIDE_EVENT", "title": "D"},
        ]
        result = soft_audit(items, 3000, 3)
        assert result.status == "AUTO_FIXED"
        assert result.items[3]["event_type"] == "DETAIL"

    def test_auto_fix_too_many_details(self):
        items = [
            {"event_type": "MAIN_EVENT", "title": "A"},
            {"event_type": "DETAIL", "title": "B"},
            {"event_type": "DETAIL", "title": "C"},
            {"event_type": "DETAIL", "title": "D"},
            {"event_type": "DETAIL", "title": "E"},
        ]
        result = soft_audit(items, 3000, 3)
        assert result.status == "AUTO_FIXED"
        assert len(result.items) == 4  # 1 MAIN + 3 DETAIL


class TestHardAudit:
    """hard_audit() should block overloaded outlines."""

    def test_pass(self):
        items = [
            {"event_type": "MAIN_EVENT", "title": "A"},
            {"event_type": "SIDE_EVENT", "title": "B"},
        ]
        result = hard_audit(items, 3000, 3)
        assert result.status == "PASS"

    def test_fail_no_main_no_side(self):
        items = [
            {"event_type": "DETAIL", "title": "A"},
        ]
        result = hard_audit(items, 3000, 3)
        assert result.status == "FAIL"

    def test_fail_too_many_main(self):
        items = [
            {"event_type": "MAIN_EVENT", "title": "A"},
            {"event_type": "MAIN_EVENT", "title": "B"},
        ]
        result = hard_audit(items, 3000, 3)
        assert result.status == "FAIL"

    def test_fail_capacity_exceeded(self):
        # capacity_score = 3*3 + 3*1 = 12, limit = 5, 1.5x = 7.5
        items = [
            {"event_type": "MAIN_EVENT", "title": f"A{i}"} for i in range(3)
        ] + [
            {"event_type": "SIDE_EVENT", "title": f"B{i}"} for i in range(3)
        ]
        result = hard_audit(items, 3000, 3)
        assert result.status == "FAIL"

    def test_pass_within_limit(self):
        items = [
            {"event_type": "MAIN_EVENT", "title": "A"},
            {"event_type": "SIDE_EVENT", "title": "B"},
            {"event_type": "SIDE_EVENT", "title": "C"},
        ]
        result = hard_audit(items, 3000, 3)
        assert result.status == "PASS"
