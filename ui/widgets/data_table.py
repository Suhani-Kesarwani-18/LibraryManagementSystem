"""Read-only table with enhanced readability, empty-state message and status styling."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QLabel, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ui.icons import get_pixmap


def _text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%d-%b-%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d-%b-%Y")
    if isinstance(value, Decimal):
        return f"{value:.2f}"
    return str(value)


_STATUS_COLORS = {
    "AVAILABLE": QColor("#059669"),
    "ACTIVE": QColor("#059669"),
    "ISSUED": QColor("#0284c7"),
    "OVERDUE": QColor("#dc2626"),
    "LOST": QColor("#dc2626"),
    "INACTIVE": QColor("#64748b"),
    "WITHDRAWN": QColor("#64748b"),
    "SUSPENDED": QColor("#d97706"),
    "PAID": QColor("#059669"),
    "UNPAID": QColor("#dc2626"),
    "WAIVED": QColor("#d97706"),
    "NONE": QColor("#64748b"),
    "PENDING": QColor("#d97706"),
    "NOTIFIED": QColor("#0284c7"),
    "FULFILLED": QColor("#059669"),
    "CANCELLED": QColor("#64748b"),
}

_CENTER_KEYS = {"book_code", "member_code", "copy_code", "status", "condition", "issue_date",
                "due_date", "returned_date", "overdue_days", "fine", "total_copies",
                "available_copies", "publication_year", "isbn", "entity_type", "entity_ref"}


class DataTable(QWidget):
    """columns = [(dict_key, 'Header text'), ...]; rows are dictionaries."""
    selection_changed = Signal()

    def __init__(self, columns: list[tuple[str, str]], empty_message: str = "No records to show.", parent=None):
        super().__init__(parent)
        self.columns = columns
        self._rows: list[dict] = []

        self.table = QTableWidget(0, len(columns))
        self.table.setHorizontalHeaderLabels([header for _, header in columns])
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(True)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setHighlightSections(False)
        self.table.itemSelectionChanged.connect(self.selection_changed.emit)

        # Enhanced empty state container
        self.empty_container = QWidget()
        empty_layout = QVBoxLayout(self.empty_container)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.setSpacing(10)

        self._empty_icon = QLabel()
        self._empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_icon.setPixmap(get_pixmap("search", color="#94a3b8", size=36))
        empty_layout.addWidget(self._empty_icon)

        self.empty_label = QLabel(empty_message)
        self.empty_label.setObjectName("emptyState")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setWordWrap(True)
        empty_layout.addWidget(self.empty_label)

        self.stack = QStackedWidget()
        self.stack.addWidget(self.table)
        self.stack.addWidget(self.empty_container)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.stack)

    def set_columns(self, columns: list[tuple[str, str]]) -> None:
        """Change the columns (used by the Reports preview, where every report differs)."""
        self.columns = columns
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels([header for _, header in columns])

    def set_rows(self, rows: list[dict], empty_message: str | None = None) -> None:
        self._rows = list(rows)
        if empty_message:
            self.empty_label.setText(empty_message)
        self.table.setRowCount(len(rows))

        bold_font = QFont()
        bold_font.setBold(True)

        for r, row in enumerate(rows):
            for c, (key, _) in enumerate(self.columns):
                raw_val = row.get(key)
                text = _text(raw_val)
                item = QTableWidgetItem(text)

                # Center align codes, numbers, dates and status
                if key in _CENTER_KEYS:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                else:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

                # Status color coding
                if key in ("status", "fine_status") and text.upper() in _STATUS_COLORS:
                    item.setForeground(_STATUS_COLORS[text.upper()])
                    item.setFont(bold_font)

                self.table.setItem(r, c, item)

        self.table.resizeColumnsToContents()
        # Keep sensible minimum column widths
        for c in range(len(self.columns)):
            current_width = self.table.columnWidth(c)
            if current_width < 80:
                self.table.setColumnWidth(c, 80)

        self.stack.setCurrentIndex(0 if rows else 1)

    def selected_row(self) -> dict | None:
        index = self.table.currentRow()
        if index < 0 or index >= len(self._rows) or not self.table.selectedItems():
            return None
        return self._rows[index]

    def row_count(self) -> int:
        return len(self._rows)
