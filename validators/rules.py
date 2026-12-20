"""Single-field validation rules (the building blocks of centralized validation).

Each function either returns a cleaned/standardized value or raises FieldError with a
message telling the user how to fix the problem.
"""
from __future__ import annotations

import re
from datetime import date

from config import settings
from utils.text import collapse_whitespace
from validators.errors import FieldError

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
_PHONE_JUNK = re.compile(r"[\s\-().]")
_MEMBER_CODE_RE = re.compile(r"^MEM-\d{5}$")


def required_text(value: str | None, label: str, max_len: int = 200, min_len: int = 1) -> str:
    text = collapse_whitespace(value)
    if not text:
        raise FieldError(f"{label} is required and cannot be blank or only spaces.")
    if len(text) < min_len:
        raise FieldError(f"{label} must have at least {min_len} characters.")
    if len(text) > max_len:
        raise FieldError(f"{label} must not exceed {max_len} characters (currently {len(text)}).")
    return text


def optional_text(value: str | None, label: str, max_len: int = 200) -> str | None:
    text = collapse_whitespace(value)
    if not text:
        return None
    if len(text) > max_len:
        raise FieldError(f"{label} must not exceed {max_len} characters (currently {len(text)}).")
    return text


def must_contain_letter_or_digit(text: str, label: str) -> str:
    if not any(ch.isalnum() for ch in text):
        raise FieldError(f"{label} must contain at least one letter or digit.")
    return text


def person_name(value: str | None, label: str = "Name") -> str:
    """Letters, spaces and . ' - only; 2 to 100 characters."""
    text = required_text(value, label, max_len=100, min_len=2)
    if not text[0].isalpha():
        raise FieldError(f"{label} must start with a letter.")
    for ch in text:
        if not (ch.isalpha() or ch in " .'-"):
            raise FieldError(f"{label} may contain only letters, spaces and . ' - (found '{ch}').")
    return text


def email_address(value: str | None, label: str = "Email") -> str:
    text = collapse_whitespace(value).lower()
    if not text:
        raise FieldError(f"{label} is required. Example: name@example.com")
    if len(text) > 254 or ".." in text or not _EMAIL_RE.match(text):
        raise FieldError(f"{label} '{text}' is not valid. Use the format name@example.com")
    return text


def phone_number(value: str | None, label: str = "Phone") -> str:
    """Accepts 10-digit Indian mobile numbers (optional +91 / 91 / 0 prefix).

    The standardized value stored in the database is exactly 10 digits, so the same
    phone typed as '+91 98765-43210' or '9876543210' is detected as one number.
    """
    raw = _PHONE_JUNK.sub("", value or "")
    if not raw:
        raise FieldError(f"{label} is required. Example: 9876543210")
    if raw.startswith("+"):
        raw = raw[1:]
    if not raw.isdigit():
        raise FieldError(f"{label} may contain only digits (spaces, hyphens and a leading + are allowed).")
    if len(raw) == 12 and raw.startswith("91"):
        raw = raw[2:]
    elif len(raw) == 11 and raw.startswith("0"):
        raw = raw[1:]
    if len(raw) != 10:
        raise FieldError(f"{label} must have exactly 10 digits (you entered {len(raw)}).")
    if raw[0] not in "6789":
        raise FieldError(f"{label} must start with 6, 7, 8 or 9 (Indian mobile number).")
    return raw


def member_code(value: str | None, label: str = "Member ID") -> str:
    text = collapse_whitespace(value).upper()
    if not text:
        raise FieldError(f"{label} is required. Format: MEM-00001")
    if not _MEMBER_CODE_RE.match(text):
        raise FieldError(f"{label} must look like MEM-00001 (MEM- followed by 5 digits).")
    return text


def choice(value: str | None, allowed: list[str], label: str) -> str:
    text = collapse_whitespace(value)
    if not text:
        raise FieldError(f"Please select a {label} from the list.")
    for item in allowed:
        if item.casefold() == text.casefold():
            return item
    raise FieldError(f"'{text}' is not a valid {label}. Choose one of: {', '.join(allowed)}.")


def publication_year(value: object, today: date | None = None) -> int | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        year = int(str(value).strip())
    except ValueError:
        raise FieldError("Publication year must be a whole number such as 2019.") from None
    current = (today or date.today()).year
    if not settings.MIN_PUBLICATION_YEAR <= year <= current:
        raise FieldError(f"Publication year must be between {settings.MIN_PUBLICATION_YEAR} and {current}.")
    return year


def copy_count(value: object, minimum: int = 1, maximum: int | None = None) -> int:
    maximum = settings.MAX_COPIES_PER_ADD if maximum is None else maximum
    if isinstance(value, bool):
        raise FieldError("Number of copies must be a whole number.")
    try:
        number = int(str(value).strip())
    except (ValueError, TypeError):
        raise FieldError("Number of copies must be a whole number such as 3.") from None
    if isinstance(value, float) and value != number:
        raise FieldError("Number of copies must be a whole number.")
    if number < minimum or number > maximum:
        raise FieldError(f"Number of copies must be between {minimum} and {maximum}.")
    return number
