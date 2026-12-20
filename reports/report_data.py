"""Builds every report as a pandas DataFrame straight from the database."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import pandas as pd
from sqlalchemy import select

from analytics.quality_metrics import format_pass_rate
from config import settings
from database.connection import Database
from models import ActivityLog, Book, BookCopy, BookSupply, BookSupplyItem, Supplier, User
from services.audit_service import AuditService
from services.circulation_service import CirculationService
from services.permissions import PERM_VIEW_REPORTS, enforce_permission, normalize_role
from services.quality_service import QualityService
from services.search_service import SearchService


@dataclass
class Report:
    key: str
    title: str
    data: pd.DataFrame
    summary: list[str] = field(default_factory=list)


REPORT_TITLES: dict[str, str] = {
    "inventory": "Inventory Report",
    "categories": "Book Category Report",
    "members": "Member Report",
    "history": "Issue and Return History",
    "overdue": "Overdue Books Report",
    "availability": "Available vs Issued Copies",
    "data_quality": "Data-Quality Report (existing issues)",
    "validation": "Validation Failure Summary",
    "duplicates": "Duplicate-Prevention Statistics",
    "fines": "Fine Collection & Financial Summary Report",
    "supplies": "Book Supply & Supplier Receipt Report",
    "user_activity": "User Activity & Audit Report",
}

LIBRARIAN_REPORT_KEYS = (
    "inventory",
    "categories",
    "members",
    "history",
    "overdue",
    "availability",
    "fines",
)


def _frame(rows: list[dict], columns: list[str]) -> pd.DataFrame:
    """DataFrame with a fixed column order, even when there are no rows."""
    return pd.DataFrame(rows, columns=columns) if rows else pd.DataFrame(columns=columns)


class ReportData:
    def __init__(self, db: Database, search: SearchService, circulation: CirculationService,
                 quality: QualityService, audit: AuditService):
        self.db, self.search, self.circulation, self.quality, self.audit = db, search, circulation, quality, audit

    def available_titles(self, role: str | None = None) -> dict[str, str]:
        canonical = normalize_role(role)
        if canonical == "Librarian":
            return {k: REPORT_TITLES[k] for k in LIBRARIAN_REPORT_KEYS if k in REPORT_TITLES}
        if canonical == "Management":
            return {k: v for k, v in REPORT_TITLES.items() if k != "user_activity"}
        return dict(REPORT_TITLES)

    def build(self, key: str, today: date | None = None) -> Report:
        if key not in REPORT_TITLES:
            raise KeyError(f"Unknown report '{key}'")
        enforce_permission(self.audit, PERM_VIEW_REPORTS, f"build_report:{key}")
        role = normalize_role(getattr(self.audit, "current_role", None))
        if role is not None and key not in self.available_titles(role):
            from validators.errors import PermissionDeniedError
            raise PermissionDeniedError(
                f"Access denied: role '{role}' is not authorized to view report '{REPORT_TITLES[key]}'."
            )
        return getattr(self, f"_{key}")(today or date.today())

    # ---- reports ---------------------------------------------------------------
    def _inventory(self, today: date) -> Report:
        rows = []
        with self.db.session_scope() as session:
            for book in session.scalars(select(Book).order_by(Book.book_code)):
                statuses = [c.status for c in session.scalars(select(BookCopy).where(BookCopy.book_id == book.id))]
                rows.append({"Book ID": book.book_code, "ISBN": book.isbn or "", "Title": book.title,
                             "Author": book.author, "Category": book.category, "Publisher": book.publisher or "",
                             "Year": book.publication_year or "", "Total Copies": len(statuses),
                             "Available": statuses.count("AVAILABLE"), "Issued": statuses.count("ISSUED")})
        df = _frame(rows, ["Book ID", "ISBN", "Title", "Author", "Category", "Publisher", "Year",
                           "Total Copies", "Available", "Issued"])
        return Report("inventory", REPORT_TITLES["inventory"], df,
                      [f"Titles: {len(df)}", f"Physical copies: {int(df['Total Copies'].sum()) if len(df) else 0}"])

    def _categories(self, today: date) -> Report:
        inv = self._inventory(today).data
        if inv.empty:
            return Report("categories", REPORT_TITLES["categories"],
                          _frame([], ["Category", "Titles", "Copies", "Available", "Issued"]))
        grouped = inv.groupby("Category").agg(Titles=("Book ID", "count"), Copies=("Total Copies", "sum"),
                                              Available=("Available", "sum"), Issued=("Issued", "sum")).reset_index()
        return Report("categories", REPORT_TITLES["categories"], grouped)

    def _members(self, today: date) -> Report:
        rows = [{"Member ID": m["member_code"], "Name": m["full_name"], "Email": m["email"], "Phone": m["phone"],
                 "Type": m["member_type"], "Status": m["status"], "Joined": m["joined_date"]}
                for m in self.search.search_members("")]
        df = _frame(rows, ["Member ID", "Name", "Email", "Phone", "Type", "Status", "Joined"])
        return Report("members", REPORT_TITLES["members"], df, [f"Members: {len(df)}"])

    def _history(self, today: date) -> Report:
        rows = [{"Transaction": r["id"], "Copy": r["copy_code"], "Title": r["title"], "Member": r["member_code"],
                 "Member Name": r["member_name"], "Issued": r["issue_date"], "Due": r["due_date"],
                 "Returned": r["returned_date"] or "", "Overdue Days": r["overdue_days"],
                 "Fine": f"{r['fine']:.2f}", "Status": r["status"]} for r in self.circulation.history(today)]
        df = _frame(rows, ["Transaction", "Copy", "Title", "Member", "Member Name", "Issued", "Due", "Returned",
                           "Overdue Days", "Fine", "Status"])
        return Report("history", REPORT_TITLES["history"], df, [f"Transactions: {len(df)}"])

    def _overdue(self, today: date) -> Report:
        rows = [{"Copy": r["copy_code"], "Title": r["title"], "Member": r["member_code"],
                 "Member Name": r["member_name"], "Issued": r["issue_date"], "Due": r["due_date"],
                 "Overdue Days": r["overdue_days"], "Fine So Far": f"{r['fine']:.2f}"}
                for r in self.circulation.overdue_loans(today)]
        df = _frame(rows, ["Copy", "Title", "Member", "Member Name", "Issued", "Due", "Overdue Days", "Fine So Far"])
        return Report("overdue", REPORT_TITLES["overdue"], df,
                      [f"Report date: {today}", f"Overdue loans: {len(df)}",
                       f"Fine rule: {settings.CURRENCY_SYMBOL}{settings.FINE_PER_DAY} per day"
                       if settings.FINE_ENABLED else "Fines are switched off"])

    def _availability(self, today: date) -> Report:
        with self.db.session_scope() as session:
            statuses = [c for c in session.scalars(select(BookCopy.status))]
        total = len(statuses)
        rows = [{"Status": s.title(), "Copies": statuses.count(s),
                 "Share (%)": round(statuses.count(s) / total * 100, 2) if total else 0.0}
                for s in settings.COPY_STATUSES]
        return Report("availability", REPORT_TITLES["availability"],
                      _frame(rows, ["Status", "Copies", "Share (%)"]), [f"Total copies: {total}"])

    def _data_quality(self, today: date) -> Report:
        q = self.quality.run_checks(today)
        rows = [{"Entity": i.entity_type, "Reference": i.entity_ref, "Rule": i.rule_code, "Problem": i.message}
                for i in q.issues]
        summary = [f"Total records checked: {q.total_checked}", f"Records passed: {q.records_passed}",
                   f"Records with issues: {q.records_with_issues}",
                   f"Data quality pass rate: {format_pass_rate(q.pass_rate)}",
                   "Pass rate = records passed / total records checked x 100"]
        return Report("data_quality", REPORT_TITLES["data_quality"],
                      _frame(rows, ["Entity", "Reference", "Rule", "Problem"]), summary)

    def _events(self, event_type: str) -> pd.DataFrame:
        return _frame([e for e in self.audit.recent_quality_events(100000) if e["event_type"] == event_type],
                      ["timestamp", "event_type", "entity_type", "field_name", "rule_code", "message"])

    def _validation(self, today: date) -> Report:
        events = self._events("VALIDATION_FAILURE")
        if events.empty:
            df = _frame([], ["Entity", "Field", "Failures"])
        else:
            df = (events.groupby(["entity_type", "field_name"]).size().reset_index(name="Failures")
                  .rename(columns={"entity_type": "Entity", "field_name": "Field"})
                  .sort_values("Failures", ascending=False))
        return Report("validation", REPORT_TITLES["validation"], df, [f"Total validation failures: {len(events)}"])

    def _duplicates(self, today: date) -> Report:
        events = self._events("DUPLICATE_PREVENTED")
        if events.empty:
            df = _frame([], ["Entity", "Rule", "Attempts Prevented"])
        else:
            df = (events.groupby(["entity_type", "rule_code"]).size().reset_index(name="Attempts Prevented")
                  .rename(columns={"entity_type": "Entity", "rule_code": "Rule"})
                  .sort_values("Attempts Prevented", ascending=False))
        return Report("duplicates", REPORT_TITLES["duplicates"], df, [f"Duplicate attempts prevented: {len(events)}"])

    def _fines(self, today: date) -> Report:
        fines = self.circulation.list_fines(status_filter="All", today=today)
        rows = [
            {
                "Txn ID": r["id"],
                "Member ID": r["member_code"],
                "Patron Name": r["member_name"],
                "Book Title": r["title"],
                "Due Date": str(r["due_date"]),
                "Returned Date": str(r.get("returned_date") or ""),
                "Overdue Days": r.get("overdue_days", 0),
                "Fine Amount": f"{float(r.get('fine') or 0):.2f}",
                "Status": r.get("fine_status") or "UNPAID",
                "Paid Date": str(r.get("paid_date") or ""),
            }
            for r in fines
        ]
        columns = [
            "Txn ID", "Member ID", "Patron Name", "Book Title", "Due Date",
            "Returned Date", "Overdue Days", "Fine Amount", "Status", "Paid Date"
        ]
        df = _frame(rows, columns)
        total_assessed = sum(float(r["Fine Amount"]) for r in rows) if rows else 0.0
        total_paid = sum(float(r["Fine Amount"]) for r in rows if r["Status"] == "PAID") if rows else 0.0
        total_unpaid = sum(float(r["Fine Amount"]) for r in rows if r["Status"] == "UNPAID") if rows else 0.0
        total_waived = sum(float(r["Fine Amount"]) for r in rows if r["Status"] == "WAIVED") if rows else 0.0

        summary = [
            f"Total assessed: ₹{total_assessed:.2f}",
            f"Collected (PAID): ₹{total_paid:.2f}",
            f"Outstanding (UNPAID): ₹{total_unpaid:.2f}",
            f"Waived: ₹{total_waived:.2f}",
        ]
        return Report("fines", REPORT_TITLES["fines"], df, summary)

    def _supplies(self, today: date) -> Report:
        rows = []
        with self.db.session_scope() as session:
            stmt = (
                select(BookSupplyItem, BookSupply, Supplier)
                .join(BookSupply, BookSupplyItem.supply_id == BookSupply.id)
                .join(Supplier, BookSupply.supplier_id == Supplier.id)
                .order_by(BookSupply.date_received.desc(), BookSupplyItem.id.desc())
            )
            for item, sup_doc, sup in session.execute(stmt).all():
                rows.append({
                    "Supply ID": sup_doc.supply_code,
                    "Supplier": sup.name,
                    "Invoice": sup_doc.invoice_number,
                    "Date Received": str(sup_doc.date_received),
                    "Status": sup_doc.status,
                    "Book Title": item.book_title,
                    "ISBN": item.isbn or "",
                    "Author": item.author,
                    "Category": item.category,
                    "Qty": item.quantity_received,
                    "Total Cost": f"{float(item.total_cost):.2f}" if item.total_cost is not None else "",
                })
        cols = ["Supply ID", "Supplier", "Invoice", "Date Received", "Status", "Book Title", "ISBN", "Author", "Category", "Qty", "Total Cost"]
        df = _frame(rows, cols)
        return Report("supplies", REPORT_TITLES["supplies"], df, [f"Supply line items: {len(df)}"])

    def _user_activity(self, today: date) -> Report:
        rows = []
        with self.db.session_scope() as session:
            users_by_name = {u.username: u.role for u in session.scalars(select(User))}
            logs = session.scalars(select(ActivityLog).order_by(ActivityLog.id.desc()).limit(300)).all()
            for lg in logs:
                raw_actor = lg.user_id or "System"
                actor_key = raw_actor.split("(", 1)[1].rstrip(")") if "(" in raw_actor and raw_actor.endswith(")") else raw_actor
                rows.append({
                    "Log ID": lg.id,
                    "Username": raw_actor,
                    "Role": users_by_name.get(actor_key, "System"),
                    "Action": lg.event_type,
                    "Entity": lg.entity_ref or lg.entity_type or "",
                    "Description": lg.description,
                    "Result": getattr(lg, "result", "SUCCESS") or "SUCCESS",
                    "Timestamp": lg.timestamp.strftime("%d-%b-%Y %H:%M") if lg.timestamp else "",
                })
        cols = ["Log ID", "Username", "Role", "Action", "Entity", "Description", "Result", "Timestamp"]
        df = _frame(rows, cols)
        return Report("user_activity", REPORT_TITLES["user_activity"], df, [f"Audit events included: {len(df)}"])
