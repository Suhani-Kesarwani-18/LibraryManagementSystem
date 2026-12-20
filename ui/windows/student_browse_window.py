"""Student Book Browser: catalog search and reservation hold placement."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config import settings
from services.container import AppContext
from services.dashboard_service import ACADEMIC_CATEGORIES
from ui.dialogs.book_details_dialog import BookDetailsDialog
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.autocomplete import AutoCompleteLineEdit
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

COLUMNS = [
    ("book_code", "Book ID"),
    ("title", "Title"),
    ("author", "Author"),
    ("category", "Category"),
    ("available_copies", "Available"),
    ("total_copies", "Total"),
    ("shelf_location", "Location"),
]


class StudentBrowseWindow(BasePage):
    """Patron book exploration screen with direct hold requests."""

    def __init__(self, ctx: AppContext, current_user: object = None):
        super().__init__(
            "Browse Catalog",
            "Search titles, check live shelf availability, and place hold requests.",
            scrollable=False,
        )
        self.ctx = ctx
        self.current_user = current_user
        self.member_id: int | None = None
        self._resolve_member()

        # Search Bar Card
        search_card = QFrame()
        search_card.setObjectName("card")
        bar = QHBoxLayout(search_card)
        bar.setContentsMargins(12, 10, 12, 10)
        bar.setSpacing(8)

        self.search_edit = AutoCompleteLineEdit(
            ctx.search.suggest_book_terms,
            placeholder="Search by title, author, category, or ISBN...",
        )
        self.search_edit.returnPressed.connect(self.refresh)

        cat_lbl = QLabel("Category:")
        cat_lbl.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.category_filter = QComboBox()
        self.category_filter.addItems(["All"] + settings.BOOK_CATEGORIES)
        self.category_filter.currentIndexChanged.connect(self.refresh)

        avail_lbl = QLabel("Status:")
        avail_lbl.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.avail_filter = QComboBox()
        self.avail_filter.addItems(["All", "Available", "Not available"])
        self.avail_filter.currentIndexChanged.connect(self.refresh)

        self.chk_research = QCheckBox("Academic / Research")
        self.chk_research.setToolTip("Filter to academic & research subjects (CS, Engineering, Math, Science, Reference)")
        role_str = str(getattr(current_user, "role", "") or "").strip().lower()
        self.chk_research.setChecked(role_str in ("faculty", "researcher"))
        self.chk_research.stateChanged.connect(self.refresh)

        btn_search = QPushButton("Search")
        btn_search.setIcon(get_icon("search", color="#ffffff", size=15))
        btn_search.clicked.connect(self.refresh)

        btn_reset = QPushButton("Reset")
        set_kind(btn_reset, "secondary")
        btn_reset.setIcon(get_icon("reset", color="#1e293b", size=15))
        btn_reset.clicked.connect(self._reset_filters)

        bar.addWidget(self.search_edit, 2)
        bar.addWidget(cat_lbl)
        bar.addWidget(self.category_filter)
        bar.addWidget(avail_lbl)
        bar.addWidget(self.avail_filter)
        bar.addWidget(self.chk_research)
        bar.addWidget(btn_search)
        bar.addWidget(btn_reset)
        self.root.addWidget(search_card)

        # Table & Actions Bar
        self.table = DataTable(COLUMNS, "No books match your search.")
        self.table.table.doubleClicked.connect(lambda _: self.view_details())
        self.root.addWidget(self.table, 1)

        bottom_bar = QHBoxLayout()
        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #475569; font-size: 9.5pt; font-weight: 500;")
        bottom_bar.addWidget(self.count_label)
        bottom_bar.addStretch()

        btn_details = QPushButton("View Details")
        set_kind(btn_details, "secondary")
        btn_details.setIcon(get_icon("info", color="#1e293b", size=15))
        btn_details.clicked.connect(self.view_details)
        bottom_bar.addWidget(btn_details)

        btn_reserve = QPushButton("Reserve Book / Place Hold")
        set_kind(btn_reserve, "primary")
        btn_reserve.setIcon(get_icon("circulation", color="#ffffff", size=15))
        btn_reserve.clicked.connect(self.reserve_book)
        bottom_bar.addWidget(btn_reserve)

        self.root.addLayout(bottom_bar)
        self.refresh()

    def _resolve_member(self) -> None:
        user_id = getattr(self.current_user, "id", None) if self.current_user else None
        if not user_id and isinstance(self.current_user, dict):
            user_id = self.current_user.get("id")
        if user_id:
            m = self.ctx.members.get_by_user_id(user_id)
            if m:
                self.member_id = m["id"]

    def _reset_filters(self) -> None:
        self.search_edit.clear()
        self.category_filter.setCurrentIndex(0)
        self.avail_filter.setCurrentIndex(0)
        self.chk_research.setChecked(False)
        self.refresh()

    def refresh(self) -> None:
        try:
            rows = self.ctx.search.search_books(
                text=self.search_edit.text(),
                category=self.category_filter.currentText(),
                availability=self.avail_filter.currentText(),
            )
            if self.chk_research.isChecked():
                rows = [r for r in rows if r.get("category") in ACADEMIC_CATEGORIES]
            self.table.set_rows(rows)
            self.count_label.setText(f"{len(rows)} book title(s) available")
        except Exception as exc:
            handle_exception(self, exc)

    def view_details(self) -> None:
        row = self.table.selected_row()
        if not row:
            show_warning(self, "No selection", "Please select a book from the table first.")
            return
        book = self.ctx.books.get_book(row["id"])
        if book is None:
            show_warning(self, "Not found", "This book is no longer available.")
            return
        copies = self.ctx.books.list_copies(row["id"])
        dlg = BookDetailsDialog(self, book, copies)
        dlg.exec()

    def reserve_book(self) -> None:
        self._resolve_member()
        if not self.member_id:
            show_warning(self, "Account Error", "Could not verify your student membership record.")
            return

        row = self.table.selected_row()
        if not row:
            show_warning(self, "No selection", "Please select the book you want to reserve.")
            return

        title = row.get("title", "")
        if not confirm(self, "Confirm Reservation", f"Place a hold request for '{title}'?",
                       "You will receive an in-app notice when a copy is ready at the circulation counter.",
                       yes_text="Yes, reserve"):
            return

        try:
            res = self.ctx.reservations.create_reservation(row["id"], self.member_id)
            show_info(self, "Reservation Placed", f"Hold requested for '{title}'. Reservation #{res['id']} is PENDING.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

