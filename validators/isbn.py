"""ISBN-10 / ISBN-13 validation including check digits.

All valid ISBNs are stored in ONE canonical form (ISBN-13 without hyphens), so the
ISBN-10 '0306406152' and the ISBN-13 '978-0-306-40615-7' are recognised as the same
book. This is how the database prevents hidden duplicates.
"""
from __future__ import annotations

import re

from validators.errors import FieldError

_STRIP = re.compile(r"[\s\-]")


def normalize_isbn(raw: str | None) -> str:
    """Remove spaces and hyphens and upper-case a trailing 'x'."""
    return _STRIP.sub("", raw or "").upper()


def isbn10_check_digit(first_nine: str) -> str:
    total = sum((10 - i) * int(d) for i, d in enumerate(first_nine))
    check = (11 - total % 11) % 11
    return "X" if check == 10 else str(check)


def isbn13_check_digit(first_twelve: str) -> str:
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(first_twelve))
    return str((10 - total % 10) % 10)


def is_valid_isbn10(isbn: str) -> bool:
    return bool(re.fullmatch(r"\d{9}[\dX]", isbn)) and isbn10_check_digit(isbn[:9]) == isbn[9]


def is_valid_isbn13(isbn: str) -> bool:
    return bool(re.fullmatch(r"\d{13}", isbn)) and isbn13_check_digit(isbn[:12]) == isbn[12]


def isbn10_to_isbn13(isbn10: str) -> str:
    body = "978" + isbn10[:9]
    return body + isbn13_check_digit(body)


def canonicalize_isbn(raw: str | None) -> str:
    """Validate an ISBN-10 or ISBN-13 and return the canonical ISBN-13.

    Raises FieldError with a message explaining how to correct the value.
    """
    isbn = normalize_isbn(raw)
    if not isbn:
        raise FieldError("ISBN is empty.")
    if not re.fullmatch(r"[\dX]+", isbn) or "X" in isbn[:-1]:
        raise FieldError("ISBN may contain only digits (and 'X' as the last character of an ISBN-10).")
    if len(isbn) == 10:
        if not isbn[:9].isdigit():
            raise FieldError("An ISBN-10 must have 9 digits followed by a digit or 'X'.")
        if not is_valid_isbn10(isbn):
            raise FieldError(
                f"Invalid ISBN-10 check digit. For these first 9 digits the last character should be "
                f"'{isbn10_check_digit(isbn[:9])}'. Please re-check the number on the book."
            )
        return isbn10_to_isbn13(isbn)
    if len(isbn) == 13:
        if not isbn.isdigit():
            raise FieldError("An ISBN-13 contains digits only.")
        if not is_valid_isbn13(isbn):
            raise FieldError(
                f"Invalid ISBN-13 check digit. For these first 12 digits the last digit should be "
                f"'{isbn13_check_digit(isbn[:12])}'. Please re-check the number on the book."
            )
        return isbn
    raise FieldError(f"An ISBN must have 10 or 13 characters (you entered {len(isbn)}).")


def format_isbn13(isbn13: str) -> str:
    """Display grouping (prefix-1-5-3-1). Registrant ranges vary, so this is for readability only."""
    if len(isbn13) != 13:
        return isbn13
    return f"{isbn13[:3]}-{isbn13[3]}-{isbn13[4:9]}-{isbn13[9:12]}-{isbn13[12]}"
