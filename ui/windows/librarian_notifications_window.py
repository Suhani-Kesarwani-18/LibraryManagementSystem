"""Librarian Notifications & Operational Alerts screen."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton

from services.container import AppContext
from ui.dialogs.message import handle_exception
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

ALERT_COLUMNS = [
    ("severity", "Severity"),
    ("category", "Alert Category"),
    ("ref", "Reference"),
    ("title", "Alert Summary"),
    ("details", "Operational Details"),
    ("date", "Date"),
]


class LibrarianNotificationsWindow(BasePage):
    """Deduplicated live alerts for due dates, overdue loans, reservations, low stock, limits, and errors."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Notifications & Operational Alerts",
            "Automated Poka-Yoke monitoring of due dates, overdue books, pending holds, low stock, limits, and rejected operations.",
            scrollable=False,
        )
        self.ctx = ctx

        bar_card = QFrame()
        bar_card.setObjectName("card")
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(12, 10, 12, 10)
        bar.setSpacing(10)

        bar.addWidget(QLabel("Alert Category:"))
        self.cat_combo = QComboBox()
        self.cat_combo.addItems([
            "All",
            "Overdue Book",
            "Due Soon",
            "Pending Reservation",
            "Low Availability",
            "Borrowing Limit",
            "Unsuccessful Transaction",
            "Validation / DB Alert",
        ])
        self.cat_combo.currentIndexChanged.connect(self.refresh)
        bar.addWidget(self.cat_combo)

        self.count_lbl = QLabel("")
        self.count_lbl.setStyleSheet("color: #0f766e; font-weight: 600;")
        bar.addWidget(self.count_lbl, 1)

        btn_refresh = QPushButton("Refresh Alerts")
        set_kind(btn_refresh, "secondary")
        btn_refresh.setIcon(get_icon("refresh", color="#1e293b", size=14))
        btn_refresh.clicked.connect(self.refresh)
        bar.addWidget(btn_refresh)
        self.root.addWidget(bar_card)

        self.table = DataTable(ALERT_COLUMNS, "All systems clear — no operational alerts right now.")
        self.root.addWidget(self.table, 1)

        self.refresh()

    def refresh(self) -> None:
        try:
            alerts = self.ctx.dashboard.librarian_alerts()
        except Exception as exc:
            handle_exception(self, exc)
            return

        cat = self.cat_combo.currentText()
        if cat != "All":
            alerts = [a for a in alerts if a["category"] == cat]
        self.count_lbl.setText(f"{len(alerts)} active alert(s) detected from live database")
        self.table.set_rows(alerts)
