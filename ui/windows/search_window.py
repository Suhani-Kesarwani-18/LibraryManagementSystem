"""Dedicated search screen for books and members with real-time auto-complete."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from config import settings
from services.container import AppContext
from ui.dialogs.message import handle_exception
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.autocomplete import AutoCompleteLineEdit
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

BOOK_COLUMNS = [("book_code", "Book ID"), ("isbn", "ISBN"), ("title", "Title"), ("author", "Author"),
                ("category", "Category"), ("publisher", "Publisher"), ("publication_year", "Year"),
                ("total_copies", "Copies"), ("available_copies", "Available")]
MEMBER_COLUMNS = [("member_code", "Member ID"), ("full_name", "Name"), ("email", "Email"), ("phone", "Phone"),
                  ("member_type", "Type"), ("status", "Status")]


class SearchWindow(BasePage):
    def __init__(self, ctx: AppContext):
        super().__init__(
            "Search Catalog & Patrons",
            "Full-text search across titles, authors, ISBNs, member IDs, emails, and contact numbers.",
            scrollable=False
        )
        self.ctx = ctx

        # Search Controls Card
        search_card = QFrame()
        search_card.setObjectName("card")
        bar = QHBoxLayout(search_card)
        bar.setContentsMargins(14, 12, 14, 12)
        bar.setSpacing(10)

        scope_label = QLabel("Scope:")
        scope_label.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.scope = QComboBox()
        self.scope.addItems(["Books", "Members"])
        self.scope.currentIndexChanged.connect(self._scope_changed)

        self.query = AutoCompleteLineEdit(
            self._suggest,
            placeholder="Type query (ISBN, title, author, member ID, name, email, or mobile)..."
        )
        self.query.returnPressed.connect(self.run_search)

        self.filter_a = QComboBox()
        self.filter_b = QComboBox()

        go = QPushButton("Search")
        go.setIcon(get_icon("search", color="#ffffff", size=15))
        go.clicked.connect(self.run_search)

        clear = QPushButton("Clear")
        set_kind(clear, "secondary")
        clear.setIcon(get_icon("clear", color="#1e293b", size=15))
        clear.clicked.connect(self._clear)

        bar.addWidget(scope_label)
        bar.addWidget(self.scope)
        bar.addWidget(self.query, 1)
        bar.addWidget(self.filter_a)
        bar.addWidget(self.filter_b)
        bar.addWidget(go)
        bar.addWidget(clear)
        self.root.addWidget(search_card)

        # Result Tables Stack
        self.stack = QStackedWidget()
        self.book_table = DataTable(BOOK_COLUMNS, "Type keywords above or use filters to find books.")
        self.member_table = DataTable(MEMBER_COLUMNS, "Type keywords above or use filters to find members.")
        self.stack.addWidget(self.book_table)
        self.stack.addWidget(self.member_table)
        self.root.addWidget(self.stack, 1)

        # Status & Count Bar
        status_bar = QWidget()
        s_layout = QHBoxLayout(status_bar)
        s_layout.setContentsMargins(0, 0, 0, 0)
        self.status = QLabel("")
        self.status.setStyleSheet("color: #475569; font-size: 9.5pt; font-weight: 500;")
        s_layout.addWidget(self.status)
        s_layout.addStretch()
        self.root.addWidget(status_bar)

        self._scope_changed()

    def _suggest(self, text: str) -> list[str]:
        if self.scope.currentIndex() == 0:
            return self.ctx.search.suggest_book_terms(text)
        return self.ctx.search.suggest_member_terms(text)

    def _scope_changed(self) -> None:
        books = self.scope.currentIndex() == 0
        self.filter_a.clear()
        self.filter_b.clear()
        self.filter_a.addItems(["All Categories" if books else "All Types"] +
                               (settings.BOOK_CATEGORIES if books else settings.MEMBER_TYPES))
        self.filter_b.addItems(["All Statuses", "Available", "Not available"] if books
                               else ["All Statuses"] + settings.MEMBERSHIP_STATUSES)
        self.stack.setCurrentIndex(0 if books else 1)
        self.run_search()

    def _clear(self) -> None:
        self.query.clear()
        self.filter_a.setCurrentIndex(0)
        self.filter_b.setCurrentIndex(0)
        self.run_search()

    def _clean_filter(self, combo: QComboBox) -> str:
        txt = combo.currentText()
        if txt.startswith("All"):
            return "All"
        return txt

    def run_search(self) -> None:
        text = self.query.text().strip()
        f_a = self._clean_filter(self.filter_a)
        f_b = self._clean_filter(self.filter_b)

        try:
            if self.scope.currentIndex() == 0:
                rows = self.ctx.search.search_books(text, f_a, f_b)
                table = self.book_table
            else:
                rows = self.ctx.search.search_members(text, f_a, f_b)
                table = self.member_table
        except Exception as exc:
            handle_exception(self, exc)
            return

        filtered = bool(text) or self.filter_a.currentIndex() > 0 or self.filter_b.currentIndex() > 0
        table.set_rows(
            rows,
            f"No matches found for '{text}'. Please check spelling or broaden filters." if filtered
            else "No records to display. Use the search input or filters above."
        )
        mode = "book(s)" if self.scope.currentIndex() == 0 else "member(s)"
        self.status.setText(f"Found {len(rows)} matching {mode}")

    def refresh(self) -> None:
        self.run_search()
