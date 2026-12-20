"""Catalog Manager Activity History screen: immutable log of supplies, catalogue edits, and circulation."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton

from services.container import AppContext
from ui.dialogs.message import handle_exception
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

COLUMNS = [
    ("id", "Log ID"),
    ("timestamp", "Date & Time"),
    ("event_type", "Action Type"),
    ("entity_type", "Entity"),
    ("entity_ref", "Reference"),
    ("user_id", "Operator ID"),
    ("result", "Result"),
    ("description", "Activity Description"),
]


class CatalogActivityWindow(BasePage):
    """Read-only activity & audit log viewer for Catalog Manager operations."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Activity History",
            "Immutable audit trail of book supplies, catalogue updates, issue/return events, and blocked errors.",
            scrollable=False,
        )
        self.ctx = ctx

        bar_card = QFrame()
        bar_card.setObjectName("card")
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(10, 8, 10, 8)
        bar.setSpacing(8)

        self.q_edit = QLineEdit()
        self.q_edit.setPlaceholderText("Search by action type, book ID, student ID, supply ID, or operator...")
        self.q_edit.textChanged.connect(self.refresh)

        self.type_combo = QComboBox()
        self.type_combo.addItems([
            "All",
            "BOOK_ISSUED",
            "BOOK_RETURNED",
            "SUPPLY_RECORDED",
            "SUPPLY_VERIFIED",
            "BOOK_CREATED",
            "BOOK_UPDATED",
            "COPIES_ADDED",
            "UNAUTHORIZED_ACCESS",
        ])
        self.type_combo.currentIndexChanged.connect(self.refresh)

        btn_refresh = QPushButton("Refresh")
        set_kind(btn_refresh, "secondary")
        btn_refresh.setIcon(get_icon("refresh", color="#1e293b", size=14))
        btn_refresh.clicked.connect(self.refresh)

        bar.addWidget(self.q_edit, 1)
        bar.addWidget(QLabel("Action:"))
        bar.addWidget(self.type_combo)
        bar.addWidget(btn_refresh)
        self.root.addWidget(bar_card)

        self.table = DataTable(COLUMNS, "No matching activity records.")
        self.root.addWidget(self.table, 1)
        self.refresh()

    def refresh(self) -> None:
        try:
            rows = self.ctx.audit.search_activities(
                keyword=self.q_edit.text().strip(),
                event_type=self.type_combo.currentText(),
                limit=500,
            )
            self.table.set_rows(rows)
        except Exception as exc:
            handle_exception(self, exc)
