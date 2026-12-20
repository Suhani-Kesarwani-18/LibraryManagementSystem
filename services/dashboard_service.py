"""Collects real statistics for every stakeholder dashboard directly from SQLite (nothing hard-coded)."""
from __future__ import annotations

import logging
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select

from config import settings
from database.connection import Database
from models import (
    ActivityLog,
    Book,
    BookCopy,
    BookSupply,
    BookSupplyItem,
    IssueTransaction,
    Member,
    QualityEvent,
    QualitySnapshot,
    Reservation,
    User,
)
from services.audit_service import AuditService
from services.circulation_service import CirculationService
from services.quality_service import QualityService

logger = logging.getLogger(__name__)

ACADEMIC_CATEGORIES = frozenset({
    "Computer Science", "Engineering", "Mathematics", "Science", "Management", "Reference",
})


class DashboardService:
    def __init__(self, db: Database, audit: AuditService, circulation: CirculationService, quality: QualityService):
        self.db = db
        self.audit = audit
        self.circulation = circulation
        self.quality = quality

    def stats(self, today: date | None = None) -> dict:
        today = today or date.today()
        with self.db.session_scope() as session:
            titles = int(session.scalar(select(func.count(Book.id))) or 0)
            copies = int(session.scalar(select(func.count(BookCopy.id))) or 0)
            status_rows = session.execute(select(BookCopy.status, func.count(BookCopy.id)).group_by(BookCopy.status)).all()
            members = int(session.scalar(select(func.count(Member.id))) or 0)
            active_members = int(session.scalar(select(func.count(Member.id)).where(Member.status == "ACTIVE")) or 0)
            total_users = int(session.scalar(select(func.count(User.id))) or 0)
            categories = dict(session.execute(
                select(Book.category, func.count(Book.id)).group_by(Book.category).order_by(Book.category)).all())
            pending_res = int(session.scalar(
                select(func.count(Reservation.id)).where(Reservation.status.in_(["PENDING", "NOTIFIED"]))
            ) or 0)
            unpaid_fines = float(session.scalar(
                select(func.coalesce(func.sum(IssueTransaction.fine_amount), 0))
                .where(IssueTransaction.fine_status == "UNPAID")
            ) or 0.0)
            collected_fines = float(session.scalar(
                select(func.coalesce(func.sum(IssueTransaction.fine_amount), 0))
                .where(IssueTransaction.fine_status == "PAID")
            ) or 0.0)
            today_issues = int(session.scalar(
                select(func.count(IssueTransaction.id)).where(IssueTransaction.issue_date == today)
            ) or 0)
            today_returns = int(session.scalar(
                select(func.count(IssueTransaction.id)).where(IssueTransaction.returned_date == today)
            ) or 0)
        status = {name: int(n) for name, n in status_rows}
        report = self.quality.run_checks(today)
        return {
            "titles": titles, "copies": copies,
            "available": status.get("AVAILABLE", 0), "issued": status.get("ISSUED", 0),
            "other": status.get("LOST", 0) + status.get("WITHDRAWN", 0),
            "members": members, "active_members": active_members, "total_users": total_users,
            "overdue": len(self.circulation.overdue_loans(today)),
            "pending_reservations": pending_res,
            "unpaid_fines": unpaid_fines,
            "collected_fines": collected_fines,
            "today_issues": today_issues,
            "today_returns": today_returns,
            "categories": {k: int(v) for k, v in categories.items()},
            "recent_activities": self.audit.recent_activities(10),
            "quality_pass_rate": report.pass_rate, "quality_issues": report.records_with_issues,
            "quality_checked": report.total_checked,
        }

    def management_stats(self, today: date | None = None) -> dict:
        """Read-only executive library performance statistics computed from live SQLite records."""
        today = today or date.today()
        month_start = today.replace(day=1)
        with self.db.session_scope() as session:
            titles = int(session.scalar(select(func.count(Book.id))) or 0)
            copies = int(session.scalar(select(func.count(BookCopy.id))) or 0)
            available = int(session.scalar(select(func.count(BookCopy.id)).where(BookCopy.status == "AVAILABLE")) or 0)
            issued = int(session.scalar(select(func.count(BookCopy.id)).where(BookCopy.status == "ISSUED")) or 0)
            other_copies = int(
                session.scalar(
                    select(func.count(BookCopy.id)).where(BookCopy.status.in_(["LOST", "WITHDRAWN", "DAMAGED"]))
                ) or 0
            )
            active_members = int(session.scalar(select(func.count(Member.id)).where(Member.status == "ACTIVE")) or 0)
            total_members = int(session.scalar(select(func.count(Member.id))) or 0)
            total_users = int(session.scalar(select(func.count(User.id))) or 0)

            txns = list(session.scalars(select(IssueTransaction)))
            books = list(session.scalars(select(Book).order_by(Book.title)))
            copy_rows = list(session.scalars(select(BookCopy)))
            copy_to_book = {c.id: c.book_id for c in copy_rows}

            collected_fines = float(session.scalar(
                select(func.coalesce(func.sum(IssueTransaction.fine_amount), 0))
                .where(IssueTransaction.fine_status == "PAID")
            ) or 0.0)
            unpaid_fines = float(session.scalar(
                select(func.coalesce(func.sum(IssueTransaction.fine_amount), 0))
                .where(IssueTransaction.fine_status == "UNPAID")
            ) or 0.0)
            categories = dict(session.execute(
                select(Book.category, func.count(Book.id)).group_by(Book.category).order_by(Book.category)
            ).all())

        monthly_issues = sum(1 for t in txns if t.issue_date >= month_start)
        monthly_returns = sum(1 for t in txns if t.returned_date and t.returned_date >= month_start)
        open_loans = [t for t in txns if t.returned_date is None]
        overdue_count = sum(1 for t in open_loans if t.due_date < today)
        overdue_rate = round((overdue_count / len(open_loans)) * 100, 1) if open_loans else 0.0
        utilization_rate = round((issued / copies) * 100, 1) if copies else 0.0

        # Monthly trend grouped by YYYY-MM
        month_issues_map: dict[str, int] = defaultdict(int)
        month_returns_map: dict[str, int] = defaultdict(int)
        for t in txns:
            month_issues_map[t.issue_date.strftime("%Y-%m")] += 1
            if t.returned_date:
                month_returns_map[t.returned_date.strftime("%Y-%m")] += 1
        all_months = sorted(set(month_issues_map) | set(month_returns_map))[-6:]
        monthly_trend = [
            {"month": m, "issues": month_issues_map[m], "returns": month_returns_map[m]}
            for m in all_months
        ]

        # Most & least borrowed books
        borrow_counts: dict[int, int] = defaultdict(int)
        for t in txns:
            bid = copy_to_book.get(t.copy_id)
            if bid is not None:
                borrow_counts[bid] += 1
        book_popularity = [
            {
                "book_code": b.book_code,
                "title": b.title,
                "author": b.author,
                "category": b.category,
                "borrow_count": borrow_counts.get(b.id, 0),
            }
            for b in books
        ]
        book_popularity.sort(key=lambda r: (-r["borrow_count"], r["title"]))
        top_book = book_popularity[0]["title"] if (book_popularity and book_popularity[0]["borrow_count"] > 0) else "No loans yet"
        top_book_count = book_popularity[0]["borrow_count"] if book_popularity else 0

        report = self.quality.run_checks(today)
        return {
            "total_titles": titles,
            "total_copies": copies,
            "available_copies": available,
            "issued_copies": issued,
            "other_copies": other_copies,
            "active_members": active_members,
            "total_members": total_members,
            "total_users": total_users,
            "monthly_issues": monthly_issues,
            "monthly_returns": monthly_returns,
            "utilization_rate": utilization_rate,
            "overdue_count": overdue_count,
            "overdue_rate": overdue_rate,
            "collected_fines": collected_fines,
            "unpaid_fines": unpaid_fines,
            "top_book": top_book,
            "top_book_count": top_book_count,
            "monthly_trend": monthly_trend,
            "book_popularity": book_popularity,
            "categories": {k: int(v) for k, v in categories.items()},
            "quality_pass_rate": report.pass_rate,
        }

    def patron_catalog_stats(self, today: date | None = None) -> dict:
        """Live catalog availability statistics for Student, Faculty, and Researcher dashboards."""
        today = today or date.today()
        with self.db.session_scope() as session:
            available_total = int(session.scalar(
                select(func.count(BookCopy.id)).where(BookCopy.status == "AVAILABLE")
            ) or 0)
            books = list(session.scalars(select(Book)))
            copies = list(session.scalars(select(BookCopy)))
            avail_by_book = defaultdict(int)
            for c in copies:
                if c.status == "AVAILABLE":
                    avail_by_book[c.book_id] += 1
            academic_titles = sum(1 for b in books if b.category in ACADEMIC_CATEGORIES)
            academic_available = sum(
                avail_by_book[b.id] for b in books if b.category in ACADEMIC_CATEGORIES
            )
            research_titles = sum(
                1 for b in books if b.category in {"Reference", "Computer Science", "Engineering", "Science", "Mathematics"}
            )
        return {
            "available_books": available_total,
            "academic_titles": academic_titles,
            "academic_available": academic_available,
            "research_titles": research_titles,
            "due_soon_cutoff": today + timedelta(days=3),
        }

    def technical_health_stats(self, backup_dir: Path | str = "data/backups") -> dict:
        """Real SQLite integrity, file size, backup inventory, and sanitized log metrics (zero secrets)."""
        import sqlite3

        raw_path = str(self.db.engine.url.database or settings.DB_PATH)
        db_file = Path(raw_path)
        db_exists = db_file.exists()
        db_size_kb = round(db_file.stat().st_size / 1024, 1) if db_exists else 0.0

        integrity_status = "Unknown"
        fk_violations: list = []
        table_counts: dict[str, int] = {}
        total_records = 0

        if db_exists:
            conn = sqlite3.connect(str(db_file))
            try:
                cur = conn.cursor()
                integrity_status = str(cur.execute("PRAGMA integrity_check").fetchone()[0])
                fk_violations = cur.execute("PRAGMA foreign_key_check").fetchall()
                tables = [
                    r[0] for r in cur.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
                    ).fetchall()
                ]
                for t in tables:
                    cnt = int(cur.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0])
                    table_counts[t] = cnt
                    total_records += cnt
            finally:
                conn.close()

        with self.db.session_scope() as session:
            activity_count = int(session.scalar(select(func.count(ActivityLog.id))) or 0)
            security_alerts = int(session.scalar(
                select(func.count(ActivityLog.id)).where(
                    ActivityLog.event_type.in_(["AUTH_FAILED", "UNAUTHORIZED_ACCESS"])
                )
            ) or 0)
            quality_events_count = int(session.scalar(select(func.count(QualityEvent.id))) or 0)
            snapshots_count = int(session.scalar(select(func.count(QualitySnapshot.id))) or 0)

        # Backups listing
        bdir = Path(backup_dir)
        backups = []
        if bdir.exists():
            for f in sorted(bdir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True):
                st = f.stat()
                backups.append({
                    "filename": f.name,
                    "size_kb": round(st.st_size / 1024, 1),
                    "created_at": datetime.fromtimestamp(st.st_mtime).strftime("%d-%b-%Y %H:%M"),
                })

        # Application log error scan (safe, no auth secrets)
        log_errors: list[dict] = []
        log_dir = settings.LOG_DIR
        if log_dir.exists():
            for lf in sorted(log_dir.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True)[:3]:
                try:
                    lines = lf.read_text(encoding="utf-8", errors="replace").splitlines()[-300:]
                    for line in reversed(lines):
                        upper = line.upper()
                        if "ERROR" in upper or "CRITICAL" in upper or "EXCEPTION" in upper:
                            log_errors.append({"file": lf.name, "entry": line[:220]})
                except OSError:
                    pass

        return {
            "app_status": "Healthy" if integrity_status.lower() == "ok" else "Degraded",
            "db_status": "Connected" if db_exists else "Missing",
            "db_path": str(db_file),
            "db_size_kb": db_size_kb,
            "integrity_status": integrity_status.upper(),
            "fk_violations_count": len(fk_violations),
            "fk_violations": [str(v) for v in fk_violations],
            "table_counts": table_counts,
            "total_records": total_records,
            "backup_count": len(backups),
            "last_backup": backups[0]["filename"] if backups else "None yet",
            "last_backup_time": backups[0]["created_at"] if backups else "—",
            "backups": backups,
            "activity_count": activity_count,
            "security_alerts": security_alerts,
            "quality_events_count": quality_events_count,
            "snapshots_count": snapshots_count,
            "error_count": len(log_errors),
            "log_errors": log_errors[:100],
            "app_version": settings.APP_VERSION,
            "python_version": sys.version.split()[0],
        }

    def librarian_stats(self, today: date | None = None) -> dict:
        """Real-time circulation, inventory, and trend statistics for the Librarian Dashboard."""
        today = today or date.today()
        with self.db.session_scope() as session:
            total_books = int(session.scalar(select(func.count(Book.id))) or 0)
            total_copies = int(session.scalar(select(func.count(BookCopy.id))) or 0)
            status_rows = session.execute(select(BookCopy.status, func.count(BookCopy.id)).group_by(BookCopy.status)).all()
            status = {name: int(n) for name, n in status_rows}

            txns = list(session.scalars(select(IssueTransaction)))
            books = list(session.scalars(select(Book)))
            copy_to_book = {c.id: c.book_id for c in session.scalars(select(BookCopy))}
            pending_reservations = int(
                session.scalar(select(func.count(Reservation.id)).where(Reservation.status.in_(["PENDING", "NOTIFIED"]))) or 0
            )
            pending_fine_records = int(
                session.scalar(
                    select(func.count(IssueTransaction.id)).where(
                        IssueTransaction.fine_status == "UNPAID",
                        IssueTransaction.fine_amount > 0,
                    )
                ) or 0
            )
            pending_fine_amount = float(
                session.scalar(
                    select(func.coalesce(func.sum(IssueTransaction.fine_amount), 0)).where(
                        IssueTransaction.fine_status == "UNPAID"
                    )
                ) or 0.0
            )

        today_issues = sum(1 for t in txns if t.issue_date == today)
        today_returns = sum(1 for t in txns if t.returned_date == today)
        overdue_books = len(self.circulation.overdue_loans(today))

        # Daily series over last 10 days (real database counts)
        day_issues: dict[date, int] = defaultdict(int)
        day_returns: dict[date, int] = defaultdict(int)
        month_issues: dict[str, int] = defaultdict(int)
        month_returns: dict[str, int] = defaultdict(int)
        borrow_counts: dict[int, int] = defaultdict(int)

        for t in txns:
            day_issues[t.issue_date] += 1
            month_issues[t.issue_date.strftime("%Y-%m")] += 1
            if t.returned_date:
                day_returns[t.returned_date] += 1
                month_returns[t.returned_date.strftime("%Y-%m")] += 1
            bid = copy_to_book.get(t.copy_id)
            if bid is not None:
                borrow_counts[bid] += 1

        daily_dates = [today - timedelta(days=i) for i in range(9, -1, -1)]
        daily_series = [
            {"day": d.strftime("%d %b"), "issues": day_issues[d], "returns": day_returns[d]}
            for d in daily_dates
        ]

        months = sorted(set(month_issues) | set(month_returns))[-6:]
        monthly_trend = [
            {"month": m, "issues": month_issues[m], "returns": month_returns[m]}
            for m in months
        ]

        book_map = {b.id: b for b in books}
        most_borrowed = [
            {
                "book_code": book_map[bid].book_code,
                "title": book_map[bid].title,
                "count": cnt,
            }
            for bid, cnt in borrow_counts.items()
            if bid in book_map and cnt > 0
        ]
        most_borrowed.sort(key=lambda r: (-r["count"], r["title"]))
        most_borrowed = most_borrowed[:6]

        return {
            "total_books": total_books,
            "total_copies": total_copies,
            "available_books": status.get("AVAILABLE", 0),
            "currently_issued": status.get("ISSUED", 0),
            "other_copies": status.get("LOST", 0) + status.get("WITHDRAWN", 0),
            "today_issues": today_issues,
            "today_returns": today_returns,
            "overdue_books": overdue_books,
            "pending_reservations": pending_reservations,
            "pending_fine_records": pending_fine_records,
            "pending_fine_amount": pending_fine_amount,
            "daily_series": daily_series,
            "monthly_trend": monthly_trend,
            "most_borrowed": most_borrowed,
            "recent_activities": self.audit.recent_activities(15),
        }

    def librarian_alerts(self, today: date | None = None) -> list[dict]:
        """Deduplicated live operational alerts from database records (due soon, overdue, reservations, low stock, errors)."""
        today = today or date.today()
        alerts: list[dict] = []
        seen: set[tuple[str, str]] = set()

        def push(category: str, severity: str, ref: str, title: str, details: str) -> None:
            key = (category, ref)
            if key in seen:
                return
            seen.add(key)
            alerts.append({
                "category": category,
                "severity": severity,
                "ref": ref,
                "title": title,
                "details": details,
                "date": today.strftime("%d-%b-%Y"),
            })

        # 1. Overdue and Due Soon loans
        for r in self.circulation.active_loans(today):
            due = r["due_date"]
            days_left = (due - today).days
            if days_left < 0:
                push(
                    "Overdue Book",
                    "CRITICAL",
                    r["copy_code"],
                    f"Overdue: '{r['title']}'",
                    f"Patron {r['member_code']} ({r['member_name']}) overdue by {abs(days_left)} day(s) | Fine ₹{r['fine']:.2f}",
                )
            elif days_left <= 3:
                push(
                    "Due Soon",
                    "WARNING",
                    r["copy_code"],
                    f"Due in {days_left} day(s): '{r['title']}'",
                    f"Held by {r['member_code']} ({r['member_name']}) | Due {due:%d-%b-%Y}",
                )

        # 2. Pending Reservations
        with self.db.session_scope() as session:
            pending_rows = session.execute(
                select(Reservation, Book, Member)
                .join(Book, Reservation.book_id == Book.id)
                .join(Member, Reservation.member_id == Member.id)
                .where(Reservation.status == "PENDING")
                .order_by(Reservation.reservation_date.asc())
            ).all()
            for res, book, member in pending_rows:
                push(
                    "Pending Reservation",
                    "INFO",
                    f"RES-{res.id}",
                    f"Reservation #{res.id}: '{book.title}'",
                    f"Requested by {member.member_code} ({member.full_name}) on {res.reservation_date:%d-%b-%Y}",
                )

            # 3. Books with low availability (0 or 1 available copy)
            books = list(session.scalars(select(Book).order_by(Book.book_code)))
            copies = list(session.scalars(select(BookCopy)))
            total_by_book: dict[int, int] = defaultdict(int)
            avail_by_book: dict[int, int] = defaultdict(int)
            for c in copies:
                total_by_book[c.book_id] += 1
                if c.status == "AVAILABLE":
                    avail_by_book[c.book_id] += 1
            for b in books:
                tot = total_by_book[b.id]
                av = avail_by_book[b.id]
                if tot > 0 and av <= 1:
                    push(
                        "Low Availability",
                        "WARNING" if av == 1 else "CRITICAL",
                        b.book_code,
                        f"Low stock ({av}/{tot} available): '{b.title}'",
                        f"Book ID {b.book_code} | Shelf: {b.shelf_location or 'General'}",
                    )

            # 4. Members at/exceeding borrowing limit
            open_by_member: dict[int, int] = defaultdict(int)
            for t in session.scalars(select(IssueTransaction).where(IssueTransaction.returned_date.is_(None))):
                open_by_member[t.member_id] += 1
            for m_id, cnt in open_by_member.items():
                if cnt >= settings.MAX_ACTIVE_LOANS_PER_MEMBER:
                    m = session.get(Member, m_id)
                    if m:
                        push(
                            "Borrowing Limit",
                            "WARNING",
                            m.member_code,
                            f"Borrowing limit reached ({cnt}/{settings.MAX_ACTIVE_LOANS_PER_MEMBER})",
                            f"Patron {m.full_name} ({m.member_code}) currently holds {cnt} active loan(s).",
                        )

            # 5. Unsuccessful / rejected transactions & quality/DB errors
            failed_logs = session.scalars(
                select(ActivityLog)
                .where(ActivityLog.result.in_(["FAILED", "DENIED"]))
                .order_by(ActivityLog.id.desc())
                .limit(20)
            ).all()
            for lg in failed_logs:
                push(
                    "Unsuccessful Transaction",
                    "CRITICAL",
                    f"LOG-{lg.id}",
                    f"{lg.event_type} ({lg.result})",
                    lg.description,
                )

            q_events = session.scalars(
                select(QualityEvent).order_by(QualityEvent.id.desc()).limit(20)
            ).all()
            for qe in q_events:
                push(
                    "Validation / DB Alert",
                    "WARNING",
                    f"QE-{qe.id}",
                    f"{qe.event_type}: {qe.rule_code or qe.entity_type}",
                    qe.message,
                )

        return alerts

    def catalog_manager_stats(self, today: date | None = None) -> dict:
        """Real-time statistics, recent activities, and verification counts for the Catalog Manager Dashboard."""
        today = today or date.today()
        with self.db.session_scope() as session:
            total_titles = int(session.scalar(select(func.count(Book.id))) or 0)
            total_copies = int(session.scalar(select(func.count(BookCopy.id))) or 0)
            status_rows = session.execute(select(BookCopy.status, func.count(BookCopy.id)).group_by(BookCopy.status)).all()
            status = {name: int(n) for name, n in status_rows}
            books_received = int(
                session.scalar(
                    select(func.coalesce(func.sum(BookSupplyItem.quantity_received), 0))
                    .join(BookSupply, BookSupplyItem.supply_id == BookSupply.id)
                    .where(BookSupply.status == "VERIFIED")
                ) or 0
            )
            pending_returns = int(
                session.scalar(select(func.count(IssueTransaction.id)).where(IssueTransaction.returned_date.is_(None))) or 0
            )
            overdue_books = len(self.circulation.overdue_loans(today))
            categories = dict(
                session.execute(select(Book.category, func.count(Book.id)).group_by(Book.category).order_by(Book.category)).all()
            )

        q_audit = self.quality.catalog_quality_audit(today)
        recent = self.audit.recent_activities(30)
        cat_events = {"SUPPLY_VERIFIED", "SUPPLY_RECORDED", "BOOK_CREATED", "BOOK_UPDATED", "COPIES_ADDED", "BOOK_ISSUED", "BOOK_RETURNED"}
        recent_filtered = [r for r in recent if r["event_type"] in cat_events][:15] or recent[:15]

        return {
            "total_titles": total_titles,
            "total_copies": total_copies,
            "available_books": status.get("AVAILABLE", 0),
            "issued_books": status.get("ISSUED", 0),
            "other_copies": status.get("LOST", 0) + status.get("WITHDRAWN", 0),
            "books_received": books_received,
            "overdue_books": overdue_books,
            "pending_returns": pending_returns,
            "records_requiring_verification": q_audit["total_requiring_attention"],
            "pending_supplies": q_audit["pending_supply_count"],
            "quality_audit": q_audit,
            "categories": {k: int(v) for k, v in categories.items()},
            "recent_activities": recent_filtered,
        }
