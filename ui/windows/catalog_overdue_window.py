"""Catalog Manager Overdue Books & Fine Management screen (contact details & overdue export)."""
from __future__ import annotations

from datetime import date

import pandas as pd
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
)

from config import settings
from reports.excel_exporter import export_excel
from reports.pdf_exporter import export_pdf
from services.container import AppContext
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.widgets.stat_card import StatCard
from ui.windows.base_page import BasePage

OVERDUE_COLUMNS = [
    ("id", "Txn ID"),
    ("member_name", "Student Name"),
    ("member_code", "Student ID"),
    ("title", "Book Title"),
    ("issue_date", "Issue Date"),
    ("due_date", "Due Date"),
    ("overdue_days", "Days Overdue"),
    ("fine", "Calculated Fine"),
    ("contact_info", "Contact Information"),
    ("status", "Status"),
]

FINE_COLUMNS = [
    ("id", "Txn ID"),
    ("member_code", "Student ID"),
    ("member_name", "Student Name"),
    ("title", "Book Title"),
    ("due_date", "Due Date"),
    ("returned_date", "Return Date"),
    ("overdue_days", "Overdue Days"),
    ("fine", "Fine Amount"),
    ("fine_status", "Payment Status"),
    ("paid_date", "Paid Date"),
]


class CatalogOverdueWindow(BasePage):
    """Overdue books monitor, fine status viewer, verified fine collection, and overdue export."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Overdue Books & Fines",
            f"Identify overdue loans, inspect patron contact details, track fines "
            f"({settings.CURRENCY_SYMBOL}{settings.FINE_PER_DAY}/day, max {settings.CURRENCY_SYMBOL}{settings.FINE_MAX}), and export reports.",
            scrollable=False,
        )
        self.ctx = ctx
        self._filtered_overdue: list[dict] = []

        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.c_over = StatCard("Overdue Books")
        self.c_unpaid = StatCard("Outstanding fines")
        self.c_paid = StatCard("Collected fines")
        for c in (self.c_over, self.c_unpaid, self.c_paid):
            cards.addWidget(c)
        self.root.addLayout(cards)

        bar_card = QFrame()
        bar_card.setObjectName("card")
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(10, 8, 10, 8)
        bar.setSpacing(8)
        self.q_edit = QLineEdit()
        self.q_edit.setPlaceholderText("Search by Student ID, Name, or Book Title...")
        self.q_edit.textChanged.connect(self.refresh)
        self.fine_filter = QComboBox()
        self.fine_filter.addItems(["All", "UNPAID", "PAID", "WAIVED"])
        self.fine_filter.currentIndexChanged.connect(self.refresh)

        btn_pay = QPushButton("Record Verified Payment")
        set_kind(btn_pay, "success")
        btn_pay.clicked.connect(self._pay_selected)
        btn_pdf = QPushButton("Export PDF")
        set_kind(btn_pdf, "danger")
        btn_pdf.clicked.connect(lambda: self._export("pdf"))
        btn_xlsx = QPushButton("Export Excel")
        set_kind(btn_xlsx, "secondary")
        btn_xlsx.clicked.connect(lambda: self._export("excel"))

        bar.addWidget(self.q_edit, 1)
        bar.addWidget(QLabel("Fine Status:"))
        bar.addWidget(self.fine_filter)
        bar.addWidget(btn_pay)
        bar.addWidget(btn_pdf)
        bar.addWidget(btn_xlsx)
        self.root.addWidget(bar_card)

        self.tabs = QTabWidget()
        self.overdue_table = DataTable(OVERDUE_COLUMNS, "No overdue books right now.")
        self.fines_table = DataTable(FINE_COLUMNS, "No fine records found.")
        self.tabs.addTab(self.overdue_table, get_icon("alert", color="#dc2626", size=14), "Overdue Books")
        self.tabs.addTab(self.fines_table, get_icon("reports", color="#0d9488", size=14), "Fine Records & Status")
        self.root.addWidget(self.tabs, 1)

        self.refresh()

    def refresh(self) -> None:
        try:
            overdue = self.ctx.circulation.overdue_loans()
            fines = self.ctx.circulation.list_fines(status_filter="All")
        except Exception as exc:
            handle_exception(self, exc)
            return

        unpaid_total = sum(float(r.get("fine") or 0) for r in fines if r.get("fine_status") == "UNPAID")
        paid_total = sum(float(r.get("fine") or 0) for r in fines if r.get("fine_status") == "PAID")
        self.c_over.set_value(len(overdue))
        self.c_unpaid.set_value(f"{settings.CURRENCY_SYMBOL}{unpaid_total:.2f}")
        self.c_paid.set_value(f"{settings.CURRENCY_SYMBOL}{paid_total:.2f}")

        q = self.q_edit.text().strip().lower()
        over_rows = []
        for r in overdue:
            if q and q not in r["member_code"].lower() and q not in r["member_name"].lower() and q not in r["title"].lower():
                continue
            item = dict(r)
            item["contact_info"] = f"{r.get('member_phone', '')} | {r.get('member_email', '')}".strip(" |")
            over_rows.append(item)
        self._filtered_overdue = over_rows
        self.overdue_table.set_rows(over_rows)

        f_st = self.fine_filter.currentText()
        fine_rows = [
            r for r in fines
            if (f_st == "All" or str(r.get("fine_status", "")).upper() == f_st)
            and (not q or q in r["member_code"].lower() or q in r["member_name"].lower() or q in r["title"].lower())
        ]
        self.fines_table.set_rows(fine_rows)

    def _pay_selected(self) -> None:
        row = self.fines_table.selected_row()
        if not row:
            show_info(self, "Select Fine", "Switch to 'Fine Records & Status' and select a fine row first.")
            return
        if row.get("returned_date") is None:
            show_warning(self, "Return Required", "Process book return first before settling the final fine.")
            return
        if row.get("fine_status") in ("PAID", "WAIVED"):
            show_info(self, "Already Settled", f"Transaction #{row['id']} is already {row.get('fine_status')}.")
            return
        if not confirm(
            self,
            "Record Verified Payment",
            f"Record payment of {settings.CURRENCY_SYMBOL}{row['fine']:.2f} for {row['member_name']} ({row['member_code']})?",
            yes_text="Record Payment",
        ):
            return
        try:
            self.ctx.circulation.pay_fine(row["id"])
            show_info(self, "Payment Recorded", f"Fine payment recorded for Txn #{row['id']}.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def _export(self, fmt: str) -> None:
        try:
            ext = "pdf" if fmt == "pdf" else "xlsx"
            settings.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
            chosen, _ = QFileDialog.getSaveFileName(
                self, f"Export Overdue Report ({fmt.upper()})",
                str(settings.EXPORT_DIR / f"overdue_books_{date.today():%Y%m%d}.{ext}"),
                "PDF Files (*.pdf)" if fmt == "pdf" else "Excel Files (*.xlsx)",
            )
            if not chosen:
                return
            df = pd.DataFrame([
                {
                    "Student Name": r["member_name"],
                    "Student ID": r["member_code"],
                    "Book Title": r["title"],
                    "Issue Date": str(r["issue_date"]),
                    "Due Date": str(r["due_date"]),
                    "Days Overdue": r["overdue_days"],
                    "Fine": f"{float(r['fine']):.2f}",
                    "Contact": r["contact_info"],
                    "Status": r["status"],
                }
                for r in self._filtered_overdue
            ])
            summary = [f"Overdue Books: {len(df)}"]
            if fmt == "pdf":
                export_pdf(df, chosen, "LibriQ Overdue Books Report", summary)
            else:
                export_excel(df, chosen, "LibriQ Overdue Books Report", summary)
            show_info(self, "Export Complete", f"Saved overdue report to:\n{chosen}")
        except Exception as exc:
            handle_exception(self, exc)
