"""Librarian Fine & Overdue Management screen."""
from __future__ import annotations

from datetime import date

from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
)

from config import settings
from services.container import AppContext
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.widgets.stat_card import StatCard
from ui.windows.base_page import BasePage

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

OVERDUE_COLUMNS = [
    ("id", "Txn ID"),
    ("member_code", "Student ID"),
    ("member_name", "Student Name"),
    ("book_code", "Book ID"),
    ("copy_code", "Copy"),
    ("title", "Book Title"),
    ("due_date", "Due Date"),
    ("overdue_days", "Overdue Days"),
    ("fine", "Accrued Fine"),
]


class LibrarianFinesWindow(BasePage):
    """Manage overdue loan tracking, fine ledger visibility, and verified payment recording."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Fine & Overdue Management",
            f"Track overdue loans and fine settlements under institutional rules "
            f"({settings.CURRENCY_SYMBOL}{settings.FINE_PER_DAY}/day, max {settings.CURRENCY_SYMBOL}{settings.FINE_MAX}).",
            scrollable=False,
        )
        self.ctx = ctx

        # ---- Summary Cards ---------------------------------------------------
        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)
        self.card_overdue = StatCard("Overdue Books")
        self.card_unpaid = StatCard("Outstanding fines")
        self.card_paid = StatCard("Collected fines")
        cards_row.addWidget(self.card_overdue)
        cards_row.addWidget(self.card_unpaid)
        cards_row.addWidget(self.card_paid)
        self.root.addLayout(cards_row)

        # ---- Filter & Payment Bar --------------------------------------------
        bar_card = QFrame()
        bar_card.setObjectName("card")
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(12, 10, 12, 10)
        bar.setSpacing(10)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Filter by Student ID, Student Name, or Book Title...")
        self.search_edit.textChanged.connect(self.refresh)

        bar.addWidget(self.search_edit, 1)
        bar.addWidget(QLabel("Payment Status:"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(["All", "UNPAID", "PAID", "WAIVED"])
        self.status_combo.currentIndexChanged.connect(self.refresh)
        bar.addWidget(self.status_combo)

        btn_pay = QPushButton("Record Verified Payment")
        set_kind(btn_pay, "success")
        btn_pay.setIcon(get_icon("check", color="#ffffff", size=14))
        btn_pay.clicked.connect(self.pay_selected)

        btn_refresh = QPushButton("Refresh")
        set_kind(btn_refresh, "secondary")
        btn_refresh.setIcon(get_icon("refresh", color="#1e293b", size=14))
        btn_refresh.clicked.connect(self.refresh)

        bar.addWidget(btn_pay)
        bar.addWidget(btn_refresh)
        self.root.addWidget(bar_card)

        # ---- Tabs: Fine Ledger & Overdue Records -----------------------------
        self.tabs = QTabWidget()
        self.fines_table = DataTable(FINE_COLUMNS, "No fine records match the current filter.")
        self.overdue_table = DataTable(OVERDUE_COLUMNS, "No active overdue loans right now.")
        self.tabs.addTab(self.fines_table, get_icon("alert", color="#dc2626", size=15), "Fine Records & Payments")
        self.tabs.addTab(self.overdue_table, get_icon("circulation", color="#d97706", size=15), "Active Overdue Loans")
        self.root.addWidget(self.tabs, 1)

        self.refresh()

    def refresh(self) -> None:
        try:
            all_fines = self.ctx.circulation.list_fines(status_filter="All")
            overdue = self.ctx.circulation.overdue_loans()
        except Exception as exc:
            handle_exception(self, exc)
            return

        unpaid_total = sum(float(r.get("fine") or 0) for r in all_fines if r.get("fine_status") == "UNPAID")
        paid_total = sum(float(r.get("fine") or 0) for r in all_fines if r.get("fine_status") == "PAID")
        self.card_overdue.set_value(len(overdue))
        self.card_unpaid.set_value(f"{settings.CURRENCY_SYMBOL}{unpaid_total:.2f}")
        self.card_paid.set_value(f"{settings.CURRENCY_SYMBOL}{paid_total:.2f}")

        status_f = self.status_combo.currentText()
        q = self.search_edit.text().strip().lower()
        filtered_fines = [
            r for r in all_fines
            if (status_f == "All" or str(r.get("fine_status", "")).upper() == status_f)
            and (
                not q
                or q in r["member_code"].lower()
                or q in r["member_name"].lower()
                or q in r["title"].lower()
            )
        ]
        filtered_overdue = [
            r for r in overdue
            if not q or q in r["member_code"].lower() or q in r["member_name"].lower() or q in r["title"].lower()
        ]
        self.fines_table.set_rows(filtered_fines)
        self.overdue_table.set_rows(filtered_overdue)

    def pay_selected(self) -> None:
        row = self.fines_table.selected_row()
        if not row:
            show_info(self, "Select Fine Record", "Select a fine record from the Fine Records tab first.")
            return
        if row.get("returned_date") is None:
            show_warning(
                self,
                "Book Not Returned Yet",
                "Return the overdue book first via Return Book so the final fine is locked before recording payment.",
            )
            return
        if row.get("fine_status") in ("PAID", "WAIVED"):
            show_info(self, "Already Settled", f"Transaction #{row['id']} is already {row.get('fine_status')}.")
            return
        if not confirm(
            self,
            "Confirm Fine Payment",
            f"Record verified payment of {settings.CURRENCY_SYMBOL}{row['fine']:.2f} from {row['member_name']} ({row['member_code']})?",
            f"Transaction #{row['id']} | Book: '{row['title']}' | Payment Date: {date.today():%d-%b-%Y}",
            yes_text="Record Payment",
        ):
            return
        try:
            res = self.ctx.circulation.pay_fine(row["id"])
            show_info(
                self,
                "Payment Recorded",
                f"Payment of {settings.CURRENCY_SYMBOL}{res['fine_amount']:.2f} recorded for Txn #{res['transaction_id']}.",
            )
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)
