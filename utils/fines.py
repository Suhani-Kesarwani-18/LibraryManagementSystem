"""Pure functions for overdue days and fines (no database access, easy to test).

Documented rule
---------------
overdue_days = max(0, return_date - due_date)        (in calendar days)
fine         = min(overdue_days x FINE_PER_DAY, FINE_MAX)   if fines are enabled
fine         = 0                                      otherwise
A book returned on the due date is NOT overdue.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from config import settings


def calculate_overdue_days(due_date: date, returned_on: date) -> int:
    """Number of whole days after the due date (never negative)."""
    return max(0, (returned_on - due_date).days)


def calculate_fine(
    overdue_days: int,
    rate_per_day: Decimal | float | None = None,
    max_fine: Decimal | float | None = None,
    enabled: bool | None = None,
) -> Decimal:
    """Fine for a number of overdue days, using configurable rules."""
    raw_rate = settings.FINE_PER_DAY if rate_per_day is None else rate_per_day
    raw_cap = settings.FINE_MAX if max_fine is None else max_fine
    is_on = settings.FINE_ENABLED if enabled is None else enabled
    if not is_on or overdue_days <= 0:
        return Decimal("0.00")
    rate = Decimal(str(raw_rate))
    cap = Decimal(str(raw_cap)) if raw_cap is not None else None
    fine = Decimal(overdue_days) * rate
    if cap is not None:
        fine = min(fine, cap)
    return fine.quantize(Decimal("0.01"))
