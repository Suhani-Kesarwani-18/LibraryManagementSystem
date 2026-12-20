"""Student Reservations screen: inspect active holds and cancel requests."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from services.container import AppContext
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

COLUMNS = [
    ("id", "Hold #"),
    ("book_code", "Book ID"),
    ("title", "Book Title"),
    ("author", "Author"),
    ("reservation_date", "Date Placed"),
    ("status", "Hold Status"),
]


class StudentReservationsWindow(BasePage):
    """View and manage hold requests for the logged-in student."""

    def __init__(self, ctx: AppContext, current_user: object = None):
        super().__init__(
            "My Reservations",
            "Track your book reservation holds and review when copies are ready for pickup.",
            scrollable=False,
        )
        self.ctx = ctx
        self.current_user = current_user
        self.member_id: int | None = None
        self._resolve_member()

        # Top Bar
        bar = QFrame()
        bar.setObjectName("card")
        b_layout = QHBoxLayout(bar)
        b_layout.setContentsMargins(12, 10, 12, 10)
        b_layout.setSpacing(10)

        lbl = QLabel("Status:")
        lbl.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All", "PENDING", "NOTIFIED", "FULFILLED", "CANCELLED"])
        self.status_filter.currentIndexChanged.connect(self.refresh)

        b_layout.addWidget(lbl)
        b_layout.addWidget(self.status_filter)
        b_layout.addStretch()

        self.btn_cancel = QPushButton("Cancel Selected Hold")
        set_kind(self.btn_cancel, "danger")
        self.btn_cancel.setIcon(get_icon("delete", color="#ffffff", size=15))
        self.btn_cancel.clicked.connect(self.cancel_hold)
        b_layout.addWidget(self.btn_cancel)

        btn_refresh = QPushButton("Refresh")
        set_kind(btn_refresh, "secondary")
        btn_refresh.setIcon(get_icon("refresh", color="#1e293b", size=15))
        btn_refresh.clicked.connect(self.refresh)
        b_layout.addWidget(btn_refresh)

        self.root.addWidget(bar)

        # Table
        self.table = DataTable(COLUMNS, "You have no reservation holds matching the filter.")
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
            status = self.status_filter.currentText()
            rows = self.ctx.reservations.list_reservations(status=status, member_id=self.member_id)
            self.table.set_rows(rows)
        except Exception as exc:
            handle_exception(self, exc)

    def cancel_hold(self) -> None:
        row = self.table.selected_row()
        if not row:
            show_warning(self, "No selection", "Please select a reservation to cancel.")
            return

        if row.get("status") in ["FULFILLED", "CANCELLED"]:
            show_warning(self, "Cannot cancel", f"This hold is already {row.get('status')}.")
            return

        if not confirm(self, "Cancel Hold", f"Cancel your reservation for '{row.get('title')}'?",
                       yes_text="Yes, cancel", dangerous=True):
            return

        try:
            self.ctx.reservations.cancel_reservation(row["id"], member_id=self.member_id)
            show_info(self, "Hold Cancelled", f"Your reservation for '{row.get('title')}' has been cancelled.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

