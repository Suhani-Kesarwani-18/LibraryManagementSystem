"""Automated tests for Phase 3A: Book Management CRUD, Filtering, Sorting, and Validation."""
from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from models.book import Book
from ui.dialogs.book_details_dialog import BookDetailsDialog
from ui.windows.books_window import BooksWindow
from validators.errors import BusinessRuleError, DuplicateError, ValidationError


@pytest.fixture()
def app():
    return QApplication.instance() or QApplication([])


def test_add_book_with_shelf_location_and_description(ctx):
    """Test adding a book with complete metadata including shelf location and description."""
    book = ctx.books.add_book(
        title="Introduction to Algorithms",
        author="Thomas H. Cormen",
        category="Computer Science",
        isbn="9780262033848",
        publisher="MIT Press",
        publication_year=2009,
        edition="3rd Edition",
        shelf_location="Floor 2, Rack CS-10",
        description="Standard textbook on computer algorithms and complexity analysis.",
        copies=4,
    )

    assert book is not None
    assert book["book_code"] == "BK-00001"
    assert book["title"] == "Introduction to Algorithms"
    assert book["author"] == "Thomas H. Cormen"
    assert book["isbn"] == "9780262033848"
    assert book["shelf_location"] == "Floor 2, Rack CS-10"
    assert book["description"] == "Standard textbook on computer algorithms and complexity analysis."
    assert book["total_copies"] == 4
    assert book["available_copies"] == 4
    assert book["status"] == "Available"

    # Verify database persistence
    stored = ctx.books.get_book(book["id"])
    assert stored["shelf_location"] == "Floor 2, Rack CS-10"
    assert stored["description"] == "Standard textbook on computer algorithms and complexity analysis."


def test_update_book_metadata(ctx):
    """Test updating existing book including shelf location and description."""
    book = ctx.books.add_book(
        title="Database System Concepts",
        author="Abraham Silberschatz",
        category="Computer Science",
        copies=2,
    )
    assert book["shelf_location"] == ""

    updated = ctx.books.update_book(
        book["id"],
        title="Database System Concepts",
        author="Abraham Silberschatz",
        category="Computer Science",
        shelf_location="Section DB, Shelf 4",
        description="Core database management systems concepts and SQL.",
    )

    assert updated["shelf_location"] == "Section DB, Shelf 4"
    assert updated["description"] == "Core database management systems concepts and SQL."


def test_duplicate_isbn_prevention(ctx):
    """Test that duplicate ISBN cannot be entered."""
    ctx.books.add_book(
        title="Original Book",
        author="Author One",
        category="Science",
        isbn="9780132350884",
        copies=1,
    )

    with pytest.raises(DuplicateError, match="ISBN"):
        ctx.books.add_book(
            title="Duplicate Book",
            author="Author Two",
            category="Science",
            isbn="9780132350884",
            copies=1,
        )


def test_validation_errors_prevent_empty_and_bad_data(ctx):
    """Test required fields, bad year, and bad copy counts are caught before database."""
    # Empty title
    with pytest.raises(ValidationError):
        ctx.books.add_book(title="", author="Author", category="Science")

    # Empty author
    with pytest.raises(ValidationError):
        ctx.books.add_book(title="Valid Title", author="", category="Science")

    # Future publication year
    with pytest.raises(ValidationError):
        ctx.books.add_book(title="Future Book", author="Author", category="Science", publication_year=2099)

    # Negative copies
    with pytest.raises(ValidationError):
        ctx.books.add_book(title="Title", author="Author", category="Science", copies=-5)


def test_prevent_deletion_of_book_with_history(ctx):
    """Test that a book with loan history cannot be deleted."""
    book = ctx.books.add_book("Book With History", "Some Author", "Science", copies=2)
    member = ctx.members.register_member("MEM-00001", "Asha Rawat", "asha@example.com", "9876543210", "Student")
    copies = ctx.books.list_copies(book["id"])
    ctx.circulation.issue_book(copies[0]["copy_code"], member["member_code"])

    with pytest.raises(BusinessRuleError, match="history"):
        ctx.books.delete_book(book["id"])

    # Book still exists
    assert ctx.books.get_book(book["id"]) is not None


