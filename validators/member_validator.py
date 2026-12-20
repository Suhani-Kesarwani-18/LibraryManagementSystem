"""Validation of member data."""
from __future__ import annotations

from dataclasses import dataclass

from config import settings
from validators import rules
from validators.errors import FieldError, ValidationError


@dataclass(frozen=True)
class MemberData:
    """Cleaned, standardized member data that is safe to save."""
    member_code: str
    full_name: str
    email: str
    phone: str
    member_type: str
    status: str = "ACTIVE"


def validate_member_input(
    member_code: str | None,
    full_name: str | None,
    email: str | None,
    phone: str | None,
    member_type: str | None,
    status: str | None = "ACTIVE",
) -> MemberData:
    """Check every member field; raise ValidationError listing ALL problems at once."""
    errors: dict[str, str] = {}
    clean: dict[str, object] = {}

    def run(field: str, func, *args):
        try:
            clean[field] = func(*args)
        except FieldError as exc:
            errors[field] = str(exc)

    run("member_code", rules.member_code, member_code)
    run("full_name", rules.person_name, full_name, "Full name")
    run("email", rules.email_address, email)
    run("phone", rules.phone_number, phone)
    run("member_type", rules.choice, member_type, settings.MEMBER_TYPES, "member type")
    run("status", rules.choice, status, settings.MEMBERSHIP_STATUSES, "membership status")

    if errors:
        raise ValidationError(errors)
    return MemberData(**clean)  # type: ignore[arg-type]
