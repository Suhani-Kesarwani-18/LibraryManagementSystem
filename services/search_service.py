"""Searching books and members, and auto-complete suggestions (always from the real database)."""
from __future__ import annotations

from database.connection import Database
from repositories.book_repository import BookRepository
from repositories.member_repository import MemberRepository
from services.serializers import book_to_dict, member_to_dict


class SearchService:
    def __init__(self, db: Database):
        self.db = db

    def search_books(self, text: str = "", category: str | None = None, availability: str = "All",
                     author: str | None = None, sort_by: str = "Title") -> list[dict]:
        with self.db.session_scope() as session:
            return [book_to_dict(b, total, avail)
                    for b, total, avail in BookRepository(session).search(
                        text=text, category=category, availability=availability, author=author, sort_by=sort_by
                    )]

    def list_authors(self) -> list[str]:
        with self.db.session_scope() as session:
            return BookRepository(session).distinct_authors()

    def search_members(self, text: str = "", member_type: str | None = None, status: str | None = None) -> list[dict]:
        with self.db.session_scope() as session:
            return [member_to_dict(m) for m in MemberRepository(session).search(text, member_type, status)]

    # ---- auto-complete providers: each returns a list of strings -------------------
    def suggest_titles(self, prefix: str) -> list[str]:
        with self.db.session_scope() as session:
            return BookRepository(session).suggest_titles(prefix)

    def suggest_authors(self, prefix: str) -> list[str]:
        with self.db.session_scope() as session:
            return BookRepository(session).suggest_authors(prefix)

    def suggest_categories(self, prefix: str) -> list[str]:
        with self.db.session_scope() as session:
            return BookRepository(session).suggest_categories(prefix)

    def suggest_book_terms(self, prefix: str) -> list[str]:
        with self.db.session_scope() as session:
            return BookRepository(session).suggest_search_terms(prefix)

    def suggest_member_terms(self, prefix: str) -> list[str]:
        with self.db.session_scope() as session:
            return MemberRepository(session).suggest_search_terms(prefix)

    def suggest_book_labels(self, prefix: str) -> list[str]:
        with self.db.session_scope() as session:
            return BookRepository(session).suggest_labels(prefix)

    def suggest_member_labels(self, prefix: str, active_only: bool = True) -> list[str]:
        with self.db.session_scope() as session:
            return MemberRepository(session).suggest_labels(prefix, active_only=active_only)
