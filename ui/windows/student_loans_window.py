"""Student Active Loans screen: tracks current borrowed books and dues."""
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

from config import settings
from services.container import AppContext
from ui.dialogs.message import handle_exception
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

COLUMNS = [
    ("copy_code", "Barcode"),
    ("title", "Book Title"),
    ("issue_date", "Issue Date"),
    ("due_date", "Due Date"),
    ("overdue_days", "Overdue Days"),
    ("fine", "Accrued Fine"),
    ("status", "Status"),
]


class StudentLoansWindow(BasePage):
    """View active books currently borrowed by this student."""

    def __init__(self, ctx: AppContext, current_user: object = None):
        super().__init__(
            "My Issued Books",
            "View your currently checked out books, track remaining days, and avoid overdue fines.",
            scrollable=False,
        )
        self.ctx = ctx
        self.current_user = current_user
        self.member_id: int | None = None
        self._resolve_member()

        # Summary Banner
        self.summary_card = QFrame()
        self.summary_card.setObjectName("card")
        s_layout = QHBoxLayout(self.summary_card)
        s_layout.setContentsMargins(16, 12, 16, 12)

        self.lbl_summary = QLabel("Loading your loans...")
        self.lbl_summary.setStyleSheet("font-weight: 600; color: #0f172a; font-size: 9.5pt;")
        s_layout.addWidget(self.lbl_summary)
        s_layout.addStretch()

        btn_refresh = QPushButton("Refresh")
        set_kind(btn_refresh, "secondary")
        btn_refresh.setIcon(get_icon("refresh", color="#1e293b", size=15))
        btn_refresh.clicked.connect(self.refresh)
        s_layout.addWidget(btn_refresh)
        self.root.addWidget(self.summary_card)

        # Table
        self.table = DataTable(COLUMNS, "You have no active books issued right now.")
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
            self.lbl_summary.setText("Student membership profile not loaded.")
            return

        try:
            summary = self.ctx.members.get_member_summary(self.member_id)
            all_loans = summary.get("loans", [])
            active_loans = [l for l in all_loans if l.get("returned_date") is None]

            overdue_cnt = sum(1 for l in active_loans if l.get("status") == "Overdue")
            status_txt = f"{len(active_loans)} of {settings.MAX_ACTIVE_LOANS_PER_MEMBER} active loan(s)"
            if overdue_cnt > 0:
                status_txt += f" • ⚠️ {overdue_cnt} book(s) are OVERDUE"
            self.lbl_summary.setText(status_txt)

            self.table.set_rows(active_loans)
        except Exception as exc:
            handle_exception(self, exc)

