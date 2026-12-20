"""Librarian Circulation History & Audit Logs screen with multi-filters and PDF/Excel export."""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config import settings
from reports.excel_exporter import export_excel
from reports.pdf_exporter import export_pdf
from services.container import AppContext
from services.permissions import PERM_EXPORT_REPORTS, enforce_permission
from ui.dialogs.message import handle_exception, show_info
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

HISTORY_COLUMNS = [
    ("id", "Issue ID"),
    ("member_code", "Student ID"),
    ("member_name", "Student Name"),
    ("book_code", "Book ID"),
    ("title", "Book Title"),
    ("issue_date", "Issue Date"),
    ("due_date", "Due Date"),
    ("returned_date", "Return Date"),
    ("fine", "Fine"),
    ("return_condition", "Condition"),
    ("status", "Status"),
    ("issued_by", "Issued By"),
    ("returned_by", "Returned By"),
]

AUDIT_COLUMNS = [
    ("id", "Log ID"),
    ("user_id", "Librarian User ID"),
    ("event_type", "Action Type"),
    ("entity_type", "Entity"),
    ("entity_ref", "Reference"),
    ("result", "Result"),
    ("timestamp", "Date & Time"),
    ("description", "Transaction Details"),
]


class LibrarianHistoryWindow(BasePage):
    """Complete read-only Circulation History & Audit Log viewer with PDF and Excel export."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Circulation History & Audit Logs",
            "Immutable ledger of all book issues, returns, overdue assessments, and Librarian audit actions.",
            scrollable=False,
        )
        self.ctx = ctx
        self._filtered_history: list[dict] = []

        self.tabs = QTabWidget()

        # ---- Tab 1: Circulation History -------------------------------------
        hist_tab = QWidget()
        h_lay = QVBoxLayout(hist_tab)
        h_lay.setContentsMargins(0, 8, 0, 0)
        h_lay.setSpacing(8)

        filter_card = QFrame()
        filter_card.setObjectName("card")
        f_lay = QVBoxLayout(filter_card)
        f_lay.setContentsMargins(12, 10, 12, 10)
        f_lay.setSpacing(8)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Search transaction, book, or student...")
        self.txt_search.textChanged.connect(self.refresh)

        self.txt_student = QLineEdit()
        self.txt_student.setPlaceholderText("Student ID / Name...")
        self.txt_student.textChanged.connect(self.refresh)

        self.txt_book = QLineEdit()
        self.txt_book.setPlaceholderText("Book ID / Title...")
        self.txt_book.textChanged.connect(self.refresh)

        self.cmb_status = QComboBox()
        self.cmb_status.addItems(["All"] + settings.TRANSACTION_STATUSES)
        self.cmb_status.currentIndexChanged.connect(self.refresh)

        row1.addWidget(QLabel("Search:"))
        row1.addWidget(self.txt_search, 2)
        row1.addWidget(QLabel("Student:"))
        row1.addWidget(self.txt_student, 1)
        row1.addWidget(QLabel("Book:"))
        row1.addWidget(self.txt_book, 1)
        row1.addWidget(QLabel("Status:"))
        row1.addWidget(self.cmb_status)
        f_lay.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("dd-MM-yyyy")
        self.date_from.setDate(QDate(2020, 1, 1))
        self.date_from.dateChanged.connect(self.refresh)

        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("dd-MM-yyyy")
        self.date_to.setDate(QDate.currentDate().addDays(1))
        self.date_to.dateChanged.connect(self.refresh)

        btn_reset = QPushButton("Reset")
        set_kind(btn_reset, "secondary")
        btn_reset.setIcon(get_icon("reset", color="#1e293b", size=14))
        btn_reset.clicked.connect(self._reset_filters)

        btn_pdf = QPushButton("Export PDF")
        set_kind(btn_pdf, "danger")
        btn_pdf.setIcon(get_icon("pdf", color="#ffffff", size=14))
        btn_pdf.clicked.connect(lambda: self._export("pdf"))

        btn_excel = QPushButton("Export Excel")
        set_kind(btn_excel, "success")
        btn_excel.setIcon(get_icon("excel", color="#ffffff", size=14))
        btn_excel.clicked.connect(lambda: self._export("excel"))

        row2.addWidget(QLabel("From:"))
        row2.addWidget(self.date_from)
        row2.addWidget(QLabel("To:"))
        row2.addWidget(self.date_to)
        row2.addWidget(btn_reset)
        row2.addStretch()
        row2.addWidget(btn_pdf)
        row2.addWidget(btn_excel)
        f_lay.addLayout(row2)

        h_lay.addWidget(filter_card)

        self.history_table = DataTable(HISTORY_COLUMNS, "No circulation transactions match the selected filters.")
        h_lay.addWidget(self.history_table, 1)

        # ---- Tab 2: Audit Logs ----------------------------------------------
        audit_tab = QWidget()
        a_lay = QVBoxLayout(audit_tab)
        a_lay.setContentsMargins(0, 8, 0, 0)
        a_lay.setSpacing(8)

        abar = QHBoxLayout()
        self.audit_query = QLineEdit()
        self.audit_query.setPlaceholderText("Filter audit logs by event type, reference, student/book ID, or librarian...")
        self.audit_query.textChanged.connect(self._refresh_logs)
        btn_log_refresh = QPushButton("Refresh Logs")
        set_kind(btn_log_refresh, "secondary")
        btn_log_refresh.setIcon(get_icon("refresh", color="#1e293b", size=14))
        btn_log_refresh.clicked.connect(self._refresh_logs)
        abar.addWidget(self.audit_query, 1)
        abar.addWidget(btn_log_refresh)
        a_lay.addLayout(abar)

        self.audit_table = DataTable(AUDIT_COLUMNS, "No audit events recorded yet.")
        a_lay.addWidget(self.audit_table, 1)

        self.tabs.addTab(hist_tab, get_icon("reports", color="#0d9488", size=15), "Issue & Return History")
        self.tabs.addTab(audit_tab, get_icon("quality", color="#0284c7", size=15), "Librarian Audit Logs")
        self.root.addWidget(self.tabs, 1)

        self.refresh()

    def _reset_filters(self) -> None:
        self.txt_search.clear()
        self.txt_student.clear()
        self.txt_book.clear()
        self.cmb_status.setCurrentIndex(0)
        self.date_from.setDate(QDate(2020, 1, 1))
        self.date_to.setDate(QDate.currentDate().addDays(1))
        self.refresh()

    def refresh(self) -> None:
        try:
            rows = self.ctx.circulation.history(status_filter=self.cmb_status.currentText(), limit=2000)
        except Exception as exc:
            handle_exception(self, exc)
            return

        q = self.txt_search.text().strip().lower()
        q_stu = self.txt_student.text().strip().lower()
        q_bk = self.txt_book.text().strip().lower()
        d_from = date(self.date_from.date().year(), self.date_from.date().month(), self.date_from.date().day())
        d_to = date(self.date_to.date().year(), self.date_to.date().month(), self.date_to.date().day())

        filtered: list[dict] = []
        for r in rows:
            iss_d = r["issue_date"]
            if iss_d < d_from or iss_d > d_to:
                continue
            if q_stu and q_stu not in r["member_code"].lower() and q_stu not in r["member_name"].lower():
                continue
            if q_bk and q_bk not in r["book_code"].lower() and q_bk not in r["title"].lower():
                continue
            if q and not any(
                q in str(r.get(k, "")).lower()
                for k in ("id", "member_code", "member_name", "book_code", "copy_code", "title", "issued_by", "returned_by")
            ):
                continue
            filtered.append(r)

        self._filtered_history = filtered
        self.history_table.set_rows(filtered)
        self._refresh_logs()

    def _refresh_logs(self) -> None:
        try:
            logs = self.ctx.audit.search_activities(keyword=self.audit_query.text().strip(), limit=300)
            self.audit_table.set_rows(logs)
        except Exception as exc:
            handle_exception(self, exc)

    def _export(self, fmt: str) -> None:
        try:
            enforce_permission(self.ctx.audit, PERM_EXPORT_REPORTS, f"export_circulation_{fmt}")
            ext = "pdf" if fmt == "pdf" else "xlsx"
            default_path = settings.EXPORT_DIR / f"circulation_history_{date.today():%Y%m%d}.{ext}"
            settings.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
            chosen, _ = QFileDialog.getSaveFileName(
                self, f"Export Circulation History ({fmt.upper()})", str(default_path),
                "PDF Files (*.pdf)" if fmt == "pdf" else "Excel Files (*.xlsx)",
            )
            if not chosen:
                return
            df_rows = [
                {
                    "Txn ID": r["id"],
                    "Student ID": r["member_code"],
                    "Student Name": r["member_name"],
                    "Book ID": r["book_code"],
                    "Book Title": r["title"],
                    "Issue Date": str(r["issue_date"]),
                    "Due Date": str(r["due_date"]),
                    "Return Date": str(r["returned_date"] or ""),
                    "Status": r["status"],
                    "Librarian ID": r.get("returned_by") or r.get("issued_by") or "",
                }
                for r in self._filtered_history
            ]
            df = pd.DataFrame(df_rows)
            summary = [f"Total Transactions Exported: {len(df)}", f"Status Filter: {self.cmb_status.currentText()}"]
            if fmt == "pdf":
                export_pdf(df, chosen, "LibriQ Circulation History", summary)
            else:
                export_excel(df, chosen, "LibriQ Circulation History", summary)
            self.ctx.audit.log_activity(
                "REPORT_EXPORTED",
                f"Circulation History exported as {fmt.upper()} ({len(df)} rows)",
                "Report",
                "history",
            )
            show_info(self, "Export Complete", f"Saved circulation history to:\n{chosen}")
        except Exception as exc:
            handle_exception(self, exc)
