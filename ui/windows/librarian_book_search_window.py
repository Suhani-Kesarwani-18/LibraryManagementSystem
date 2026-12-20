"""Librarian Book Search screen: read-only catalog search, availability, and shelf details."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from config import settings
from services.container import AppContext
from ui.dialogs.message import handle_exception
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

BOOK_COLUMNS = [
    ("book_code", "Book ID"),
    ("isbn", "ISBN"),
    ("title", "Title"),
    ("author", "Author"),
    ("publisher", "Publisher"),
    ("category", "Category"),
    ("shelf_location", "Shelf Location"),
    ("total_copies", "Total Copies"),
    ("available_copies", "Available Copies"),
    ("issued_copies", "Issued Copies"),
    ("status", "Availability"),
]


class LibrarianBookSearchWindow(BasePage):
    """Read-only book search & live copy availability viewer (catalogue edits reserved for Admin)."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Book Search & Availability",
            "Search the library catalogue by Title, Author, ISBN, or Book ID and check real-time copy availability.",
            scrollable=False,
        )
        self.ctx = ctx

        # ---- Search & Filter Bar ---------------------------------------------
        card = QFrame()
        card.setObjectName("card")
        bar = QHBoxLayout(card)
        bar.setContentsMargins(12, 10, 12, 10)
        bar.setSpacing(10)

        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText("Search by Book ID, ISBN, Title, or Author...")
        self.query_edit.returnPressed.connect(self.refresh)

        bar.addWidget(QLabel("Category:"))
        self.cat_combo = QComboBox()
        self.cat_combo.addItems(["All"] + settings.BOOK_CATEGORIES)
        self.cat_combo.currentIndexChanged.connect(self.refresh)
        bar.addWidget(self.cat_combo)

        bar.addWidget(QLabel("Availability:"))
        self.avail_combo = QComboBox()
        self.avail_combo.addItems(["All", "Available", "Not available"])
        self.avail_combo.currentIndexChanged.connect(self.refresh)
        bar.addWidget(self.avail_combo)

        btn_search = QPushButton("Search")
        btn_search.setIcon(get_icon("search", color="#ffffff", size=14))
        btn_search.clicked.connect(self.refresh)

        btn_reset = QPushButton("Reset")
        set_kind(btn_reset, "secondary")
        btn_reset.setIcon(get_icon("reset", color="#1e293b", size=14))
        btn_reset.clicked.connect(self._reset)

        bar.insertWidget(0, self.query_edit, 1)
        bar.addWidget(btn_search)
        bar.addWidget(btn_reset)
        self.root.addWidget(card)

        # ---- Catalogue Results Table -----------------------------------------
        self.table = DataTable(BOOK_COLUMNS, "No matching books found.")
        self.table.selection_changed.connect(self._on_selected)
        self.root.addWidget(self.table, 1)

        # ---- Selected Book Details Card (Read-Only) --------------------------
        details_box = QGroupBox("Selected Book Details (Read-Only Inventory View)")
        form = QFormLayout(details_box)
        form.setSpacing(4)
        self.lbl_title = QLabel("Select a book row above to inspect copy counts and shelf details.")
        self.lbl_meta = QLabel("—")
        self.lbl_copies = QLabel("—")
        self.lbl_shelf = QLabel("—")
        for cap, w in (
            ("Book:", self.lbl_title),
            ("Author / ISBN / Category:", self.lbl_meta),
            ("Copy Breakdown:", self.lbl_copies),
            ("Shelf Location:", self.lbl_shelf),
        ):
            w.setStyleSheet("color: #0f172a; font-weight: 600;")
            form.addRow(cap, w)
        self.root.addWidget(details_box)

        self.refresh()

    def _reset(self) -> None:
        self.query_edit.clear()
        self.cat_combo.setCurrentIndex(0)
        self.avail_combo.setCurrentIndex(0)
        self.refresh()

    def refresh(self) -> None:
        try:
            rows = self.ctx.search.search_books(
                text=self.query_edit.text().strip(),
                category=self.cat_combo.currentText(),
                availability=self.avail_combo.currentText(),
            )
            enriched = []
            for r in rows:
                total = int(r.get("total_copies") or 0)
                avail = int(r.get("available_copies") or 0)
                copy_rows = self.ctx.books.list_copies(r["id"])
                issued = sum(1 for c in copy_rows if c["status"] == "ISSUED")
                item = dict(r)
                item["issued_copies"] = issued
                item["shelf_location"] = r.get("shelf_location") or "General Stack"
                enriched.append(item)
            self.table.set_rows(enriched)
        except Exception as exc:
            handle_exception(self, exc)

    def _on_selected(self) -> None:
        row = self.table.selected_row()
        if not row:
            return
        self.lbl_title.setText(f"[{row['book_code']}] {row['title']}")
        self.lbl_meta.setText(
            f"{row['author']}  |  Publisher: {row.get('publisher') or 'N/A'}  |  ISBN: {row.get('isbn') or 'N/A'}  |  Category: {row['category']}"
        )
        self.lbl_copies.setText(
            f"Total Copies: {row['total_copies']}  |  Available: {row['available_copies']}  |  "
            f"Issued: {row['issued_copies']}"
        )
        self.lbl_shelf.setText(row.get("shelf_location") or "General Stack")
