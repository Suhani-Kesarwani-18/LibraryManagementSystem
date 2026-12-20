"""Tests for centralized book / member / date validation."""
from datetime import date

import pytest

from validators import rules
from validators.book_validator import validate_book_input
from validators.errors import FieldError, ValidationError
from validators.member_validator import validate_member_input
from validators.transaction_validator import validate_issue_dates, validate_return_date


# ---- books ----------------------------------------------------------------
def test_valid_book_is_cleaned():
    book = validate_book_input("  The  C Programming   Language ", "Kernighan & Ritchie", "computer science",
                               isbn="0-13-110362-8", publication_year="1988")
    assert book.title == "The C Programming Language"
    assert book.category == "Computer Science"          # standardized from dropdown list
    assert book.isbn == "9780131103627"                 # canonical ISBN-13
    assert book.publication_year == 1988


def test_book_without_isbn_is_allowed():
    assert validate_book_input("Old Notes", "Anon", "Other").isbn is None


def test_book_reports_all_errors_at_once():
    with pytest.raises(ValidationError) as exc:
        validate_book_input("   ", "", "Cooking", isbn="123", publication_year="abcd")
    assert set(exc.value.errors) == {"title", "author", "category", "isbn", "publication_year"}


def test_future_publication_year_rejected():
    with pytest.raises(FieldError):
        rules.publication_year(2100, today=date(2026, 10, 11))


# ---- copy counts ----------------------------------------------------------
@pytest.mark.parametrize("good", [1, "5", 100])
def test_valid_copy_counts(good):
    assert rules.copy_count(good) == int(good)


@pytest.mark.parametrize("bad", [0, -2, 101, "abc", "", None, 2.5, True])
def test_invalid_copy_counts(bad):
    with pytest.raises(FieldError):
        rules.copy_count(bad)


# ---- members --------------------------------------------------------------
def test_valid_member_is_standardized():
    m = validate_member_input("mem-00007", "  Asha   Rawat ", "Asha.Rawat@Example.COM", "+91 98765-43210", "student")
    assert (m.member_code, m.full_name, m.email, m.phone, m.member_type) == (
        "MEM-00007", "Asha Rawat", "asha.rawat@example.com", "9876543210", "Student")


@pytest.mark.parametrize("bad", ["plainaddress", "a@b", "a@@b.com", "a b@c.com", "a..b@c.com", "", None])
def test_invalid_emails(bad):
    with pytest.raises(FieldError):
        rules.email_address(bad)


@pytest.mark.parametrize("bad", ["12345", "5876543210", "98765abcde", "", "98765432101234"])
def test_invalid_phones(bad):
    with pytest.raises(FieldError):
        rules.phone_number(bad)


@pytest.mark.parametrize("raw", ["9876543210", "+91 9876543210", "09876543210", "98765-43210", "(98765) 43210"])
def test_phone_formats_standardize_to_ten_digits(raw):
    assert rules.phone_number(raw) == "9876543210"


@pytest.mark.parametrize("bad", ["MEM-1", "mem00001", "ABC-00001", "", None])
def test_invalid_member_codes(bad):
    with pytest.raises(FieldError):
        rules.member_code(bad)


@pytest.mark.parametrize("bad", ["R2D2", "A", "  ", "5Name", "Name<script>"])
def test_invalid_names(bad):
    with pytest.raises(FieldError):
        rules.person_name(bad)


def test_member_dropdown_values_enforced():
    with pytest.raises(ValidationError) as exc:
        validate_member_input("MEM-00001", "Ravi Kumar", "r@x.com", "9876543210", "Alien", "ACTIVE")
    assert "member_type" in exc.value.errors


# ---- dates ----------------------------------------------------------------
def test_issue_dates_rules():
    today = date(2026, 10, 11)
    validate_issue_dates(date(2026, 10, 11), date(2026, 10, 25), today)       # ok
    with pytest.raises(ValidationError):
        validate_issue_dates(date(2026, 10, 12), date(2026, 10, 25), today)   # future issue
    with pytest.raises(ValidationError):
        validate_issue_dates(date(2026, 10, 11), date(2026, 10, 1), today)    # due before issue


def test_return_date_rules():
    today = date(2026, 10, 11)
    validate_return_date(date(2026, 10, 1), date(2026, 10, 11), today)
    with pytest.raises(ValidationError):
        validate_return_date(date(2026, 10, 5), date(2026, 10, 1), today)
    with pytest.raises(ValidationError):
        validate_return_date(date(2026, 10, 5), date(2026, 10, 20), today)
