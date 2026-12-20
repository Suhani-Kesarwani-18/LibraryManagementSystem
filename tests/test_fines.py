"""Tests for overdue-day and fine calculations."""
from datetime import date
from decimal import Decimal

from utils.fines import calculate_fine, calculate_overdue_days


def test_returned_on_due_date_is_not_overdue():
    assert calculate_overdue_days(date(2026, 10, 10), date(2026, 10, 10)) == 0


def test_returned_early_is_not_overdue():
    assert calculate_overdue_days(date(2026, 10, 10), date(2026, 10, 5)) == 0


def test_overdue_days_counted_after_due_date():
    assert calculate_overdue_days(date(2026, 10, 10), date(2026, 10, 15)) == 5


def test_fine_is_rate_times_days():
    assert calculate_fine(5, Decimal("2.00"), Decimal("500"), True) == Decimal("10.00")


def test_fine_is_capped():
    assert calculate_fine(1000, Decimal("2.00"), Decimal("500"), True) == Decimal("500.00")


def test_zero_when_not_overdue_or_disabled():
    assert calculate_fine(0, Decimal("2"), Decimal("500"), True) == Decimal("0.00")
    assert calculate_fine(10, Decimal("2"), Decimal("500"), False) == Decimal("0.00")
