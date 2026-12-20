"""Book = bibliographic record (the title). Physical items are BookCopy rows."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base, now


class Book(Base):
    __tablename__ = "books"
    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="ck_books_title_not_blank"),
        CheckConstraint("length(trim(author)) > 0", name="ck_books_author_not_blank"),
        CheckConstraint("isbn IS NULL OR length(isbn) = 13", name="ck_books_isbn_len"),
        CheckConstraint("publication_year IS NULL OR publication_year >= 1000", name="ck_books_year"),
        Index("ix_books_title_author_norm", "title_norm", "author_norm"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    book_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)   # BK-00001
    isbn: Mapped[str | None] = mapped_column(String(13), unique=True, nullable=True)  # canonical ISBN-13
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    author: Mapped[str] = mapped_column(String(200), nullable=False)
    title_norm: Mapped[str] = mapped_column(String(300), nullable=False)   # for duplicate matching
    author_norm: Mapped[str] = mapped_column(String(200), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    publication_year: Mapped[int | None] = mapped_column(Integer)
    edition: Mapped[str | None] = mapped_column(String(50))
    language: Mapped[str] = mapped_column(String(40), nullable=False, default="English")
    shelf_location: Mapped[str | None] = mapped_column(String(50), nullable=True)
    rack_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    book_status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now, nullable=False)

    copies: Mapped[list["BookCopy"]] = relationship(  # noqa: F821
        back_populates="book", cascade="all, delete-orphan", passive_deletes=False
    )

    def __repr__(self) -> str:
        return f"<Book {self.book_code} {self.title!r}>"
