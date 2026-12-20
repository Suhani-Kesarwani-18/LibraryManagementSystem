"""Validation of book (bibliographic) data."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from config import settings
from validators import rules
from validators.errors import FieldError, ValidationError
from validators.isbn import canonicalize_isbn


@dataclass(frozen=True)
class BookData:
    """Cleaned, standardized book data that is safe to save."""
    title: str
    author: str
    category: str
    isbn: str | None = None
    publisher: str | None = None
    publication_year: int | None = None
    edition: str | None = None
    language: str = "English"
    shelf_location: str | None = None
    rack_number: str | None = None
    book_status: str = "ACTIVE"
    description: str | None = None


def validate_book_input(
    title: str | None,
    author: str | None,
    category: str | None,
    isbn: str | None = None,
    publisher: str | None = None,
    publication_year: object = None,
    edition: str | None = None,
    shelf_location: str | None = None,
    description: str | None = None,
    today: date | None = None,
    language: str | None = "English",
    rack_number: str | None = None,
    book_status: str | None = "ACTIVE",
) -> BookData:
    """Check every book field; raise ValidationError listing ALL problems at once."""
    errors: dict[str, str] = {}
    clean: dict[str, object] = {}

    def run(field: str, func, *args, **kwargs):
        try:
            clean[field] = func(*args, **kwargs)
        except FieldError as exc:
            errors[field] = str(exc)

    run("title", lambda: rules.must_contain_letter_or_digit(rules.required_text(title, "Title", 300), "Title"))
    run("author", lambda: rules.must_contain_letter_or_digit(rules.required_text(author, "Author", 200), "Author"))
    run("category", rules.choice, category, settings.BOOK_CATEGORIES, "category")
    run("publisher", rules.optional_text, publisher, "Publisher", 200)
    run("edition", rules.optional_text, edition, "Edition", 50)
    run("language", lambda: rules.optional_text(language, "Language", 40) or "English")
    run("shelf_location", rules.optional_text, shelf_location, "Shelf location", 50)
    run("rack_number", rules.optional_text, rack_number, "Rack number", 50)
    run("book_status", rules.choice, (book_status or "ACTIVE").upper(), ["ACTIVE", "ARCHIVED"], "book status")
    run("description", rules.optional_text, description, "Description", 1000)
    run("publication_year", rules.publication_year, publication_year, today)

    raw_isbn = (isbn or "").strip()
    if raw_isbn:
        run("isbn", canonicalize_isbn, raw_isbn)
    else:
        clean["isbn"] = None

    if errors:
        raise ValidationError(errors)
    return BookData(**clean)  # type: ignore[arg-type]
