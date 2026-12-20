"""Book rules: validation, duplicate prevention (service AND database level), deletion safety."""
import pytest
from sqlalchemy.exc import IntegrityError

from models import Book
from validators.errors import BusinessRuleError, DuplicateError, ValidationError


def test_add_valid_book_creates_book_and_copies(ctx):
    book = ctx.books.add_book("Operating Systems", "A. Tanenbaum", "Computer Science", copies=3)
    assert book["book_code"] == "BK-00001"
    assert book["total_copies"] == 3 and book["available_copies"] == 3
    assert [c["copy_code"] for c in ctx.books.list_copies(book["id"])] == ["BK-00001-C01", "BK-00001-C02", "BK-00001-C03"]


def test_invalid_isbn_is_rejected_and_nothing_is_saved(ctx):
    with pytest.raises(ValidationError) as exc:
        ctx.books.add_book("Bad Book", "Someone", "Other", isbn="9780132350885")
    assert "isbn" in exc.value.errors
    assert ctx.search.search_books("Bad Book") == []
    assert ctx.quality.prevented_summary()["validation_failures"] == 1


@pytest.mark.parametrize("bad", [0, -1, 101, "x", None])
def test_invalid_copy_counts_are_rejected(ctx, bad):
    with pytest.raises(ValidationError):
        ctx.books.add_book("Some Book", "Author", "Other", copies=bad)
    assert ctx.search.search_books("") == []


def test_duplicate_isbn_is_blocked_even_when_typed_as_isbn10(ctx, book):
    with pytest.raises(DuplicateError):
        ctx.books.add_book("Clean Code (copy)", "R. Martin", "Computer Science", isbn="0-13-235088-2")
    assert len(ctx.search.search_books("")) == 1
    assert ctx.quality.prevented_summary()["duplicates_prevented"] == 1


def test_same_title_and_author_needs_confirmation(ctx, book):
    with pytest.raises(DuplicateError) as exc:
        ctx.books.add_book("  clean   code ", "robert c. martin", "Computer Science")
    assert exc.value.matches and exc.value.field == "title"
    second = ctx.books.add_book("clean code", "robert c. martin", "Computer Science", edition="2nd",
                                confirmed_not_duplicate=True)
    assert second["book_code"] == "BK-00002"


def test_same_title_different_author_is_not_a_duplicate(ctx, book):
    other = ctx.books.add_book("Clean Code", "Another Author", "Computer Science")
    assert other["book_code"] == "BK-00002"


def test_find_duplicates_for_search_before_add(ctx, book):
    found = ctx.books.find_duplicates(isbn="978-0-13-235088-4")
    assert [d.book["book_code"] for d in found] == ["BK-00001"]
    assert ctx.books.find_duplicates(title="Unknown", author="Nobody") == []


def test_database_rejects_duplicate_isbn_even_if_service_is_bypassed(ctx, book):
    with pytest.raises(IntegrityError):
        with ctx.db.session_scope() as session:
            session.add(Book(book_code="BK-99999", isbn="9780132350884", title="x", author="y",
                             title_norm="x", author_norm="y", category="Other"))


def test_update_to_another_books_isbn_is_rejected(ctx, book):
    other = ctx.books.add_book("Design Patterns", "Gamma", "Computer Science", isbn="9780201633610")
    with pytest.raises(DuplicateError):
        ctx.books.update_book(other["id"], "Design Patterns", "Gamma", "Computer Science", isbn="9780132350884")
    assert ctx.books.get_book(other["id"])["isbn"] == "9780201633610"


def test_update_book_changes_fields(ctx, book):
    updated = ctx.books.update_book(book["id"], "Clean Code 2", "Robert Martin", "Engineering", isbn="9780132350884")
    assert updated["title"] == "Clean Code 2" and updated["category"] == "Engineering"


def test_delete_book_without_history_removes_copies(ctx, book):
    ctx.books.delete_book(book["id"])
    assert ctx.books.get_book(book["id"]) is None
    assert ctx.books.list_copies(book["id"]) == []


def test_delete_book_with_history_is_blocked(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    ctx.circulation.return_book("BK-00001-C01")
    with pytest.raises(BusinessRuleError):
        ctx.books.delete_book(book["id"])
    assert ctx.books.get_book(book["id"]) is not None
    assert len(ctx.circulation.history()) == 1


def test_manual_issued_status_is_not_allowed(ctx, book):
    with pytest.raises(BusinessRuleError):
        ctx.books.update_copy("BK-00001-C01", status="ISSUED")
    assert ctx.books.update_copy("BK-00001-C01", status="LOST")["status"] == "LOST"
    assert len(ctx.books.available_copies("BK-00001")) == 1
