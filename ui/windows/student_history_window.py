"""Student Borrowing History screen: complete past loan ledger."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from services.container import AppContext
from ui.dialogs.message import handle_exception
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

COLUMNS = [
    ("copy_code", "Barcode"),
    ("title", "Book Title"),
    ("issue_date", "Issued"),
    ("due_date", "Due Date"),
    ("returned_date", "Returned On"),
    ("overdue_days", "Overdue"),
    ("fine", "Fine Amount"),
    ("fine_status", "Fine Status"),
]


class StudentHistoryWindow(BasePage):
    """View past returned loans and library borrowing track record."""

    def __init__(self, ctx: AppContext, current_user: object = None):
        super().__init__(
            "Borrowing History",
            "Review your complete reading history and past returned loans.",
            scrollable=False,
        )
        self.ctx = ctx
        self.current_user = current_user
        self.member_id: int | None = None
        self._resolve_member()

        # Summary Bar
        bar = QFrame()
        bar.setObjectName("card")
        b_layout = QHBoxLayout(bar)
        b_layout.setContentsMargins(16, 12, 16, 12)

        self.lbl_stat = QLabel("Loading borrowing records...")
        self.lbl_stat.setStyleSheet("font-weight: 600; color: #0f172a; font-size: 9.5pt;")
        b_layout.addWidget(self.lbl_stat)
        b_layout.addStretch()

        btn_refresh = QPushButton("Refresh")
        set_kind(btn_refresh, "secondary")
        btn_refresh.setIcon(get_icon("refresh", color="#1e293b", size=15))
        btn_refresh.clicked.connect(self.refresh)
        b_layout.addWidget(btn_refresh)
        self.root.addWidget(bar)

        # Table
        self.table = DataTable(COLUMNS, "You have not completed any library loans yet.")
        self.root.addWidget(self.table, 1)

        self.refresh()

    def _resolve_member(self) -> None:
        user_id = getattr(self.current_user, "id", None) if self.current_user else None
        if not user_id and isinstance(self.current_user, dict):
            user_id = self.current_user.get("id")
        if user_id:
            m = self.ctx.members.get_by_user_id(user_id)
            if m:
                self.member_id = m["id"]

    def refresh(self) -> None:
        self._resolve_member()
        if not self.member_id:
            return

        try:
            summary = self.ctx.members.get_member_summary(self.member_id)
            all_loans = summary.get("loans", [])
            history_loans = [l for l in all_loans if l.get("returned_date") is not None]

            total = len(history_loans)
            overdue_cnt = sum(1 for l in history_loans if (l.get("overdue_days") or 0) > 0)
            self.lbl_stat.setText(f"Total Completed Loans: {total} book(s) • Returned Overdue: {overdue_cnt}")

            self.table.set_rows(history_loans)
        except Exception as exc:
            handle_exception(self, exc)

