"""Business logic for library members."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy.exc import IntegrityError

from database.connection import Database
from models import Member
from repositories.member_repository import MemberRepository
from repositories.transaction_repository import TransactionRepository
from services.audit_service import AuditService
from services.permissions import (
    PERM_DELETE_MEMBERS,
    PERM_MANAGE_MEMBERS,
    enforce_patron_ownership,
    enforce_permission,
)
from services.serializers import member_to_dict
from utils.text import normalize_for_match
from validators import rules
from validators.errors import BusinessRuleError, DuplicateError, FieldError, ValidationError
from validators.member_validator import MemberData, validate_member_input


@dataclass
class MemberDuplicateCandidate:
    member: dict
    reason: str


class MemberService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    def _clean(self, **fields) -> MemberData:
        try:
            return validate_member_input(**fields)
        except ValidationError as exc:
            self.audit.record_validation_failure("Member", exc.errors)
            raise

    def next_member_code(self) -> str:
        with self.db.session_scope() as session:
            return MemberRepository(session).next_code()

    # ---- search before add -----------------------------------------------------
    def find_duplicates(self, member_code: str | None = None, email: str | None = None,
                        phone: str | None = None, full_name: str | None = None) -> list[MemberDuplicateCandidate]:
        """Never raises: shows possible matches before a member is registered."""
        by_id: dict[int, MemberDuplicateCandidate] = {}

        def add(member: Member | None, reason: str) -> None:
            """One candidate per member; all reasons why it matches are combined."""
            if member is None:
                return
            if member.id in by_id:
                by_id[member.id].reason += f", {reason.lower()}"
            else:
                by_id[member.id] = MemberDuplicateCandidate(member_to_dict(member), reason)

        with self.db.session_scope() as session:
            repo = MemberRepository(session)
            if member_code and member_code.strip():
                add(repo.get_by_code(member_code), "Same member ID")
            if email and email.strip():
                add(repo.get_by_email(email), "Same email")
            if phone and phone.strip():
                try:
                    add(repo.get_by_phone(rules.phone_number(phone)), "Same phone number")
                except FieldError:
                    pass
            if full_name and normalize_for_match(full_name):
                for member in repo.find_same_name(full_name):
                    add(member, "Same name")
        return list(by_id.values())

    # ---- create ----------------------------------------------------------------
    def register_member(self, member_code: str | None, full_name: str | None, email: str | None,
                        phone: str | None, member_type: str | None, status: str | None = "ACTIVE",
                        confirmed_not_duplicate: bool = False) -> dict:
        enforce_permission(self.audit, PERM_MANAGE_MEMBERS, "register_member")
        if not member_code or not str(member_code).strip():
            member_code = self.next_member_code()
        data = self._clean(member_code=member_code, full_name=full_name, email=email, phone=phone,
                           member_type=member_type, status=status)
        try:
            with self.db.session_scope() as session:
                repo = MemberRepository(session)
                for existing, label in ((repo.get_by_code(data.member_code), "member ID"),
                                        (repo.get_by_email(data.email), "email address"),
                                        (repo.get_by_phone(data.phone), "phone number")):
                    if existing:
                        raise DuplicateError(
                            f"This {label} is already registered to {existing.member_code} ({existing.full_name}).",
                            label, [member_to_dict(existing)])
                same_name = repo.find_same_name(data.full_name)
                if same_name and not confirmed_not_duplicate:
                    raise DuplicateError(
                        "A member with the same name already exists. Please review; confirm only if this is a "
                        "different person.", "full_name", [member_to_dict(m) for m in same_name])
                member = Member(member_code=data.member_code, full_name=data.full_name,
                                name_norm=normalize_for_match(data.full_name), email=data.email, phone=data.phone,
                                member_type=data.member_type, status=data.status, joined_date=date.today())
                session.add(member)
                session.flush()
                AuditService.add_activity(session, "MEMBER_REGISTERED", f"Member '{member.full_name}' registered",
                                          "Member", member.member_code)
                return member_to_dict(member)
        except DuplicateError as exc:
            self.audit.record_quality_event("DUPLICATE_PREVENTED", "Member", str(exc), exc.field, "DUPLICATE_MEMBER")
            raise
        except IntegrityError as exc:
            self.audit.record_quality_event("INTEGRITY_VIOLATION", "Member", str(exc.orig), None, "DB_CONSTRAINT")
            raise DuplicateError("The database rejected this member because it would create a duplicate record.") from exc

    # ---- read ----------------------------------------------------------------
    def get_member(self, member_id: int) -> dict | None:
        with self.db.session_scope() as session:
            member = MemberRepository(session).get(member_id)
            return member_to_dict(member) if member else None

    def get_by_code(self, member_code: str) -> dict | None:
        with self.db.session_scope() as session:
            member = MemberRepository(session).get_by_code(member_code)
            return member_to_dict(member) if member else None

    def get_by_user_id(self, user_id: int) -> dict | None:
        with self.db.session_scope() as session:
            member = MemberRepository(session).get_by_user_id(user_id)
            return member_to_dict(member) if member else None

    # ---- update ----------------------------------------------------------------
    def update_member(self, member_id: int, full_name: str | None, email: str | None, phone: str | None,
                      member_type: str | None, status: str | None) -> dict:
        """The member ID never changes (it is the identifier); other fields may."""
        enforce_permission(self.audit, PERM_MANAGE_MEMBERS, "update_member")
        with self.db.session_scope() as session:
            current = MemberRepository(session).get(member_id)
            code = current.member_code if current else None
        if code is None:
            error = BusinessRuleError("This member no longer exists. Refresh the list.", "MEMBER_NOT_FOUND")
            self.audit.record_quality_event("INVALID_OPERATION", "Member", str(error), None, error.rule_code)
            raise error
        data = self._clean(member_code=code, full_name=full_name, email=email, phone=phone,
                           member_type=member_type, status=status)
        try:
            with self.db.session_scope() as session:
                repo = MemberRepository(session)
                member = repo.get(member_id)
                for other, label in ((repo.get_by_email(data.email), "email address"),
                                     (repo.get_by_phone(data.phone), "phone number")):
                    if other and other.id != member.id:
                        raise DuplicateError(
                            f"This {label} already belongs to {other.member_code} ({other.full_name}).", label,
                            [member_to_dict(other)])
                if data.status != "ACTIVE" and member.status == "ACTIVE" and \
                        TransactionRepository(session).count_open_for_member(member.id) > 0:
                    raise BusinessRuleError(
                        "This member still has books issued. Return them before deactivating or suspending.",
                        "MEMBER_HAS_OPEN_LOANS")
                member.full_name, member.name_norm = data.full_name, normalize_for_match(data.full_name)
                member.email, member.phone = data.email, data.phone
                member.member_type, member.status = data.member_type, data.status
                session.flush()
                AuditService.add_activity(session, "MEMBER_UPDATED", f"Member '{member.full_name}' updated",
                                          "Member", member.member_code)
                return member_to_dict(member)
        except DuplicateError as exc:
            self.audit.record_quality_event("DUPLICATE_PREVENTED", "Member", str(exc), exc.field, "DUPLICATE_MEMBER")
            raise
        except BusinessRuleError as exc:
            self.audit.record_quality_event("INVALID_OPERATION", "Member", str(exc), None, exc.rule_code)
            raise
        except IntegrityError as exc:
            self.audit.record_quality_event("INTEGRITY_VIOLATION", "Member", str(exc.orig), None, "DB_CONSTRAINT")
            raise DuplicateError("The database rejected this change because it would create a duplicate.") from exc

    def deactivate_member(self, member_id: int) -> dict:
        """Deactivate a member: keeps their issue history intact."""
        enforce_permission(self.audit, PERM_MANAGE_MEMBERS, "deactivate_member")
        try:
            with self.db.session_scope() as session:
                repo = MemberRepository(session)
                member = repo.get(member_id)
                if member is None:
                    raise BusinessRuleError("This member no longer exists. Refresh the list.", "MEMBER_NOT_FOUND")
                if TransactionRepository(session).count_open_for_member(member.id) > 0:
                    raise BusinessRuleError(
                        "This member still has books issued. Return them before deactivating.", "MEMBER_HAS_OPEN_LOANS")
                member.status = "INACTIVE"
                session.flush()
                AuditService.add_activity(session, "MEMBER_DEACTIVATED", f"Member '{member.full_name}' deactivated",
                                          "Member", member.member_code)
                return member_to_dict(member)
        except BusinessRuleError as exc:
            self.audit.record_quality_event("INVALID_OPERATION", "Member", str(exc), None, exc.rule_code)
            raise

    def activate_member(self, member_id: int) -> dict:
        """Activate a suspended or inactive member."""
        enforce_permission(self.audit, PERM_MANAGE_MEMBERS, "activate_member")
        try:
            with self.db.session_scope() as session:
                repo = MemberRepository(session)
                member = repo.get(member_id)
                if member is None:
                    raise BusinessRuleError("This member no longer exists. Refresh the list.", "MEMBER_NOT_FOUND")
                member.status = "ACTIVE"
                session.flush()
                AuditService.add_activity(session, "MEMBER_ACTIVATED", f"Member '{member.full_name}' activated",
                                          "Member", member.member_code)
                return member_to_dict(member)
        except BusinessRuleError as exc:
            self.audit.record_quality_event("INVALID_OPERATION", "Member", str(exc), None, exc.rule_code)
            raise

    def get_member_loans(self, member_id: int, today: date | None = None) -> list[dict]:
        """Return all loan transactions for this member (newest first)."""
        with self.db.session_scope() as session:
            member = MemberRepository(session).get(member_id)
            if member is not None:
                enforce_patron_ownership(self.audit, member.user_id, "get_member_loans")
            return TransactionRepository(session).for_member(member_id, today)

    def get_member_summary(self, member_id: int, today: date | None = None) -> dict:
        """Compute aggregated statistics for a member (loans, fines, status)."""
        with self.db.session_scope() as session:
            member = MemberRepository(session).get(member_id)
            if member is None:
                raise BusinessRuleError("This member no longer exists.", "MEMBER_NOT_FOUND")
            enforce_patron_ownership(self.audit, member.user_id, "get_member_summary")
            member_data = member_to_dict(member)
            loans = TransactionRepository(session).for_member(member_id, today)

        total_loans = len(loans)
        active_loans = sum(1 for l in loans if l["returned_date"] is None)
        overdue_loans = sum(1 for l in loans if l["status"] == "Overdue")
        total_fines = sum(float(l["fine"] or 0) for l in loans)
        unpaid_fines = sum(
            float(l["fine"] or 0) for l in loans
            if (l.get("fine_status") == "UNPAID" and float(l["fine"] or 0) > 0)
        )
        paid_fines = sum(
            float(l["fine"] or 0) for l in loans
            if l.get("fine_status") == "PAID"
        )
        return {
            "member": member_data,
            "total_loans": total_loans,
            "active_loans": active_loans,
            "overdue_loans": overdue_loans,
            "total_fines": total_fines,
            "unpaid_fines": unpaid_fines,
            "paid_fines": paid_fines,
            "loans": loans,
        }

    def update_own_phone(self, user_id: int, new_phone: str) -> dict:
        """Allow a patron (Student/Faculty/Staff/Guest) to update only their own phone number."""
        enforce_patron_ownership(self.audit, user_id, "update_own_phone")
        try:
            cleaned = rules.phone_number(new_phone)
        except FieldError as exc:
            raise ValidationError({"phone": str(exc)}) from exc
        with self.db.session_scope() as session:
            repo = MemberRepository(session)
            member = repo.get_by_user_id(user_id)
            if member is None:
                raise BusinessRuleError("Patron profile not found.", "MEMBER_NOT_FOUND")
            other = repo.get_by_phone(cleaned)
            if other and other.id != member.id:
                raise DuplicateError(f"Phone '{cleaned}' is already registered to another member.", "phone")
            member.phone = cleaned
            session.flush()
            AuditService.add_activity(
                session, "MEMBER_SELF_UPDATED", f"Patron {member.member_code} updated contact phone",
                "Member", member.member_code,
            )
            return member_to_dict(member)

    def delete_member(self, member_id: int) -> str:
        """Permanently delete a member record only if they have NO loan history."""
        enforce_permission(self.audit, PERM_DELETE_MEMBERS, "delete_member")
        try:
            with self.db.session_scope() as session:
                repo = MemberRepository(session)
                member = repo.get(member_id)
                if member is None:
                    raise BusinessRuleError("This member no longer exists. Refresh the list.", "MEMBER_NOT_FOUND")
                if TransactionRepository(session).count_for_member(member.id) > 0:
                    raise BusinessRuleError(
                        f"'{member.full_name}' cannot be deleted because they have loan history. "
                        "History must be preserved for audit compliance. Deactivate the member instead.",
                        "MEMBER_HAS_HISTORY")
                code, name = member.member_code, member.full_name
                session.delete(member)
                session.flush()
                AuditService.add_activity(session, "MEMBER_DELETED", f"Member '{name}' ({code}) deleted", "Member", code)
                return code
        except BusinessRuleError as exc:
            self.audit.record_quality_event("INVALID_OPERATION", "Member", str(exc), None, exc.rule_code)
            raise
