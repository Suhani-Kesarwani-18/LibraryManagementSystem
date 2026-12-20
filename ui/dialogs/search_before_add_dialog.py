"""'Search before add': lets the user look for an existing record before creating a new one (Poka-Yoke)."""
from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout)

from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind
from ui.widgets.autocomplete import AutoCompleteLineEdit
from ui.widgets.data_table import DataTable


class SearchBeforeAddDialog(QDialog):
    """Accepted (exec() returns True) only when the user chooses 'Not found - continue adding'."""

    def __init__(self, parent, title: str, hint: str, search: Callable[[str], list[dict]],
                 suggest: Callable[[str], list[str]], columns: list[tuple[str, str]], initial_text: str = ""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(840, 460)
        self._search = search

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        # Guidance Banner
        banner = QFrame()
        banner.setStyleSheet(
            "background-color: #f0fdfa; border: 1px solid #99f6e4; border-radius: 8px; padding: 10px 14px;"
        )
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(4, 4, 4, 4)
        b_layout.setSpacing(10)

        info_icon = QLabel()
        info_icon.setPixmap(get_pixmap("search", color="#0d9488", size=22))
        b_layout.addWidget(info_icon)

        hint_label = QLabel(f"<b>Poka-Yoke Verification:</b><br>{hint}")
        hint_label.setStyleSheet("color: #0f766e; font-size: 9.5pt;")
        hint_label.setWordWrap(True)
        b_layout.addWidget(hint_label, 1)
        layout.addWidget(banner)

        # Search Query Bar
        search_card = QFrame()
        search_card.setObjectName("card")
        row = QHBoxLayout(search_card)
        row.setContentsMargins(10, 8, 10, 8)
        row.setSpacing(8)

        self.query = AutoCompleteLineEdit(
            suggest,
            placeholder="Type to search existing records (ISBN, title, author, ID, name, email, or mobile)..."
        )
        self.query.setText(initial_text)
        self.query.returnPressed.connect(self.run_search)

        go = QPushButton("Search")
        go.setIcon(get_icon("search", color="#ffffff", size=15))
        go.clicked.connect(self.run_search)

        row.addWidget(self.query, 1)
        row.addWidget(go)
        layout.addWidget(search_card)

        # Table of existing records
        self.table = DataTable(columns, "No existing record matches. It is safe to continue adding.")
        layout.addWidget(self.table, 1)

        self.status = QLabel("")
        self.status.setStyleSheet("color: #64748b; font-size: 9pt;")
        layout.addWidget(self.status)

        # Action Buttons
        buttons = QHBoxLayout()
        buttons.addStretch()

        cancel = QPushButton("Found It — Cancel Adding")
        set_kind(cancel, "navy")
        cancel.setIcon(get_icon("clear", color="#ffffff", size=14))
        cancel.setDefault(True)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel)

        proceed = QPushButton("Not Found — Continue Adding")
        set_kind(proceed, "success")
        proceed.setIcon(get_icon("add", color="#ffffff", size=14))
        proceed.clicked.connect(self.accept)
        buttons.addWidget(proceed)

        layout.addLayout(buttons)
        self.run_search()

    def run_search(self) -> None:
        text = self.query.text().strip()
        if not text:
            self.table.set_rows([], "Type an ISBN, title, author, ID, email, phone or name to search.")
            self.status.setText("")
            return
        rows = self._search(text)
        self.table.set_rows(rows)
        self.status.setText(f"{len(rows)} existing matching record(s) found in catalog." if rows else "No matches found.")