def test_delete_eligible_book_without_history(ctx):
    """Test that a book with no loan history can be cleanly deleted."""
    book = ctx.books.add_book("Deletable Title", "Someone", "Literature", copies=2)
    book_id = book["id"]

    code = ctx.books.delete_book(book_id)
    assert code == book["book_code"]
    assert ctx.books.get_book(book_id) is None


def test_search_and_filter_by_author_and_category(ctx):
    """Test filtering books by category, author, and availability status."""
    ctx.books.add_book("Clean Architecture", "Robert C. Martin", "Computer Science", copies=2)
    ctx.books.add_book("The Pragmatic Programmer", "David Thomas", "Computer Science", copies=3)
    ctx.books.add_book("A Brief History of Time", "Stephen Hawking", "Science", copies=1)

    # Filter by category
    cs_books = ctx.search.search_books(category="Computer Science")
    assert len(cs_books) == 2
    assert all(b["category"] == "Computer Science" for b in cs_books)

    # Filter by author
    hawking_books = ctx.search.search_books(author="Stephen Hawking")
    assert len(hawking_books) == 1
    assert hawking_books[0]["title"] == "A Brief History of Time"

    # Distinct authors list
    authors = ctx.search.list_authors()
    assert "David Thomas" in authors
    assert "Robert C. Martin" in authors
    assert "Stephen Hawking" in authors


def test_sorting_books(ctx):
    """Test sorting books by Title, Author, Total Copies."""
    ctx.books.add_book("The Great Gatsby", "F. Scott Fitzgerald", "Literature", copies=1)
    ctx.books.add_book("Algorithms Unlocked", "Thomas H. Cormen", "Computer Science", copies=5)
    ctx.books.add_book("Basic Economics", "Thomas Sowell", "Management", copies=2)

    # Sort by Title (ascending)
    by_title = ctx.search.search_books(sort_by="Title")
    titles = [b["title"] for b in by_title]
    assert titles == sorted(titles)

    # Sort by Total Copies (descending)
    by_copies = ctx.search.search_books(sort_by="Total Copies")
    assert by_copies[0]["total_copies"] == 5
    assert by_copies[0]["title"] == "Algorithms Unlocked"


def test_book_details_dialog(ctx, app):
    """Verify BookDetailsDialog renders full bibliographic details and copy inventory."""
    book = ctx.books.add_book(
        title="Artificial Intelligence: A Modern Approach",
        author="Stuart Russell",
        category="Computer Science",
        isbn="9780136042594",
        publisher="Pearson",
        publication_year=2020,
        shelf_location="Shelf AI-01",
        description="Comprehensive guide to contemporary artificial intelligence.",
        copies=2,
    )
    copies = ctx.books.list_copies(book["id"])

    dlg = BookDetailsDialog(None, book, copies)
    assert dlg.windowTitle() == f"Book Details • {book['book_code']}"
    assert "Artificial Intelligence" in dlg.book["title"]
    assert len(dlg.copies) == 2
    dlg.close()


def test_books_window_ui_integration(ctx, app, monkeypatch):
    """Verify BooksWindow loads, filters, and manages book records."""
    monkeypatch.setattr("ui.windows.books_window.show_info", lambda *a, **kw: None)
    monkeypatch.setattr("ui.windows.books_window.show_warning", lambda *a, **kw: None)
    win = BooksWindow(ctx)
    win.refresh()
    assert win.table is not None
    assert win.author_filter.count() >= 1
    assert "All Authors" in win.author_filter.itemText(0)

    # Add a book via form fields
    win.title.setText("Designing Data-Intensive Applications")
    win.author.setText("Martin Kleppmann")
    win.category.setCurrentText("Computer Science")
    win.shelf_location.setText("Floor 3, Rack D-02")
    win.description.setText("Reliability, scalability, and maintainability.")
    win.copies.setValue(2)

    win._save_new(confirmed=True)

    # Verify appears in table
    win.refresh()
    assert win.count_label.text() != "0 book title(s) shown"

    # Select the added book
    rows = ctx.search.search_books("Designing Data-Intensive Applications")
    assert len(rows) == 1
    win.table.table.selectRow(0)
    assert win.shelf_location.text() == "Floor 3, Rack D-02"
    assert win.description.text() == "Reliability, scalability, and maintainability."

    # Clear form
    win.clear_form()
    assert win.shelf_location.text() == ""
    assert win.selected_id is None
    win.close()
