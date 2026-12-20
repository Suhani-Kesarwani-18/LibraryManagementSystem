"""Convert ORM objects to plain dictionaries.

Services return dictionaries so the GUI never touches database sessions or lazy-loaded
objects (a common source of 'DetachedInstanceError' crashes).
"""
from __future__ import annotations

from models import Book, BookCopy, Member


def book_to_dict(book: Book, total_copies: int = 0, available_copies: int = 0) -> dict:
    return {
        "id": book.id,
        "book_code": book.book_code,
        "isbn": book.isbn or "",
        "title": book.title,
        "author": book.author,
        "publisher": book.publisher or "",
        "category": book.category,
        "publication_year": book.publication_year or "",
        "edition": book.edition or "",
        "language": getattr(book, "language", "English") or "English",
        "shelf_location": getattr(book, "shelf_location", "") or "",
        "rack_number": getattr(book, "rack_number", "") or "",
        "book_status": getattr(book, "book_status", "ACTIVE") or "ACTIVE",
        "description": getattr(book, "description", "") or "",
        "status": "Archived" if getattr(book, "book_status", "ACTIVE") == "ARCHIVED" else ("Available" if available_copies > 0 else "Out of Stock"),
        "total_copies": total_copies,
        "available_copies": available_copies,
    }


def copy_to_dict(copy: BookCopy) -> dict:
    return {"id": copy.id, "copy_code": copy.copy_code, "status": copy.status, "condition": copy.condition,
            "book_id": copy.book_id}


def member_to_dict(member: Member) -> dict:
    return {
        "id": member.id, "member_code": member.member_code, "full_name": member.full_name,
        "email": member.email, "phone": member.phone, "member_type": member.member_type,
        "course_branch": getattr(member, "course_branch", "") or "",
        "semester": getattr(member, "semester", "") or "",
        "status": member.status, "joined_date": member.joined_date,
    }
