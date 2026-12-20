"""Exception types shared by validators and services."""
from __future__ import annotations


class ValidationError(Exception):
    """Raised when user input breaks one or more data-quality rules.

    ``errors`` maps a field name to a message that tells the user HOW to fix it.
    """

    def __init__(self, errors: dict[str, str]):
        self.errors = dict(errors)
        super().__init__("; ".join(f"{k}: {v}" for k, v in self.errors.items()))

    def first_message(self) -> str:
        return next(iter(self.errors.values()), "Invalid data.")


class FieldError(ValueError):
    """Raised by single-field rules; collected into a ValidationError."""


class DuplicateError(Exception):
    """Raised when a hard uniqueness rule is broken (e.g. same ISBN twice)."""

    def __init__(self, message: str, field: str = "", matches: list | None = None):
        self.field = field
        self.matches = matches or []
        super().__init__(message)


class BusinessRuleError(Exception):
    """Raised when an operation is not allowed (copy not available, bad return, ...)."""

    def __init__(self, message: str, rule_code: str = "BUSINESS_RULE"):
        self.rule_code = rule_code
        super().__init__(message)


class PermissionDeniedError(BusinessRuleError):
    """Raised when the active stakeholder role lacks permission for an operation."""

    def __init__(self, message: str = "Access denied: insufficient privileges for this operation."):
        super().__init__(message, rule_code="PERMISSION_DENIED")
