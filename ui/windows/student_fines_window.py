"""Student Fines & Dues screen: fee ledger and payment history."""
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
from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

COLUMNS = [
    ("id", "Transaction #"),
    ("title", "Book Title"),
    ("due_date", "Due Date"),
    ("returned_date", "Returned Date"),
    ("overdue_days", "Overdue Days"),
    ("fine", "Fine Amount"),
    ("fine_status", "Status"),
    ("paid_date", "Paid Date"),
]


class StudentFinesWindow(BasePage):
    """View fine statements and payment status for the logged-in student."""

    def __init__(self, ctx: AppContext, current_user: object = None):
        super().__init__(
            "My Fines",
            "Review overdue fines, payment records, and your current library account balance.",
            scrollable=False,
        )
        self.ctx = ctx
        self.current_user = current_user
        self.member_id: int | None = None
        self._resolve_member()

        # Balance KPI Cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(14)

        self.card_balance = self._create_kpi_card("Outstanding Dues", "₹0.00", "alert", "#059669")
        self.card_total = self._create_kpi_card("Total Fines Incurred", "₹0.00", "reports", "#0f172a")
        self.card_paid = self._create_kpi_card("Total Paid", "₹0.00", "user_check", "#0d9488")

        kpi_row.addWidget(self.card_balance)
        kpi_row.addWidget(self.card_total)
        kpi_row.addWidget(self.card_paid)
        self.root.addLayout(kpi_row)

        # Notice Card
        notice = QFrame()
        notice.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 10px 14px;"
        )
        n_layout = QHBoxLayout(notice)
        n_layout.setContentsMargins(0, 0, 0, 0)
        n_icon = QLabel()
        n_icon.setPixmap(get_pixmap("help", color="#64748b", size=20))
        n_layout.addWidget(n_icon)
        n_txt = QLabel("Payment instructions: Fines can be cleared in cash or UPI at the circulation desk.")
        n_txt.setStyleSheet("color: #475569; font-size: 8.5pt;")
        n_layout.addWidget(n_txt, 1)

        btn_refresh = QPushButton("Refresh")
        set_kind(btn_refresh, "secondary")
        btn_refresh.setIcon(get_icon("refresh", color="#1e293b", size=14))
        btn_refresh.clicked.connect(self.refresh)
        n_layout.addWidget(btn_refresh)
        self.root.addWidget(notice)

        # Table
        self.table = DataTable(COLUMNS, "You have no outstanding or historical library fines.")
        self.root.addWidget(self.table, 1)

        self.refresh()

    def _create_kpi_card(self, title: str, value: str, icon_name: str, color: str) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        layout = QHBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        icon_frame = QFrame()
        icon_frame.setFixedSize(44, 44)
        icon_frame.setStyleSheet(
            f"background-color: {color}18; border: 1px solid {color}38; border-radius: 10px;"
        )
        ic_layout = QHBoxLayout(icon_frame)
        ic_layout.setContentsMargins(0, 0, 0, 0)
        ic_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_pixmap(icon_name, color=color, size=22))
        icon_lbl.setStyleSheet("border: none; background: transparent;")
        ic_layout.addWidget(icon_lbl)
        layout.addWidget(icon_frame)

        col = QVBoxLayout()
        col.setSpacing(2)
        lbl_val = QLabel(value)
        lbl_val.setStyleSheet(f"font-size: 16pt; font-weight: 800; color: {color};")
        lbl_title = QLabel(title)
        lbl_title.setStyleSheet("font-size: 9pt; color: #475569; font-weight: 600;")
        col.addWidget(lbl_val)
        col.addWidget(lbl_title)
        layout.addLayout(col, 1)

        card._val_label = lbl_val
        return card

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
            unpaid = summary.get("unpaid_fines", 0.0)
            total = summary.get("total_fines", 0.0)
            paid = summary.get("paid_fines", 0.0)

            unpaid_color = "#dc2626" if unpaid > 0 else "#059669"
            self.card_balance._val_label.setText(f"₹{unpaid:.2f}")
            self.card_balance._val_label.setStyleSheet(f"font-size: 16pt; font-weight: 800; color: {unpaid_color};")

            self.card_total._val_label.setText(f"₹{total:.2f}")
            self.card_paid._val_label.setText(f"₹{paid:.2f}")

            fines = self.ctx.circulation.list_fines(member_id=self.member_id)
            self.table.set_rows(fines)
        except Exception as exc:
            handle_exception(self, exc)

