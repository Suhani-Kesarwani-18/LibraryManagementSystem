"""Tests for ISBN-10 / ISBN-13 validation and canonicalization."""
import pytest

from validators.errors import FieldError
from validators.isbn import (
    canonicalize_isbn, is_valid_isbn10, is_valid_isbn13, isbn10_to_isbn13, normalize_isbn,
)


def test_normalize_removes_hyphens_and_spaces():
    assert normalize_isbn(" 978-0-306 40615-7 ") == "9780306406157"
    assert normalize_isbn("0-8044-2957-x") == "080442957X"


def test_valid_isbn13_and_isbn10():
    assert is_valid_isbn13("9780306406157")
    assert is_valid_isbn10("0306406152")
    assert is_valid_isbn10("080442957X")          # check digit X
    assert is_valid_isbn13("9780131103627")       # K&R, The C Programming Language


def test_isbn10_converts_to_same_isbn13():
    assert isbn10_to_isbn13("0306406152") == "9780306406157"
    assert canonicalize_isbn("0-306-40615-2") == canonicalize_isbn("978-0-306-40615-7")


@pytest.mark.parametrize("bad", ["9780306406158", "0306406153", "12345", "ABCDEFGHIJ", "97803064061XX", "123456789012345"])
def test_invalid_isbns_are_rejected(bad):
    with pytest.raises(FieldError):
        canonicalize_isbn(bad)


def test_bad_check_digit_message_suggests_correct_digit():
    with pytest.raises(FieldError) as exc:
        canonicalize_isbn("9780306406158")
    assert "'7'" in str(exc.value)


def test_empty_isbn_rejected():
    with pytest.raises(FieldError):
        canonicalize_isbn("   ")
