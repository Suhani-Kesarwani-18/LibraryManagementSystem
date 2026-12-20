"""Issue and return of physical copies.

An issue or return is ALL-OR-NOTHING: the transaction row, the copy's status and the
activity-log entry are saved in one database transaction. If any step fails, nothing
is saved. Database constraints back up the checks (one open loan per copy, due date
not before issue date).
"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy.exc import IntegrityError

from config import settings
from database.connection import Database
from models import IssueTransaction, Reservation
from repositories.book_repository import BookRepository
from repositories.member_repository import MemberRepository
from repositories.transaction_repository import TransactionRepository
from services.audit_service import AuditService
from services.permissions import (
    PATRON_ROLES,
    PERM_CIRCULATE,
    PERM_MANAGE_FINES,
    enforce_patron_ownership,
    enforce_permission,
    normalize_role,
)
from utils.fines import calculate_fine, calculate_overdue_days
from validators.errors import BusinessRuleError, ValidationError
from validators.transaction_validator import validate_issue_dates, validate_return_date


class CirculationService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    @staticmethod
    def due_date_for(issue_date: date, loan_days: int | None = None) -> date:
        return issue_date + timedelta(days=settings.LOAN_PERIOD_DAYS if loan_days is None else loan_days)

    def _reject(self, entity: str, error: Exception, rule_code: str) -> None:
        self.audit.record_quality_event("INVALID_OPERATION", entity, str(error), None, rule_code)
        if getattr(self.audit, "current_role", None) is not None:
            uid = getattr(self.audit, "current_user_id", None)
            self.audit.log_activity(
                f"{entity.upper()}_FAILED",
                f"{rule_code}: {error} (librarian_id={uid if uid is not None else 'N/A'})",
                entity_type=entity,
                entity_ref=rule_code,
                user_id=f"#{uid} ({self.audit.current_user})" if uid is not None else self.audit.current_user,
                result="FAILED",
            )

    # ---- issue -----------------------------------------------------------------
    def issue_book(self, copy_code: str, member_code: str, issue_date: date | None = None,
                   loan_days: int | None = None, today: date | None = None,
                   reservation_id: int | None = None) -> dict:
        enforce_permission(self.audit, PERM_CIRCULATE, "issue_book")
        today = today or date.today()
        issue_date = issue_date or today
        due_date = self.due_date_for(issue_date, loan_days)
        try:
            validate_issue_dates(issue_date, due_date, today)
        except ValidationError as exc:
            self.audit.record_validation_failure("Issue", exc.errors)
            raise
        try:
            with self.db.session_scope() as session:
                books, members, txns = BookRepository(session), MemberRepository(session), TransactionRepository(session)
                copy = books.get_copy_by_code(copy_code)
                if copy is None:
                    raise BusinessRuleError(f"Copy '{copy_code}' does not exist. Choose a copy from the list.", "COPY_NOT_FOUND")
                if getattr(copy.book, "book_status", "ACTIVE") != "ACTIVE":
                    raise BusinessRuleError(f"'{copy.book.title}' is archived and cannot be issued.", "BOOK_INACTIVE")
                member = members.get_by_code(member_code)
                if member is None:
                    raise BusinessRuleError(f"Member '{member_code}' does not exist. Register the member first.", "MEMBER_NOT_FOUND")
                if member.status != "ACTIVE":
                    raise BusinessRuleError(f"{member.full_name} is {member.status}; only ACTIVE members can borrow.", "MEMBER_NOT_ACTIVE")
                if copy.status != "AVAILABLE" or txns.open_for_copy(copy.id) is not None:
                    raise BusinessRuleError(f"Copy {copy.copy_code} is not available (status: {copy.status}).", "COPY_UNAVAILABLE")
                if txns.count_open_for_member(member.id) >= settings.MAX_ACTIVE_LOANS_PER_MEMBER:
                    raise BusinessRuleError(
                        f"{member.full_name} already holds {settings.MAX_ACTIVE_LOANS_PER_MEMBER} books, the maximum allowed.",
                        "LOAN_LIMIT_REACHED")
                librarian_id = self.audit.current_user_id
                txn = IssueTransaction(
                    copy_id=copy.id,
                    member_id=member.id,
                    issue_date=issue_date,
                    due_date=due_date,
                    issued_by_user_id=librarian_id,
                )
                session.add(txn)
                copy.status = "ISSUED"
                session.flush()

                fulfilled_res_id: int | None = None
                if reservation_id is not None:
                    res = session.get(Reservation, reservation_id)
                    if res is None:
                        raise BusinessRuleError("Selected reservation record was not found.", "RESERVATION_NOT_FOUND")
                    if res.member_id != member.id:
                        raise BusinessRuleError(
                            "Reservation belongs to a different patron and cannot be fulfilled for this issue.",
                            "RESERVATION_MEMBER_MISMATCH",
                        )
                    if res.book_id != copy.book_id:
                        raise BusinessRuleError(
                            "Reservation is for a different book title than the selected copy.",
                            "RESERVATION_BOOK_MISMATCH",
                        )
                    if res.status not in ("PENDING", "NOTIFIED"):
                        raise BusinessRuleError(
                            f"Reservation #{res.id} is already {res.status} and cannot be fulfilled twice.",
                            "RESERVATION_ALREADY_RESOLVED",
                        )
                    res.status = "FULFILLED"
                    fulfilled_res_id = res.id
                    session.flush()
                    AuditService.add_activity(
                        session,
                        "RESERVATION_FULFILLED",
                        f"Reservation #{res.id} for '{copy.book.title}' fulfilled via Issue Txn #{txn.id} for {member.member_code}",
                        "Reservation",
                        copy.book.book_code,
                        user_id=f"#{librarian_id} ({self.audit.current_user})" if librarian_id is not None else self.audit.current_user,
                    )

                title = copy.book.title
                AuditService.add_activity(
                    session,
                    "BOOK_ISSUED",
                    f"Txn #{txn.id}: '{title}' [{copy.book.book_code}/{copy.copy_code}] issued to "
                    f"{member.full_name} ({member.member_code}) "
                    f"by librarian_id={librarian_id if librarian_id is not None else 'system'}",
                    "Issue",
                    copy.copy_code,
                    user_id=f"#{librarian_id} ({self.audit.current_user})" if librarian_id is not None else self.audit.current_user,
                )
                return {
                    "transaction_id": txn.id,
                    "copy_code": copy.copy_code,
                    "title": title,
                    "member_code": member.member_code,
                    "member_name": member.full_name,
                    "issue_date": issue_date,
                    "due_date": due_date,
                    "issued_by_user_id": librarian_id,
                    "fulfilled_reservation_id": fulfilled_res_id,
                }
        except BusinessRuleError as exc:
            self._reject("Issue", exc, exc.rule_code)
            raise
        except IntegrityError as exc:
            self.audit.record_quality_event("INTEGRITY_VIOLATION", "Issue", str(exc.orig), None, "DUPLICATE_ACTIVE_LOAN")
            raise BusinessRuleError("This copy already has an active loan.", "DUPLICATE_ACTIVE_LOAN") from exc

    # ---- return ----------------------------------------------------------------
    def preview_return(self, copy_code: str, return_date: date | None = None) -> dict:
        """Read-only: overdue days and fine if the copy were returned on ``return_date``."""
        enforce_permission(self.audit, PERM_CIRCULATE, "preview_return")
        return_date = return_date or date.today()
        with self.db.session_scope() as session:
            copy = BookRepository(session).get_copy_by_code(copy_code)
            txn = TransactionRepository(session).open_for_copy(copy.id) if copy else None
            if copy is None or txn is None:
                raise BusinessRuleError(f"Copy '{copy_code}' is not currently issued.", "NOT_ISSUED")
            overdue = calculate_overdue_days(txn.due_date, return_date)
            return {"copy_code": copy.copy_code, "title": copy.book.title, "member_code": txn.member.member_code,
                    "member_name": txn.member.full_name, "issue_date": txn.issue_date, "due_date": txn.due_date,
                    "overdue_days": overdue, "fine": calculate_fine(overdue)}

    def return_book(self, copy_code: str, return_date: date | None = None, today: date | None = None,
                    condition: str = "Good") -> dict:
        enforce_permission(self.audit, PERM_CIRCULATE, "return_book")
        today = today or date.today()
        return_date = return_date or today
        norm_cond = (condition or "Good").strip().title()
        if norm_cond not in ("Good", "Damaged", "Lost"):
            raise ValidationError({"condition": "Return condition must be Good, Damaged, or Lost."})
        try:
            with self.db.session_scope() as session:
                books, txns = BookRepository(session), TransactionRepository(session)
                copy = books.get_copy_by_code(copy_code)
                if copy is None:
                    raise BusinessRuleError(f"Copy '{copy_code}' does not exist.", "COPY_NOT_FOUND")
                txn = txns.open_for_copy(copy.id)
                if txn is None:
                    raise BusinessRuleError(f"Copy {copy.copy_code} is not issued, so it cannot be returned.", "NOT_ISSUED")
                try:
                    validate_return_date(txn.issue_date, return_date, today)
                except ValidationError as exc:
                    self.audit.record_validation_failure("Return", exc.errors)
                    raise
                overdue = calculate_overdue_days(txn.due_date, return_date)
                fine = calculate_fine(overdue)
                librarian_id = self.audit.current_user_id
                txn.returned_date, txn.fine_amount = return_date, fine
                txn.returned_by_user_id = librarian_id
                txn.return_condition = norm_cond
                txn.fine_status = "UNPAID" if fine > 0 else "PAID"
                if norm_cond == "Good":
                    copy.status = "AVAILABLE"
                    copy.condition = "Good"
                elif norm_cond == "Damaged":
                    copy.status = "WITHDRAWN"
                    copy.condition = "Poor"
                else:  # Lost
                    copy.status = "LOST"
                    copy.condition = "Poor"
                session.flush()
                title, member = copy.book.title, txn.member
                AuditService.add_activity(
                    session,
                    "BOOK_RETURNED",
                    f"Txn #{txn.id}: '{title}' [{copy.book.book_code}/{copy.copy_code}] returned by "
                    f"{member.full_name} ({member.member_code}) in {norm_cond} condition "
                    f"via user_id={librarian_id if librarian_id is not None else 'system'}; "
                    f"overdue {overdue} day(s), fine {fine}",
                    "Return",
                    copy.copy_code,
                    user_id=f"#{librarian_id} ({self.audit.current_user})" if librarian_id is not None else self.audit.current_user,
                )
                return {
                    "transaction_id": txn.id,
                    "copy_code": copy.copy_code,
                    "title": title,
                    "member_code": member.member_code,
                    "member_name": member.full_name,
                    "issue_date": txn.issue_date,
                    "due_date": txn.due_date,
                    "returned_date": return_date,
                    "overdue_days": overdue,
                    "fine": fine,
                    "condition": norm_cond,
                    "copy_status": copy.status,
                    "returned_by_user_id": librarian_id,
                }
        except BusinessRuleError as exc:
            self._reject("Return", exc, exc.rule_code)
            raise

    # ---- fines management ------------------------------------------------------
    def pay_fine(self, transaction_id: int, payment_date: date | None = None) -> dict:
        """Mark an unpaid fine as paid and record the transaction."""
        enforce_permission(self.audit, PERM_MANAGE_FINES, "pay_fine")
        payment_date = payment_date or date.today()
        try:
            with self.db.session_scope() as session:
                txn = session.get(IssueTransaction, transaction_id)
                if txn is None:
                    raise BusinessRuleError("Transaction record not found.", "TXN_NOT_FOUND")
                if float(txn.fine_amount or 0) <= 0:
                    raise BusinessRuleError("This transaction does not have an outstanding fine.", "NO_FINE")
                if txn.fine_status == "PAID":
                    raise BusinessRuleError("This fine has already been paid.", "FINE_ALREADY_PAID")
                if txn.fine_status == "WAIVED":
                    raise BusinessRuleError("This fine was already waived.", "FINE_WAIVED")

                txn.fine_status = "PAID"
                txn.paid_date = payment_date
                session.flush()
                AuditService.add_activity(
                    session,
                    "FINE_PAID",
                    f"Fine of ₹{txn.fine_amount:.2f} collected for transaction #{txn.id} ({txn.member.member_code})",
                    "Fine",
                    txn.member.member_code,
                )
                return {
                    "transaction_id": txn.id,
                    "member_code": txn.member.member_code,
                    "fine_amount": float(txn.fine_amount),
                    "fine_status": txn.fine_status,
                    "paid_date": txn.paid_date,
                }
        except BusinessRuleError as exc:
            self._reject("Fine", exc, exc.rule_code)
            raise

    def waive_fine(self, transaction_id: int, reason: str = "Administrative waiver") -> dict:
        """Waive a fine with an auditable justification reason."""
        enforce_permission(self.audit, PERM_MANAGE_FINES, "waive_fine")
        try:
            with self.db.session_scope() as session:
                txn = session.get(IssueTransaction, transaction_id)
                if txn is None:
                    raise BusinessRuleError("Transaction record not found.", "TXN_NOT_FOUND")
                if float(txn.fine_amount or 0) <= 0:
                    raise BusinessRuleError("This transaction does not have an outstanding fine.", "NO_FINE")
                if txn.fine_status == "PAID":
                    raise BusinessRuleError("Paid fines cannot be waived.", "FINE_ALREADY_PAID")
                if txn.fine_status == "WAIVED":
                    raise BusinessRuleError("This fine was already waived.", "FINE_ALREADY_WAIVED")

                txn.fine_status = "WAIVED"
                session.flush()
                AuditService.add_activity(
                    session,
                    "FINE_WAIVED",
                    f"Fine of ₹{txn.fine_amount:.2f} waived for {txn.member.member_code}. Reason: {reason}",
                    "Fine",
                    txn.member.member_code,
                )
                return {
                    "transaction_id": txn.id,
                    "member_code": txn.member.member_code,
                    "fine_amount": float(txn.fine_amount),
                    "fine_status": txn.fine_status,
                    "reason": reason,
                }
        except BusinessRuleError as exc:
            self._reject("Fine", exc, exc.rule_code)
            raise

    def list_fines(self, status_filter: str = "All", member_id: int | None = None, today: date | None = None) -> list[dict]:
        """List transactions that have fines or accrued overdue fees."""
        today = today or date.today()
        with self.db.session_scope() as session:
            role = normalize_role(getattr(self.audit, "current_role", None))
            if role in PATRON_ROLES:
                if member_id is None:
                    enforce_patron_ownership(self.audit, None, "list_fines")
                m = MemberRepository(session).get(member_id)
                enforce_patron_ownership(self.audit, m.user_id if m else None, "list_fines")
            rows = TransactionRepository(session).rows(today, member_id=member_id, limit=2000)
            fines = []
            for r in rows:
                fine_val = float(r.get("fine") or 0)
                if fine_val <= 0 and r.get("fine_status") != "WAIVED":
                    continue
                f_status = r.get("fine_status") or ("UNPAID" if fine_val > 0 else "PAID")
                if status_filter != "All" and f_status.upper() != status_filter.upper():
                    continue
                fines.append(r)
            return fines

    # ---- lists -----------------------------------------------------------------
    def active_loans(self, today: date | None = None) -> list[dict]:
        with self.db.session_scope() as session:
            return TransactionRepository(session).rows(today or date.today(), open_only=True)

    def overdue_loans(self, today: date | None = None) -> list[dict]:
        with self.db.session_scope() as session:
            return TransactionRepository(session).rows(today or date.today(), overdue_only=True)

    def history(self, today: date | None = None, status_filter: str = "All", fine_filter: str = "All", limit: int = 1000) -> list[dict]:
        with self.db.session_scope() as session:
            return TransactionRepository(session).rows(
                today or date.today(),
                status_filter=status_filter,
                fine_filter=fine_filter,
                limit=limit,
            )

    def issued_copy_labels(self, prefix: str, limit: int = 10) -> list[str]:
        """'BK-00001-C01 - Title (MEM-00002)' for copies currently out (return screen auto-complete)."""
        p = (prefix or "").strip().lower()
        labels = [f"{r['copy_code']} - {r['title']} ({r['member_code']})" for r in self.active_loans()]
        return [x for x in labels if p in x.lower()][:limit]
