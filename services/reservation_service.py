"""Business logic for book reservations and queue management."""
from __future__ import annotations

from datetime import date

from database.connection import Database
from models.book import Book
from models.member import Member
from models.notification import Notification
from repositories.member_repository import MemberRepository
from repositories.reservation_repository import ReservationRepository
from services.audit_service import AuditService
from services.permissions import (
    PATRON_ROLES,
    PERM_MANAGE_RESERVATIONS,
    enforce_patron_ownership,
    enforce_permission,
    normalize_role,
)
from validators.errors import BusinessRuleError


class ReservationService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    def _reject(self, operation: str, error: Exception, rule_code: str) -> None:
        self.audit.record_quality_event("INVALID_OPERATION", operation, str(error), None, rule_code)

    def create_reservation(self, book_id: int, member_id: int, reservation_date: date | None = None) -> dict:
        """Place a hold request for a book title."""
        reservation_date = reservation_date or date.today()
        try:
            with self.db.session_scope() as session:
                book = session.get(Book, book_id)
                if book is None:
                    raise BusinessRuleError("The requested book does not exist.", "BOOK_NOT_FOUND")

                member = session.get(Member, member_id)
                if member is None:
                    raise BusinessRuleError("Patron account not found.", "MEMBER_NOT_FOUND")
                role = normalize_role(getattr(self.audit, "current_role", None))
                if role in PATRON_ROLES:
                    enforce_patron_ownership(self.audit, member.user_id, "create_reservation")
                elif role is not None:
                    enforce_permission(self.audit, PERM_MANAGE_RESERVATIONS, "create_reservation")
                if member.status != "ACTIVE":
                    raise BusinessRuleError(f"{member.full_name} is {member.status}; only ACTIVE members can place holds.", "MEMBER_NOT_ACTIVE")

                repo = ReservationRepository(session)
                existing = repo.find_active_by_member_and_book(member_id, book_id)
                if existing:
                    raise BusinessRuleError(
                        f"An active reservation for '{book.title}' already exists with status: {existing.status}.",
                        "DUPLICATE_RESERVATION",
                    )

                res = repo.create(book_id, member_id, reservation_date)
                session.flush()

                AuditService.add_activity(
                    session,
                    "BOOK_RESERVED",
                    f"'{book.title}' reserved by {member.member_code} ({member.full_name})",
                    "Reservation",
                    book.book_code,
                )

                return {
                    "id": res.id,
                    "book_id": book.id,
                    "book_code": book.book_code,
                    "title": book.title,
                    "member_id": member.id,
                    "member_code": member.member_code,
                    "member_name": member.full_name,
                    "reservation_date": res.reservation_date,
                    "status": res.status,
                }
        except BusinessRuleError as exc:
            self._reject("Reservation", exc, exc.rule_code)
            raise

    def cancel_reservation(self, reservation_id: int, member_id: int | None = None) -> dict:
        """Cancel a pending or notified reservation."""
        try:
            with self.db.session_scope() as session:
                repo = ReservationRepository(session)
                res = repo.get(reservation_id)
                if res is None:
                    raise BusinessRuleError("Reservation record not found.", "RESERVATION_NOT_FOUND")
                role = normalize_role(getattr(self.audit, "current_role", None))
                if role in PATRON_ROLES:
                    enforce_patron_ownership(self.audit, res.member.user_id if res.member else None, "cancel_reservation")
                elif role is not None:
                    enforce_permission(self.audit, PERM_MANAGE_RESERVATIONS, "cancel_reservation")
                if member_id is not None and res.member_id != member_id:
                    raise BusinessRuleError("You are not authorized to cancel this reservation.", "UNAUTHORIZED_CANCELLATION")
                if res.status in ["FULFILLED", "CANCELLED"]:
                    raise BusinessRuleError(f"Cannot cancel a reservation that is already {res.status}.", "CANNOT_CANCEL")

                res.status = "CANCELLED"
                session.flush()
                AuditService.add_activity(
                    session,
                    "RESERVATION_CANCELLED",
                    f"Reservation #{res.id} for '{res.book.title}' was cancelled",
                    "Reservation",
                    res.book.book_code,
                )
                return {"id": res.id, "status": res.status}
        except BusinessRuleError as exc:
            self._reject("Reservation", exc, exc.rule_code)
            raise

    def notify_reservation(self, reservation_id: int) -> dict:
        """Notify a patron that their reserved book is ready for pick-up."""
        enforce_permission(self.audit, PERM_MANAGE_RESERVATIONS, "notify_reservation")
        try:
            with self.db.session_scope() as session:
                repo = ReservationRepository(session)
                res = repo.get(reservation_id)
                if res is None:
                    raise BusinessRuleError("Reservation record not found.", "RESERVATION_NOT_FOUND")
                if res.status != "PENDING":
                    raise BusinessRuleError(f"Only PENDING reservations can be notified (current: {res.status}).", "CANNOT_NOTIFY")

                res.status = "NOTIFIED"

                # Send in-app notification if member is linked to a user account
                if res.member.user_id:
                    notif = Notification(
                        user_id=res.member.user_id,
                        title="Reserved Book Ready for Pickup",
                        message=f"Your reserved book '{res.book.title}' is now available at the library desk.",
                        notification_type="RESERVATION",
                    )
                    session.add(notif)

                session.flush()
                AuditService.add_activity(
                    session,
                    "RESERVATION_NOTIFIED",
                    f"Patron {res.member.member_code} notified for book '{res.book.title}'",
                    "Reservation",
                    res.book.book_code,
                )
                return {"id": res.id, "status": res.status}
        except BusinessRuleError as exc:
            self._reject("Reservation", exc, exc.rule_code)
            raise

    def fulfill_reservation(self, reservation_id: int) -> dict:
        """Mark reservation as fulfilled when patron borrows the book."""
        enforce_permission(self.audit, PERM_MANAGE_RESERVATIONS, "fulfill_reservation")
        try:
            with self.db.session_scope() as session:
                repo = ReservationRepository(session)
                res = repo.get(reservation_id)
                if res is None:
                    raise BusinessRuleError("Reservation record not found.", "RESERVATION_NOT_FOUND")
                if res.status not in ["PENDING", "NOTIFIED"]:
                    raise BusinessRuleError(f"Cannot fulfill a reservation with status {res.status}.", "CANNOT_FULFILL")

                res.status = "FULFILLED"
                session.flush()
                AuditService.add_activity(
                    session,
                    "RESERVATION_FULFILLED",
                    f"Reservation #{res.id} for '{res.book.title}' fulfilled for {res.member.member_code}",
                    "Reservation",
                    res.book.book_code,
                )
                return {"id": res.id, "status": res.status}
        except BusinessRuleError as exc:
            self._reject("Reservation", exc, exc.rule_code)
            raise

    def list_reservations(self, status: str = "All", member_id: int | None = None) -> list[dict]:
        """List reservations, optionally scoped to a single patron."""
        with self.db.session_scope() as session:
            role = normalize_role(getattr(self.audit, "current_role", None))
            if role in PATRON_ROLES:
                if member_id is None:
                    enforce_patron_ownership(self.audit, None, "list_reservations")
                m = MemberRepository(session).get(member_id)
                enforce_patron_ownership(self.audit, m.user_id if m else None, "list_reservations")
            repo = ReservationRepository(session)
            if member_id is not None:
                return repo.list_for_member(member_id, status)
            return repo.list_all(status)

    def count_active_for_member(self, member_id: int) -> int:
        with self.db.session_scope() as session:
            return ReservationRepository(session).count_active_for_member(member_id)

