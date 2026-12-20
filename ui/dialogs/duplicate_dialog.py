"""Shows possible duplicate records and lets the user decide what to do (Poka-Yoke)."""
from __future__ import annotations

from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout)

from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind
from ui.widgets.data_table import DataTable

CANCEL, ADD_ANYWAY = "cancel", "add_anyway"


class DuplicateDialog(QDialog):
    """``rows`` are dictionaries containing the key 'reason' plus the columns to display."""

    def __init__(self, parent, title: str, message: str, columns: list[tuple[str, str]], rows: list[dict],
                 allow_override: bool):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(800, 400)
        self.choice = CANCEL

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        # Warning Callout Banner
        banner = QFrame()
        banner.setStyleSheet(
            "background-color: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; padding: 10px 14px;"
        )
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(4, 4, 4, 4)
        b_layout.setSpacing(10)

        warn_icon = QLabel()
        warn_icon.setPixmap(get_pixmap("alert", color="#d97706", size=24))
        b_layout.addWidget(warn_icon)

        label = QLabel(f"<b>Poka-Yoke Duplicate Prevention:</b><br>{message}")
        label.setStyleSheet("color: #92400e; font-size: 9.5pt;")
        label.setWordWrap(True)
        b_layout.addWidget(label, 1)
        layout.addWidget(banner)

        # Table showing matching existing records
        table = DataTable([("reason", "Why It Matches")] + columns)
        table.set_rows(rows)
        layout.addWidget(table, 1)

        # Action Buttons (Cancel is default to prevent accidental additions)
        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("Cancel — Do Not Add")
        cancel.setIcon(get_icon("clear", color="#ffffff", size=14))
        set_kind(cancel, "navy")
        cancel.setDefault(True)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)

        if allow_override:
            override = QPushButton("Different Work — Add Anyway")
            set_kind(override, "secondary")
            override.setIcon(get_icon("add", color="#1e293b", size=14))
            override.clicked.connect(self._add_anyway)
            buttons.addWidget(override)

        layout.addLayout(buttons)

    def _add_anyway(self) -> None:
        self.choice = ADD_ANYWAY
        self.accept()
