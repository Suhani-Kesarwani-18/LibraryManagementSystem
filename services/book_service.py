"""Business logic for books and physical copies.

Every public method follows the same quality pattern:
  1. validate input (centralized validators)         -> ValidationError
  2. check uniqueness / business rules inside ONE database transaction
  3. save the change and its activity-log entry together (all-or-nothing)
  4. if something was prevented, record a QualityEvent and re-raise
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError

from database.connection import Database
from models import Book, BookCopy
from repositories.book_repository import BookRepository
from repositories.transaction_repository import TransactionRepository
from services.audit_service import AuditService
from services.permissions import (
    PERM_DELETE_BOOKS,
    PERM_MANAGE_BOOKS,
    PERM_MANAGE_COPIES,
    enforce_permission,
)
from services.serializers import book_to_dict, copy_to_dict
from utils.text import normalize_for_match
from validators import rules
from validators.book_validator import BookData, validate_book_input
from validators.errors import BusinessRuleError, DuplicateError, FieldError, ValidationError
from validators.isbn import canonicalize_isbn


@dataclass
class DuplicateCandidate:
    """An existing record that might be the same as the one being added."""
    book: dict
    reason: str


class BookService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    # ---- helpers -------------------------------------------------------------
    @staticmethod
    def _counts(repo: BookRepository, book: Book) -> tuple[int, int]:
        copies = repo.copies_of(book.id)
        return len(copies), sum(1 for c in copies if c.status == "AVAILABLE")

    def _to_dict(self, repo: BookRepository, book: Book) -> dict:
        return book_to_dict(book, *self._counts(repo, book))

    def _clean(self, **fields) -> BookData:
        try:
            return validate_book_input(**fields)
        except ValidationError as exc:
            self.audit.record_validation_failure("Book", exc.errors)
            raise

    def _clean_count(self, value: object, label: str = "copies") -> int:
        try:
            return rules.copy_count(value)
        except FieldError as exc:
            errors = {label: str(exc)}
            self.audit.record_validation_failure("Book", errors)
            raise ValidationError(errors) from exc

    # ---- search before add ---------------------------------------------------
    def find_duplicates(self, title: str | None = None, author: str | None = None,
                        isbn: str | None = None) -> list[DuplicateCandidate]:
        """Never raises: used by the 'search before add' step to show possible matches."""
        found: list[DuplicateCandidate] = []
        seen: set[int] = set()
        with self.db.session_scope() as session:
            repo = BookRepository(session)
            if isbn and isbn.strip():
                try:
                    existing = repo.get_by_isbn(canonicalize_isbn(isbn))
                except FieldError:
                    existing = None
                if existing:
                    seen.add(existing.id)
                    found.append(DuplicateCandidate(self._to_dict(repo, existing), "Same ISBN (exact duplicate)"))
            if title and author and normalize_for_match(title) and normalize_for_match(author):
                for book in repo.find_same_title_author(title, author):
                    if book.id not in seen:
                        seen.add(book.id)
                        found.append(DuplicateCandidate(self._to_dict(repo, book), "Same title and author"))
        return found

    # ---- create --------------------------------------------------------------
    def add_book(self, title: str, author: str, category: str, copies: object = 1, isbn: str | None = None,
                 publisher: str | None = None, publication_year: object = None, edition: str | None = None,
                 shelf_location: str | None = None, description: str | None = None,
                 confirmed_not_duplicate: bool = False,
                 language: str | None = "English", rack_number: str | None = None,
                 book_status: str | None = "ACTIVE") -> dict:
        enforce_permission(self.audit, PERM_MANAGE_BOOKS, "add_book")
        data = self._clean(title=title, author=author, category=category, isbn=isbn, publisher=publisher,
                           publication_year=publication_year, edition=edition,
                           shelf_location=shelf_location, description=description,
                           language=language, rack_number=rack_number, book_status=book_status)
        copy_total = self._clean_count(copies)
        try:
            with self.db.session_scope() as session:
                repo = BookRepository(session)
                if data.isbn:
                    existing = repo.get_by_isbn(data.isbn)
                    if existing:
                        raise DuplicateError(
                            f"A book with ISBN {data.isbn} already exists ({existing.book_code}: {existing.title}). "
                            "Add copies to the existing record instead of creating a new one.",
                            "isbn", [self._to_dict(repo, existing)])
                similar = repo.find_same_title_author(data.title, data.author)
                if similar and not confirmed_not_duplicate:
                    raise DuplicateError(
                        "A book with the same title and author already exists. Please review it; if this is a "
                        "different edition or a different book, confirm and add it.",
                        "title", [self._to_dict(repo, b) for b in similar])

                book = Book(book_code=repo.next_code(), isbn=data.isbn, title=data.title, author=data.author,
                            title_norm=normalize_for_match(data.title), author_norm=normalize_for_match(data.author),
                            publisher=data.publisher, category=data.category,
                            publication_year=data.publication_year, edition=data.edition,
                            language=data.language, shelf_location=data.shelf_location,
                            rack_number=data.rack_number, book_status=data.book_status,
                            description=data.description)
                session.add(book)
                session.flush()
                for _ in range(copy_total):
                    session.add(BookCopy(book_id=book.id, copy_code=repo.next_copy_code(book)))
                    session.flush()
                AuditService.add_activity(session, "BOOK_CREATED",
                                          f"Book '{book.title}' added with {copy_total} copy(ies)", "Book", book.book_code)
                return self._to_dict(repo, book)
        except DuplicateError as exc:
            self.audit.record_quality_event("DUPLICATE_PREVENTED", "Book", str(exc), exc.field, "DUPLICATE_BOOK")
            raise
        except IntegrityError as exc:       # a database constraint caught what the checks missed
            self.audit.record_quality_event("INTEGRITY_VIOLATION", "Book", str(exc.orig), None, "DB_CONSTRAINT")
            raise DuplicateError("The database rejected this book because it would create a duplicate record.") from exc

    # ---- read ----------------------------------------------------------------
    def get_book(self, book_id: int) -> dict | None:
        with self.db.session_scope() as session:
            repo = BookRepository(session)
            book = repo.get(book_id)
            return self._to_dict(repo, book) if book else None

    def list_copies(self, book_id: int) -> list[dict]:
        with self.db.session_scope() as session:
            return [copy_to_dict(c) for c in BookRepository(session).copies_of(book_id)]

    def list_all_copies(self, query: str = "", status: str = "All") -> list[dict]:
        """Return all physical copies joined with book metadata for inventory management."""
        q = (query or "").strip().lower()
        st = (status or "All").strip().upper()
        with self.db.session_scope() as session:
            from sqlalchemy import select
            stmt = select(BookCopy, Book).join(Book, BookCopy.book_id == Book.id).order_by(BookCopy.copy_code)
            rows = []
            for copy, book in session.execute(stmt).all():
                if st != "ALL" and copy.status != st:
                    continue
                if q and q not in copy.copy_code.lower() and q not in book.title.lower() and q not in book.book_code.lower():
                    continue
                d = copy_to_dict(copy)
                d["book_code"] = book.book_code
                d["title"] = book.title
                d["author"] = book.author
                d["category"] = book.category
                rows.append(d)
            return rows

    def available_copies(self, book_code: str) -> list[dict]:
        with self.db.session_scope() as session:
            repo = BookRepository(session)
            book = repo.get_by_code(book_code)
            return [copy_to_dict(c) for c in repo.available_copies(book.id)] if book else []

    # ---- update --------------------------------------------------------------
    def update_book(self, book_id: int, title: str, author: str, category: str, isbn: str | None = None,
                    publisher: str | None = None, publication_year: object = None, edition: str | None = None,
                    shelf_location: str | None = None, description: str | None = None,
                    language: str | None = "English", rack_number: str | None = None,
                    book_status: str | None = "ACTIVE") -> dict:
        enforce_permission(self.audit, PERM_MANAGE_BOOKS, "update_book")
        data = self._clean(title=title, author=author, category=category, isbn=isbn, publisher=publisher,
                           publication_year=publication_year, edition=edition,
                           shelf_location=shelf_location, description=description,
                           language=language, rack_number=rack_number, book_status=book_status)
        try:
            with self.db.session_scope() as session:
                repo = BookRepository(session)
                book = repo.get(book_id)
                if book is None:
                    raise BusinessRuleError("This book no longer exists. Refresh the list.", "BOOK_NOT_FOUND")
                if data.isbn:
                    other = repo.get_by_isbn(data.isbn)
                    if other and other.id != book.id:
                        raise DuplicateError(
                            f"ISBN {data.isbn} already belongs to {other.book_code}: {other.title}.", "isbn",
                            [self._to_dict(repo, other)])
                book.title, book.author, book.category = data.title, data.author, data.category
                book.title_norm, book.author_norm = normalize_for_match(data.title), normalize_for_match(data.author)
                book.isbn, book.publisher = data.isbn, data.publisher
                book.publication_year, book.edition = data.publication_year, data.edition
                book.language, book.shelf_location = data.language, data.shelf_location
                book.rack_number, book.book_status = data.rack_number, data.book_status
                book.description = data.description
                session.flush()
                AuditService.add_activity(session, "BOOK_UPDATED", f"Book '{book.title}' updated", "Book", book.book_code)
                return self._to_dict(repo, book)
        except DuplicateError as exc:
            self.audit.record_quality_event("DUPLICATE_PREVENTED", "Book", str(exc), exc.field, "DUPLICATE_ISBN")
            raise
        except BusinessRuleError as exc:
            self.audit.record_quality_event("INVALID_OPERATION", "Book", str(exc), None, exc.rule_code)
            raise
        except IntegrityError as exc:
            self.audit.record_quality_event("INTEGRITY_VIOLATION", "Book", str(exc.orig), None, "DB_CONSTRAINT")
            raise DuplicateError("The database rejected this change because it would create a duplicate.") from exc

    # ---- delete ----------------------------------------------------------------
    def delete_book(self, book_id: int) -> str:
        """Delete a book and its copies only when it has NO transaction history."""
        enforce_permission(self.audit, PERM_DELETE_BOOKS, "delete_book")
        try:
            with self.db.session_scope() as session:
                repo = BookRepository(session)
                book = repo.get(book_id)
                if book is None:
                    raise BusinessRuleError("This book no longer exists. Refresh the list.", "BOOK_NOT_FOUND")
                if TransactionRepository(session).count_for_book(book.id) > 0:
                    raise BusinessRuleError(
                        f"'{book.title}' cannot be deleted because it has issue/return history. "
                        "History must be preserved. Mark its copies as WITHDRAWN instead.", "BOOK_HAS_HISTORY")
                code, title = book.book_code, book.title
                session.delete(book)
                session.flush()
                AuditService.add_activity(session, "BOOK_DELETED", f"Book '{title}' deleted", "Book", code)
                return code
        except BusinessRuleError as exc:
            self.audit.record_quality_event("INVALID_OPERATION", "Book", str(exc), None, exc.rule_code)
            raise

    # ---- copies ----------------------------------------------------------------
    def add_copies(self, book_id: int, count: object) -> list[dict]:
        enforce_permission(self.audit, PERM_MANAGE_COPIES, "add_copies")
        number = self._clean_count(count, "copies")
        with self.db.session_scope() as session:
            repo = BookRepository(session)
            book = repo.get(book_id)
            if book is None:
                raise BusinessRuleError("This book no longer exists. Refresh the list.", "BOOK_NOT_FOUND")
            created = []
            for _ in range(number):
                copy = BookCopy(book_id=book.id, copy_code=repo.next_copy_code(book))
                session.add(copy)
                session.flush()
                created.append(copy_to_dict(copy))
            AuditService.add_activity(session, "COPIES_ADDED", f"{number} copy(ies) added to '{book.title}'",
                                      "Book", book.book_code)
            return created

    def update_copy(self, copy_code: str, condition: str | None = None, status: str | None = None) -> dict:
        """Change a copy's condition, or mark it AVAILABLE / LOST / WITHDRAWN (never ISSUED by hand)."""
        enforce_permission(self.audit, PERM_MANAGE_COPIES, "update_copy")
        try:
            with self.db.session_scope() as session:
                repo = BookRepository(session)
                copy = repo.get_copy_by_code(copy_code)
                if copy is None:
                    raise BusinessRuleError(f"Copy {copy_code} was not found.", "COPY_NOT_FOUND")
                if status and status != copy.status:
                    if copy.status == "ISSUED" or status == "ISSUED":
                        raise BusinessRuleError(
                            "The ISSUED status is controlled by the Issue/Return screen and cannot be set by hand.",
                            "MANUAL_ISSUED_STATUS")
                    copy.status = rules.choice(status, ["AVAILABLE", "LOST", "WITHDRAWN"], "copy status")
                if condition:
                    copy.condition = rules.choice(condition, ["New", "Good", "Fair", "Poor"], "condition")
                session.flush()
                AuditService.add_activity(session, "COPY_UPDATED", f"Copy {copy.copy_code} set to {copy.status}/{copy.condition}",
                                          "BookCopy", copy.copy_code)
                return copy_to_dict(copy)
        except BusinessRuleError as exc:
            self.audit.record_quality_event("INVALID_OPERATION", "Book", str(exc), None, exc.rule_code)
            raise
        except FieldError as exc:
            errors = {"status": str(exc)}
            self.audit.record_validation_failure("Book", errors)
            raise ValidationError(errors) from exc

    def add_copies_by_isbn(self, isbn: str, count: object) -> dict:
        """When an ISBN already exists, add copies cleanly to that existing title."""
        enforce_permission(self.audit, PERM_MANAGE_COPIES, "add_copies_by_isbn")
        try:
            canon = canonicalize_isbn((isbn or "").strip())
        except FieldError as exc:
            raise ValidationError({"isbn": str(exc)}) from exc
        with self.db.session_scope() as session:
            book = BookRepository(session).get_by_isbn(canon)
            if book is None:
                raise BusinessRuleError(f"No existing book found with ISBN {canon}.", "BOOK_NOT_FOUND")
            book_id = book.id
        created = self.add_copies(book_id, count)
        updated = self.get_book(book_id)
        return {"book": updated, "added_copies": created}

    def archive_book(self, book_id: int) -> dict:
        """Safely archive a book (never deletes history; blocks if active open loans exist)."""
        enforce_permission(self.audit, PERM_MANAGE_BOOKS, "archive_book")
        with self.db.session_scope() as session:
            repo = BookRepository(session)
            book = repo.get(book_id)
            if book is None:
                raise BusinessRuleError("This book no longer exists.", "BOOK_NOT_FOUND")
            copies = repo.copies_of(book.id)
            if any(c.status == "ISSUED" for c in copies):
                raise BusinessRuleError(
                    f"Cannot archive '{book.title}' while copies are currently ISSUED.", "BOOK_HAS_OPEN_LOANS"
                )
            book.book_status = "ARCHIVED"
            session.flush()
            AuditService.add_activity(session, "BOOK_ARCHIVED", f"Book '{book.title}' archived safely", "Book", book.book_code)
            return self._to_dict(repo, book)

    def restore_book(self, book_id: int) -> dict:
        """Restore an archived book back to ACTIVE status."""
        enforce_permission(self.audit, PERM_MANAGE_BOOKS, "restore_book")
        with self.db.session_scope() as session:
            repo = BookRepository(session)
            book = repo.get(book_id)
            if book is None:
                raise BusinessRuleError("This book no longer exists.", "BOOK_NOT_FOUND")
            book.book_status = "ACTIVE"
            session.flush()
            AuditService.add_activity(session, "BOOK_RESTORED", f"Book '{book.title}' restored to ACTIVE", "Book", book.book_code)
            return self._to_dict(repo, book)

    def list_catalogue_facets(self) -> dict:
        """Return distinct categories, authors, publishers, shelves, and racks for management views."""
        with self.db.session_scope() as session:
            from sqlalchemy import select
            books = list(session.scalars(select(Book).order_by(Book.title)))
            authors = sorted({b.author for b in books if b.author})
            publishers = sorted({b.publisher for b in books if b.publisher})
            categories = sorted({b.category for b in books if b.category})
            locations = sorted({
                (b.shelf_location or "", getattr(b, "rack_number", "") or "")
                for b in books
                if b.shelf_location or getattr(b, "rack_number", "")
            })
        return {
            "authors": authors,
            "publishers": publishers,
            "categories": categories,
            "locations": [{"shelf": s, "rack": r} for s, r in locations],
        }
