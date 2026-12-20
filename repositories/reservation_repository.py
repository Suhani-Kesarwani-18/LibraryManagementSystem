"""Database queries and operations for book reservations."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from config import settings

from models.book import Book
from models.book_copy import BookCopy
from models.member import Member
from models.reservation import Reservation


class ReservationRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, book_id: int, member_id: int, reservation_date: date | None = None) -> Reservation:
        reservation = Reservation(
            book_id=book_id,
            member_id=member_id,
            reservation_date=reservation_date or date.today(),
            status="PENDING",
        )
        self.session.add(reservation)
        self.session.flush()
        return reservation

    def get(self, reservation_id: int) -> Reservation | None:
        return self.session.get(Reservation, reservation_id)

    def find_active_by_member_and_book(self, member_id: int, book_id: int) -> Reservation | None:
        """Return existing hold if member already requested this book and it is not resolved."""
        stmt = select(Reservation).where(
            Reservation.member_id == member_id,
            Reservation.book_id == book_id,
            Reservation.status.in_(["PENDING", "NOTIFIED"]),
        )
        return self.session.scalar(stmt)

    def count_active_for_member(self, member_id: int) -> int:
        stmt = select(func.count(Reservation.id)).where(
            Reservation.member_id == member_id,
            Reservation.status.in_(["PENDING", "NOTIFIED"]),
        )
        return int(self.session.scalar(stmt) or 0)

    def next_in_queue(self, book_id: int) -> Reservation | None:
        """First pending reservation in queue for a given book."""
        stmt = (
            select(Reservation)
            .where(Reservation.book_id == book_id, Reservation.status == "PENDING")
            .order_by(Reservation.reservation_date.asc(), Reservation.id.asc())
            .limit(1)
        )
        return self.session.scalar(stmt)

    def list_all(self, status: str = "All", limit: int = 1000) -> list[dict]:
        """Joined reservation list for admin and reporting."""
        stmt = (
            select(Reservation, Book, Member)
            .join(Book, Reservation.book_id == Book.id)
            .join(Member, Reservation.member_id == Member.id)
            .order_by(Reservation.reservation_date.desc(), Reservation.id.desc())
        )
        if status and status != "All":
            stmt = stmt.where(Reservation.status == status.upper())
        avail_counts = dict(
            self.session.execute(
                select(BookCopy.book_id, func.count(BookCopy.id))
                .where(BookCopy.status == "AVAILABLE")
                .group_by(BookCopy.book_id)
            ).all()
        )
        out: list[dict] = []
        for r, b, m in self.session.execute(stmt.limit(limit)).all():
            out.append({
                "id": r.id,
                "book_id": b.id,
                "book_code": b.book_code,
                "title": b.title,
                "author": b.author,
                "available_copies": int(avail_counts.get(b.id, 0)),
                "member_id": m.id,
                "member_code": m.member_code,
                "member_name": m.full_name,
                "reservation_date": r.reservation_date,
                "hold_expires_on": r.reservation_date + timedelta(days=getattr(settings, "RESERVATION_HOLD_DAYS", 3)),
                "status": r.status,
                "created_at": r.created_at,
            })
        return out

    def list_for_member(self, member_id: int, status: str = "All") -> list[dict]:
        """Reservations belonging to a specific student / patron."""
        stmt = (
            select(Reservation, Book)
            .join(Book, Reservation.book_id == Book.id)
            .where(Reservation.member_id == member_id)
            .order_by(Reservation.reservation_date.desc(), Reservation.id.desc())
        )
        if status and status != "All":
            stmt = stmt.where(Reservation.status == status.upper())
        out: list[dict] = []
        for r, b in self.session.execute(stmt).all():
            out.append({
                "id": r.id,
                "book_id": b.id,
                "book_code": b.book_code,
                "title": b.title,
                "author": b.author,
                "reservation_date": r.reservation_date,
                "hold_expires_on": r.reservation_date + timedelta(days=getattr(settings, "RESERVATION_HOLD_DAYS", 3)),
                "status": r.status,
                "created_at": r.created_at,
            })
        return out

