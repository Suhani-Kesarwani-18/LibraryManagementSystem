"""Student Notifications screen: in-app notice inbox and alert management."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from services.container import AppContext
from ui.dialogs.message import handle_exception, show_info
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

COLUMNS = [
    ("title", "Notice"),
    ("message", "Message Details"),
    ("notification_type", "Type"),
    ("created_at", "Date & Time"),
    ("status", "Status"),
]


class StudentNotificationsWindow(BasePage):
    """View and manage system notices and due-date alerts."""

    def __init__(self, ctx: AppContext, current_user: object = None):
        super().__init__(
            "Notifications",
            "Review reservation pickup alerts, due date notices, and library circulars.",
            scrollable=False,
        )
        self.ctx = ctx
        self.current_user = current_user
        self.user_id: int | None = None
        self._resolve_user()

        # Top Control Bar
        bar = QFrame()
        bar.setObjectName("card")
        b_layout = QHBoxLayout(bar)
        b_layout.setContentsMargins(12, 10, 12, 10)
        b_layout.setSpacing(12)

        self.chk_unread_only = QCheckBox("Show unread only")
        self.chk_unread_only.stateChanged.connect(self.refresh)
        b_layout.addWidget(self.chk_unread_only)
        b_layout.addStretch()

        self.btn_mark_read = QPushButton("Mark Selected as Read")
        set_kind(self.btn_mark_read, "secondary")
        self.btn_mark_read.setIcon(get_icon("check", color="#1e293b", size=15))
        self.btn_mark_read.clicked.connect(self.mark_read)
        b_layout.addWidget(self.btn_mark_read)

        self.btn_mark_all = QPushButton("Mark All as Read")
        set_kind(self.btn_mark_all, "secondary")
        self.btn_mark_all.setIcon(get_icon("user_check", color="#1e293b", size=15))
        self.btn_mark_all.clicked.connect(self.mark_all_read)
        b_layout.addWidget(self.btn_mark_all)

        btn_refresh = QPushButton("Refresh")
        set_kind(btn_refresh, "secondary")
        btn_refresh.setIcon(get_icon("refresh", color="#1e293b", size=15))
        btn_refresh.clicked.connect(self.refresh)
        b_layout.addWidget(btn_refresh)

        self.root.addWidget(bar)

        # Table
        self.table = DataTable(COLUMNS, "You have no notifications in your inbox.")
        self.table.table.doubleClicked.connect(lambda _: self.read_notice())
        self.root.addWidget(self.table, 1)

        self.refresh()

    def _resolve_user(self) -> None:
        self.user_id = getattr(self.current_user, "id", None) if self.current_user else None
        if not self.user_id and isinstance(self.current_user, dict):
            self.user_id = self.current_user.get("id")

    def refresh(self) -> None:
        self._resolve_user()
        if not self.user_id:
            return

        try:
            unread_only = self.chk_unread_only.isChecked()
            rows = self.ctx.notifications.list_for_user(self.user_id, unread_only=unread_only)
            self.table.set_rows(rows)
        except Exception as exc:
            handle_exception(self, exc)

    def read_notice(self) -> None:
        row = self.table.selected_row()
        if not row:
            return
        show_info(self, row.get("title", "Notice"), row.get("message", ""))
        if not row.get("is_read") and self.user_id:
            self.ctx.notifications.mark_as_read(row["id"], self.user_id)
            self.refresh()

    def mark_read(self) -> None:
        row = self.table.selected_row()
        if not row or not self.user_id:
            return
        self.ctx.notifications.mark_as_read(row["id"], self.user_id)
        self.refresh()

    def mark_all_read(self) -> None:
        if not self.user_id:
            return
        cnt = self.ctx.notifications.mark_all_read(self.user_id)
        if cnt > 0:
            show_info(self, "Inbox Updated", f"{cnt} notification(s) marked as read.")
        self.refresh()

