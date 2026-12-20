"""Validation of dates used by issue and return operations."""
from __future__ import annotations

from datetime import date

from validators.errors import FieldError, ValidationError


def validate_issue_dates(issue_date: date | None, due_date: date | None, today: date | None = None) -> None:
    """Issue date may not be in the future; due date may not be before the issue date."""
    today = today or date.today()
    errors: dict[str, str] = {}
    if issue_date is None:
        errors["issue_date"] = "Issue date is required."
    elif issue_date > today:
        errors["issue_date"] = "Issue date cannot be in the future."
    if due_date is None:
        errors["due_date"] = "Due date is required."
    elif issue_date is not None and due_date < issue_date:
        errors["due_date"] = "Due date cannot be earlier than the issue date."
    if errors:
        raise ValidationError(errors)


def validate_return_date(issue_date: date, return_date: date | None, today: date | None = None) -> None:
    """Return date may not be before the issue date or in the future."""
    today = today or date.today()
    if return_date is None:
        raise ValidationError({"return_date": "Return date is required."})
    if return_date < issue_date:
        raise ValidationError({"return_date": "Return date cannot be earlier than the issue date."})
    if return_date > today:
        raise ValidationError({"return_date": "Return date cannot be in the future."})
