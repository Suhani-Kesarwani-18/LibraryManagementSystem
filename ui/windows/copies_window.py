"""Physical Book Copies management screen: inventory tracking by copy barcode."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPushButton,
)

from config import settings
from services.container import AppContext
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

COLUMNS = [
    ("copy_code", "Copy Barcode"),
    ("book_code", "Book ID"),
    ("title", "Book Title"),
    ("author", "Author"),
    ("category", "Category"),
    ("condition", "Condition"),
    ("status", "Status"),
]


class PhysicalCopiesWindow(BasePage):
    """Manage physical inventory copies, conditions, and shelf statuses."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Physical Book Copies",
            "Track individual barcoded copies, update physical condition, and manage LOST/WITHDRAWN status.",
            scrollable=False,
        )
        self.ctx = ctx

        bar_card = QFrame()
        bar_card.setObjectName("card")
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(12, 10, 12, 10)
        bar.setSpacing(8)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Filter by copy barcode, book ID, or title...")
        self.search_edit.returnPressed.connect(self.refresh)

        lbl_status = QLabel("Status:")
        lbl_status.setStyleSheet("color: #475569; font-weight: 600; font-size: 9pt;")
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All"] + settings.COPY_STATUSES)
        self.status_filter.currentIndexChanged.connect(self.refresh)

        btn_search = QPushButton("Search")
        btn_search.setIcon(get_icon("search", color="#ffffff", size=14))
        btn_search.clicked.connect(self.refresh)

        btn_cond = QPushButton("Update Condition")
        set_kind(btn_cond, "secondary")
        btn_cond.setIcon(get_icon("edit", color="#1e293b", size=14))
        btn_cond.clicked.connect(self._update_condition)

        btn_stat = QPushButton("Update Status")
        set_kind(btn_stat, "secondary")
        btn_stat.setIcon(get_icon("refresh", color="#1e293b", size=14))
        btn_stat.clicked.connect(self._update_status)

        bar.addWidget(self.search_edit, 2)
        bar.addWidget(lbl_status)
        bar.addWidget(self.status_filter)
        bar.addWidget(btn_search)
        bar.addWidget(btn_cond)
        bar.addWidget(btn_stat)
        self.root.addWidget(bar_card)

        self.table = DataTable(COLUMNS, "No physical book copies match your filter.")
        self.root.addWidget(self.table, 1)

        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 500;")
        self.root.addWidget(self.count_label)
        self.refresh()

    def refresh(self) -> None:
        try:
            rows = self.ctx.books.list_all_copies(
                query=self.search_edit.text(),
                status=self.status_filter.currentText(),
            )
            self.table.set_rows(rows)
            self.count_label.setText(f"{len(rows)} physical copy record(s) shown")
        except Exception as exc:
            handle_exception(self, exc)

    def _update_condition(self) -> None:
        row = self.table.selected_row()
        if not row:
            show_warning(self, "No Selection", "Please select a physical copy row first.")
            return
        cur_cond = row.get("condition", "Good")
        idx = settings.COPY_CONDITIONS.index(cur_cond) if cur_cond in settings.COPY_CONDITIONS else 1
        new_cond, ok = QInputDialog.getItem(
            self, "Update Physical Condition",
            f"Select condition for {row['copy_code']} ({row['title']}):",
            settings.COPY_CONDITIONS, idx, False,
        )
        if not ok:
            return
        try:
            self.ctx.books.update_copy(row["copy_code"], condition=new_cond)
            show_info(self, "Condition Updated", f"{row['copy_code']} marked as '{new_cond}'.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def _update_status(self) -> None:
        row = self.table.selected_row()
        if not row:
            show_warning(self, "No Selection", "Please select a physical copy row first.")
            return
        allowed = ["AVAILABLE", "LOST", "WITHDRAWN"]
        new_st, ok = QInputDialog.getItem(
            self, "Update Copy Status",
            f"Select shelf status for {row['copy_code']} (ISSUED is managed via circulation):",
            allowed, 0, False,
        )
        if not ok:
            return
        try:
            self.ctx.books.update_copy(row["copy_code"], status=new_st)
            show_info(self, "Status Updated", f"{row['copy_code']} status updated to {new_st}.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)
