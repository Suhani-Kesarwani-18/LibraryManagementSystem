"""Data-quality monitoring: runs the rules on the data that EXISTS and summarises prevented attempts."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import select

from analytics.quality_metrics import QualityIssue, QualityReport, build_report
from config import settings
from database.connection import Database
from models import ActivityLog, Book, BookCopy, BookSupply, IssueTransaction, Member, QualitySnapshot, User
from repositories.log_repository import LogRepository
from services.audit_service import AuditService
from services.permissions import PERM_MANAGE_QUALITY, enforce_permission
from utils.text import normalize_for_match
from validators import rules
from validators.errors import FieldError
from validators.isbn import is_valid_isbn13


def _passes(func, *args) -> bool:
    try:
        func(*args)
        return True
    except FieldError:
        return False


class QualityService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    # ---- rules on existing data ----------------------------------------------
    def run_checks(self, today: date | None = None) -> QualityReport:
        today = today or date.today()
        issues: list[QualityIssue] = []
        with self.db.session_scope() as session:
            books = list(session.scalars(select(Book)))
            members = list(session.scalars(select(Member)))
            copies = list(session.scalars(select(BookCopy)))
            txns = list(session.scalars(select(IssueTransaction)))
            copy_count = defaultdict(int)
            for c in copies:
                copy_count[c.book_id] += 1
            open_copy_ids = {t.copy_id for t in txns if t.returned_date is None}
            copy_code = {c.id: c.copy_code for c in copies}

            groups: dict[tuple, list[Book]] = defaultdict(list)
            for b in books:
                groups[(b.title_norm, b.author_norm, normalize_for_match(b.edition))].append(b)

            def flag(kind: str, ref: str, rule: str, msg: str) -> None:
                issues.append(QualityIssue(kind, ref, rule, msg))

            for b in books:
                if not b.title.strip() or not b.author.strip():
                    flag("Book", b.book_code, "BOOK_REQUIRED_MISSING", "Title or author is blank")
                if b.isbn and not is_valid_isbn13(b.isbn):
                    flag("Book", b.book_code, "BOOK_ISBN_INVALID", f"ISBN {b.isbn} has a wrong check digit")
                if b.category not in settings.BOOK_CATEGORIES:
                    flag("Book", b.book_code, "BOOK_CATEGORY_INVALID", f"Category '{b.category}' is not allowed")
                if b.publication_year is not None and not _passes(rules.publication_year, b.publication_year, today):
                    flag("Book", b.book_code, "BOOK_YEAR_INVALID", f"Year {b.publication_year} is out of range")
                if copy_count[b.id] == 0:
                    flag("Book", b.book_code, "BOOK_NO_COPIES", "No physical copy is registered")
                if len(groups[(b.title_norm, b.author_norm, normalize_for_match(b.edition))]) > 1:
                    flag("Book", b.book_code, "BOOK_POSSIBLE_DUPLICATE", "Same title, author and edition as another book")

            for m in members:
                if not _passes(rules.member_code, m.member_code):
                    flag("Member", m.member_code, "MEMBER_CODE_INVALID", "Member ID format is wrong")
                if not _passes(rules.person_name, m.full_name):
                    flag("Member", m.member_code, "MEMBER_NAME_INVALID", f"Name '{m.full_name}' is invalid")
                if not _passes(rules.email_address, m.email):
                    flag("Member", m.member_code, "MEMBER_EMAIL_INVALID", f"Email '{m.email}' is invalid")
                if not _passes(rules.phone_number, m.phone):
                    flag("Member", m.member_code, "MEMBER_PHONE_INVALID", f"Phone '{m.phone}' is invalid")
                if m.member_type not in settings.MEMBER_TYPES or m.status not in settings.MEMBERSHIP_STATUSES:
                    flag("Member", m.member_code, "MEMBER_TYPE_INVALID", "Member type or status is not allowed")

            open_by_member: dict[int, int] = defaultdict(int)
            for t in txns:
                if t.returned_date is None:
                    open_by_member[t.member_id] += 1
            for m in members:
                if open_by_member[m.id] > settings.MAX_ACTIVE_LOANS_PER_MEMBER:
                    flag(
                        "Member",
                        m.member_code,
                        "MEMBER_BORROW_LIMIT_EXCEEDED",
                        f"Holds {open_by_member[m.id]} open loans (max {settings.MAX_ACTIVE_LOANS_PER_MEMBER})",
                    )

            for c in copies:
                has_open = c.id in open_copy_ids
                if (c.status == "ISSUED") != has_open:
                    flag("Copy", c.copy_code, "COPY_AVAILABILITY_MISMATCH",
                         f"Status is {c.status} but open loan exists = {has_open}")

            for t in txns:
                ref = f"TXN-{t.id}"
                if t.due_date < t.issue_date or (t.returned_date and t.returned_date < t.issue_date) \
                        or t.issue_date > today:
                    flag("Transaction", ref, "TXN_DATE_INVALID", f"Dates are inconsistent for {copy_code.get(t.copy_id)}")
                if t.fine_amount < 0 or (t.returned_date is None and t.fine_amount != 0):
                    flag("Transaction", ref, "TXN_FINE_INCONSISTENT", "Fine amount does not match transaction state")

            checked = {"Book": len(books), "Member": len(members), "Copy": len(copies), "Transaction": len(txns)}
        return build_report(checked, issues)

    # ---- prevented attempts ------------------------------------------------------
    def prevented_summary(self) -> dict:
        with self.db.session_scope() as session:
            repo = LogRepository(session)
            by_type = repo.quality_event_counts()
            by_entity = repo.quality_event_counts_by_entity()
        return {
            "by_type": by_type, "by_entity": by_entity, "total": sum(by_type.values()),
            "duplicates_prevented": by_type.get("DUPLICATE_PREVENTED", 0),
            "validation_failures": by_type.get("VALIDATION_FAILURE", 0),
            "invalid_operations": by_type.get("INVALID_OPERATION", 0),
            "integrity_violations": by_type.get("INTEGRITY_VIOLATION", 0),
        }

    # ---- snapshots / trend --------------------------------------------------------
    def save_snapshot(self, report: QualityReport | None = None, is_demo: bool = False,
                      taken_at: datetime | None = None) -> dict:
        enforce_permission(self.audit, PERM_MANAGE_QUALITY, "save_quality_snapshot")
        report = report or self.run_checks()
        breakdown = {"checked_by_entity": report.checked_by_entity, "issues_by_type": report.issues_by_type}
        with self.db.session_scope() as session:
            snap = QualitySnapshot(total_checked=report.total_checked, records_passed=report.records_passed,
                                   records_with_issues=report.records_with_issues, pass_rate=report.pass_rate,
                                   breakdown_json=json.dumps(breakdown), is_demo=is_demo)
            if taken_at:
                snap.taken_at = taken_at
            session.add(snap)
            session.flush()
            AuditService.add_activity(session, "QUALITY_SNAPSHOT",
                                      f"Quality snapshot saved ({'DEMO' if is_demo else 'measured'})", "Quality")
            return {"id": snap.id, "pass_rate": snap.pass_rate, "is_demo": is_demo}

    def snapshot_history(self) -> list[dict]:
        with self.db.session_scope() as session:
            return [{"taken_at": s.taken_at, "total_checked": s.total_checked, "records_passed": s.records_passed,
                     "records_with_issues": s.records_with_issues, "pass_rate": s.pass_rate, "is_demo": s.is_demo}
                    for s in LogRepository(session).snapshots()]

    def add_demo_history(self) -> int:
        """Insert clearly labelled SAMPLE snapshots so the trend chart can be demonstrated.

        These numbers are invented for demonstration only (is_demo = True) and are shown
        as DEMO on screen. They are never evidence of real improvement.
        """
        enforce_permission(self.audit, PERM_MANAGE_QUALITY, "add_demo_quality_history")
        sample = [(120, 99), (126, 108), (131, 120), (138, 132)]
        start = datetime.now().replace(microsecond=0) - timedelta(weeks=len(sample))
        for i, (total, passed) in enumerate(sample):
            report = build_report({"Sample": total}, [QualityIssue("Sample", f"S{n}", "DEMO", "demo")
                                                      for n in range(total - passed)])
            self.save_snapshot(report, is_demo=True, taken_at=start + timedelta(weeks=i))
        return len(sample)

    def catalog_quality_audit(self, today: date | None = None) -> dict:
        """Detailed Catalog Manager TQM audit: duplicates, incomplete records, invalid ISBNs, mismatches, unverified supplies."""
        today = today or date.today()
        report = self.run_checks(today)
        incomplete_rows: list[dict] = []
        pending_supplies: list[dict] = []

        with self.db.session_scope() as session:
            books = list(session.scalars(select(Book).order_by(Book.book_code)))
            for b in books:
                missing: list[str] = []
                if not b.isbn:
                    missing.append("ISBN")
                if not (b.publisher or "").strip():
                    missing.append("Publisher")
                if not b.publication_year:
                    missing.append("Publication Year")
                if not (b.shelf_location or "").strip():
                    missing.append("Shelf Location")
                if not (getattr(b, "rack_number", None) or "").strip():
                    missing.append("Rack Number")
                if missing:
                    incomplete_rows.append({
                        "entity": "Book",
                        "ref": b.book_code,
                        "title": b.title,
                        "rule": "INCOMPLETE_BOOK_METADATA",
                        "problem": f"Missing: {', '.join(missing)}",
                    })

            drafts = list(session.scalars(select(BookSupply).where(BookSupply.status == "DRAFT").order_by(BookSupply.date_received.desc())))
            for d in drafts:
                pending_supplies.append({
                    "entity": "BookSupply",
                    "ref": d.supply_code,
                    "title": f"Invoice {d.invoice_number}",
                    "rule": "PENDING_SUPPLY_VERIFICATION",
                    "problem": f"Received {d.date_received:%d-%b-%Y}; awaiting Catalog Manager verification",
                })

        duplicate_issues = [i for i in report.issues if i.rule_code == "BOOK_POSSIBLE_DUPLICATE"]
        isbn_issues = [i for i in report.issues if i.rule_code == "BOOK_ISBN_INVALID"]
        mismatch_issues = [i for i in report.issues if i.rule_code in ("COPY_AVAILABILITY_MISMATCH", "BOOK_NO_COPIES")]

        all_items: list[dict] = []
        for i in report.issues:
            if i.entity_type in ("Book", "Copy"):
                all_items.append({
                    "entity": i.entity_type,
                    "ref": i.entity_ref,
                    "title": i.entity_ref,
                    "rule": i.rule_code,
                    "problem": i.message,
                })
        all_items.extend(incomplete_rows)
        all_items.extend(pending_supplies)

        return {
            "duplicate_count": len(duplicate_issues),
            "incomplete_count": len(incomplete_rows),
            "invalid_isbn_count": len(isbn_issues),
            "mismatch_count": len(mismatch_issues),
            "pending_supply_count": len(pending_supplies),
            "total_requiring_attention": len(all_items),
            "items": all_items,
            "pass_rate": report.pass_rate,
        }

    def audit_logs_with_roles(self, limit: int = 200) -> list[dict]:
        """Read-only audit log view enriched with stakeholder role names (never exposes secrets)."""
        with self.db.session_scope() as session:
            users_by_name = {u.username: u.role for u in session.scalars(select(User))}
            logs = session.scalars(
                select(ActivityLog).order_by(ActivityLog.id.desc()).limit(limit)
            ).all()
            out = []
            for lg in logs:
                raw_actor = lg.user_id or "System"
                actor_key = raw_actor.split("(", 1)[1].rstrip(")") if "(" in raw_actor and raw_actor.endswith(")") else raw_actor
                out.append({
                    "id": lg.id,
                    "username": raw_actor,
                    "role": users_by_name.get(actor_key, "System"),
                    "event_type": lg.event_type,
                    "entity_type": lg.entity_type or "",
                    "entity_ref": lg.entity_ref or "—",
                    "description": lg.description,
                    "result": getattr(lg, "result", "SUCCESS") or "SUCCESS",
                    "created_at": lg.timestamp.strftime("%d-%b-%Y %H:%M") if lg.timestamp else "",
                })
            return out
