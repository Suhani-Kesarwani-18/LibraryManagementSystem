"""Database queries for books and their physical copies (no business rules here)."""
from __future__ import annotations

import re

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from config import settings
from models import Book, BookCopy
from utils.text import normalize_for_match
from validators.errors import FieldError
from validators.isbn import canonicalize_isbn, normalize_isbn


class BookRepository:
    def __init__(self, session: Session):
        self.session = session

    # ---- single records ------------------------------------------------------
    def get(self, book_id: int) -> Book | None:
        return self.session.get(Book, book_id)

    def get_by_code(self, code: str) -> Book | None:
        return self.session.scalar(select(Book).where(Book.book_code == (code or "").strip().upper()))

    def get_by_isbn(self, isbn: str) -> Book | None:
        return self.session.scalar(select(Book).where(Book.isbn == isbn))

    def find_same_title_author(self, title: str, author: str, exclude_id: int | None = None) -> list[Book]:
        stmt = select(Book).where(
            Book.title_norm == normalize_for_match(title),
            Book.author_norm == normalize_for_match(author),
        )
        if exclude_id is not None:
            stmt = stmt.where(Book.id != exclude_id)
        return list(self.session.scalars(stmt))

    def next_code(self) -> str:
        last = self.session.scalar(select(func.max(Book.book_code)))
        number = int(last.split("-")[1]) + 1 if last else 1
        return f"{settings.BOOK_CODE_PREFIX}{number:05d}"

    # ---- copies --------------------------------------------------------------
    def get_copy_by_code(self, copy_code: str) -> BookCopy | None:
        return self.session.scalar(select(BookCopy).where(BookCopy.copy_code == (copy_code or "").strip().upper()))

    def copies_of(self, book_id: int) -> list[BookCopy]:
        return list(self.session.scalars(
            select(BookCopy).where(BookCopy.book_id == book_id).order_by(BookCopy.copy_code)))

    def available_copies(self, book_id: int) -> list[BookCopy]:
        return list(self.session.scalars(
            select(BookCopy).where(BookCopy.book_id == book_id, BookCopy.status == "AVAILABLE")
            .order_by(BookCopy.copy_code)))

    def next_copy_code(self, book: Book) -> str:
        last = self.session.scalar(select(func.max(BookCopy.copy_code)).where(BookCopy.book_id == book.id))
        number = int(last.rsplit("-C", 1)[1]) + 1 if last else 1
        return f"{book.book_code}-C{number:02d}"

    # ---- searching -----------------------------------------------------------
    def search(self, text: str = "", category: str | None = None, availability: str = "All",
               author: str | None = None, sort_by: str = "Title", limit: int = 500) -> list[tuple[Book, int, int]]:
        """Return (book, total_copies, available_copies) rows matching the filters."""
        total = func.count(BookCopy.id)
        available = func.coalesce(func.sum(case((BookCopy.status == "AVAILABLE", 1), else_=0)), 0)
        stmt = (select(Book, total, available)
                .outerjoin(BookCopy, BookCopy.book_id == Book.id)
                .group_by(Book.id))

        text = (text or "").strip()
        if text:
            conds = [
                Book.title.icontains(text, autoescape=True),
                Book.author.icontains(text, autoescape=True),
                Book.book_code.icontains(text, autoescape=True),
                Book.publisher.icontains(text, autoescape=True),
            ]
            digits = normalize_isbn(text)
            if len(digits) >= 4 and re.fullmatch(r"[\dX]+", digits):
                conds.append(Book.isbn.contains(digits, autoescape=True))
                try:
                    conds.append(Book.isbn == canonicalize_isbn(text))   # ISBN-10 typed, ISBN-13 stored
                except FieldError:
                    pass
            stmt = stmt.where(or_(*conds))
        if category and category != "All":
            stmt = stmt.where(Book.category == category)
        if author and author != "All":
            stmt = stmt.where(Book.author.icontains(author, autoescape=True))
        if availability == "Available":
            stmt = stmt.having(available > 0)
        elif availability == "Not available":
            stmt = stmt.having(available == 0)

        # Sort order
        if sort_by == "Author":
            stmt = stmt.order_by(Book.author, Book.title)
        elif sort_by == "Year (Newest)":
            stmt = stmt.order_by(Book.publication_year.desc().nullslast(), Book.title)
        elif sort_by == "Total Copies":
            stmt = stmt.order_by(total.desc(), Book.title)
        elif sort_by == "Available Copies":
            stmt = stmt.order_by(available.desc(), Book.title)
        elif sort_by == "Book Code":
            stmt = stmt.order_by(Book.book_code)
        else:
            stmt = stmt.order_by(Book.title)

        return [(b, int(t), int(a)) for b, t, a in self.session.execute(stmt.limit(limit)).all()]

    def distinct_authors(self, limit: int = 200) -> list[str]:
        """List distinct authors currently present in the database."""
        return list(self.session.scalars(select(Book.author).distinct().order_by(Book.author).limit(limit)))

    # ---- auto-complete -------------------------------------------------------
    def suggest_titles(self, prefix: str, limit: int = 10) -> list[str]:
        p = (prefix or "").strip()
        return list(self.session.scalars(select(Book.title).where(Book.title.icontains(p, autoescape=True))
                                         .distinct().order_by(Book.title).limit(limit)))

    def suggest_authors(self, prefix: str, limit: int = 10) -> list[str]:
        p = (prefix or "").strip()
        return list(self.session.scalars(select(Book.author).where(Book.author.icontains(p, autoescape=True))
                                         .distinct().order_by(Book.author).limit(limit)))

    def suggest_search_terms(self, prefix: str, limit: int = 8) -> list[str]:
        """Titles, authors and ISBNs that contain the typed text."""
        found = self.suggest_titles(prefix, limit) + self.suggest_authors(prefix, limit)
        digits = normalize_isbn(prefix)
        if len(digits) >= 3 and re.fullmatch(r"[\dX]+", digits):
            found += list(self.session.scalars(select(Book.isbn).where(
                Book.isbn.contains(digits, autoescape=True)).limit(limit)))
        return list(dict.fromkeys(x for x in found if x))

    def suggest_categories(self, prefix: str, limit: int = 10) -> list[str]:
        """Predefined and stored book categories matching prefix."""
        p = (prefix or "").strip().lower()
        all_cats = list(settings.BOOK_CATEGORIES)
        db_cats = list(self.session.scalars(select(Book.category).distinct().where(Book.category.isnot(None))))
        for c in db_cats:
            if c and c not in all_cats:
                all_cats.append(c)
        matches = [c for c in all_cats if p in c.lower()]
        return matches[:limit]

    def suggest_labels(self, prefix: str, limit: int = 10) -> list[str]:
        """'BK-00001 - Title' labels (used on the Issue screen)."""
        p = (prefix or "").strip()
        rows = self.session.execute(
            select(Book.book_code, Book.title)
            .where(or_(Book.title.icontains(p, autoescape=True), Book.book_code.icontains(p, autoescape=True)))
            .order_by(Book.title).limit(limit)).all()
        return [f"{code} - {title}" for code, title in rows]
