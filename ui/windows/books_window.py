"""Book management screen: search, add (with search-before-add), update, delete, copies."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFormLayout, QFrame, QGroupBox, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QPushButton, QSpinBox,
                               QSplitter, QVBoxLayout, QWidget)

from config import settings
from services.container import AppContext
from ui.dialogs.book_details_dialog import BookDetailsDialog
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.copies_dialog import CopiesDialog
from ui.dialogs.duplicate_dialog import ADD_ANYWAY, DuplicateDialog
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.dialogs.search_before_add_dialog import SearchBeforeAddDialog
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.autocomplete import AutoCompleteLineEdit
from ui.widgets.data_table import DataTable
from ui.widgets.masked_inputs import IsbnLineEdit, make_year_edit
from ui.windows.base_page import BasePage
from validators.errors import DuplicateError

COLUMNS = [
    ("book_code", "Book ID"),
    ("title", "Title"),
    ("author", "Author"),
    ("isbn", "ISBN"),
    ("category", "Category"),
    ("total_copies", "Total Copies"),
    ("available_copies", "Available Copies"),
    ("status", "Status"),
]


class BooksWindow(BasePage):
    def __init__(self, ctx: AppContext):
        super().__init__(
            "Book Management",
            "Bibliographic records and copy tracking. Controlled vocabularies and auto-complete ensure consistency.",
            scrollable=False
        )
        self.ctx = ctx
        self.selected_id: int | None = None

        # ---- search & filter bar ----
        search_card = QFrame()
        search_card.setObjectName("card")
        bar = QHBoxLayout(search_card)
        bar.setContentsMargins(12, 10, 12, 10)
        bar.setSpacing(8)

        self.search_edit = AutoCompleteLineEdit(
            ctx.search.suggest_book_terms,
            placeholder="Search catalog by ISBN, title, author, or book ID..."
        )
        self.search_edit.returnPressed.connect(self.refresh)

        cat_label = QLabel("Category:")
        cat_label.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.category_filter = QComboBox()
        self.category_filter.addItems(["All"] + settings.BOOK_CATEGORIES)
        self.category_filter.currentIndexChanged.connect(self.refresh)

        author_label = QLabel("Author:")
        author_label.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.author_filter = QComboBox()
        self.author_filter.addItem("All Authors")
        self.author_filter.currentIndexChanged.connect(self.refresh)

        avail_label = QLabel("Status:")
        avail_label.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.availability_filter = QComboBox()
        self.availability_filter.addItems(["All", "Available", "Not available"])
        self.availability_filter.currentIndexChanged.connect(self.refresh)

        sort_label = QLabel("Sort:")
        sort_label.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.sort_filter = QComboBox()
        self.sort_filter.addItems([
            "Title", "Author", "Year (Newest)", "Total Copies", "Available Copies", "Book Code"
        ])
        self.sort_filter.currentIndexChanged.connect(self.refresh)

        search_btn = QPushButton("Search")
        search_btn.setIcon(get_icon("search", color="#ffffff", size=15))
        search_btn.clicked.connect(self.refresh)

        reset_btn = QPushButton("Reset")
        set_kind(reset_btn, "secondary")
        reset_btn.setIcon(get_icon("reset", color="#1e293b", size=15))
        reset_btn.clicked.connect(self._reset_filters)

        bar.addWidget(self.search_edit, 2)
        bar.addWidget(cat_label)
        bar.addWidget(self.category_filter)
        bar.addWidget(author_label)
        bar.addWidget(self.author_filter)
        bar.addWidget(avail_label)
        bar.addWidget(self.availability_filter)
        bar.addWidget(sort_label)
        bar.addWidget(self.sort_filter)
        bar.addWidget(search_btn)
        bar.addWidget(reset_btn)
        self.root.addWidget(search_card)

        # ---- table + form split view ----
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        # Left pane: table container
        table_container = QWidget()
        table_layout = QVBoxLayout(table_container)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.setSpacing(8)

        self.table = DataTable(COLUMNS, "No books match. Add a book using the form on the right.")
        self.table.selection_changed.connect(self._load_selected)
        self.table.table.doubleClicked.connect(lambda _: self.view_details())
        table_layout.addWidget(self.table, 1)

        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #475569; font-size: 9.5pt; font-weight: 500;")
        table_layout.addWidget(self.count_label)

        split.addWidget(table_container)
        split.addWidget(self._build_form())
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        self.root.addWidget(split, 1)

    # ---- form -----------------------------------------------------------------
    def _build_form(self) -> QWidget:
        box = QGroupBox("Book Details && Inventory")
        outer = QVBoxLayout(box)
        outer.setSpacing(10)

        hint = QLabel("Fields marked with * are required. Check-digit validation is active.")
        hint.setStyleSheet("color: #475569; font-size: 9pt; margin-bottom: 2px;")
        outer.addWidget(hint)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setFormAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(6)

        self.title = AutoCompleteLineEdit(self.ctx.search.suggest_titles, placeholder="Book title (suggestions available)")
        self.author = AutoCompleteLineEdit(self.ctx.search.suggest_authors, placeholder="Primary author or editor")
        self.isbn = IsbnLineEdit()
        self.publisher = QLineEdit()
        self.publisher.setPlaceholderText("Publisher name (optional)")
        self.category = QComboBox()
        self.category.addItems(settings.BOOK_CATEGORIES)
        self.year = make_year_edit()
        self.edition = QLineEdit()
        self.edition.setPlaceholderText("e.g. 2nd Edition")
        self.shelf_location = QLineEdit()
        self.shelf_location.setPlaceholderText("e.g. Floor 2, Shelf B-14")
        self.description = QLineEdit()
        self.description.setPlaceholderText("Brief synopsis or notes (optional)")
        self.copies = QSpinBox()
        self.copies.setRange(1, settings.MAX_COPIES_PER_ADD)
        self.copies.setToolTip("Initial physical copy barcodes to auto-generate")

        for label, widget in (("Title *", self.title), ("Author *", self.author), ("ISBN", self.isbn),
                              ("Publisher", self.publisher), ("Category *", self.category), ("Year", self.year),
                              ("Edition", self.edition), ("Shelf Location", self.shelf_location),
                              ("Description", self.description), ("Initial copies", self.copies)):
            form.addRow(label, widget)
        outer.addLayout(form)

        # Action Buttons Layout
        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(6)

        row1 = QHBoxLayout()
        row1.setSpacing(6)
        add = QPushButton("Add New Book")
        set_kind(add, "success")
        add.setIcon(get_icon("add", color="#ffffff", size=15))
        add.clicked.connect(self.add_book)

        update = QPushButton("Update Selected")
        set_kind(update, "navy")
        update.setIcon(get_icon("edit", color="#ffffff", size=15))
        update.clicked.connect(self.update_book)
        row1.addWidget(add)
        row1.addWidget(update)
        btn_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(6)
        details = QPushButton("View Details")
        set_kind(details, "secondary")
        details.setIcon(get_icon("books", color="#1e293b", size=15))
        details.setToolTip("Inspect full book details and physical copy barcodes")
        details.clicked.connect(self.view_details)

        add_copies = QPushButton("Add Copies")
        set_kind(add_copies, "secondary")
        add_copies.setIcon(get_icon("add_circle", color="#1e293b", size=15))
        add_copies.clicked.connect(self.add_copies)
        row2.addWidget(details)
        row2.addWidget(add_copies)
        btn_layout.addLayout(row2)

        row3 = QHBoxLayout()
        row3.setSpacing(6)
        manage = QPushButton("Manage Copies")
        set_kind(manage, "secondary")
        manage.setIcon(get_icon("copies", color="#1e293b", size=15))
        manage.clicked.connect(self.manage_copies)

        clear = QPushButton("Clear Form")
        set_kind(clear, "secondary")
        clear.setIcon(get_icon("clear", color="#1e293b", size=15))
        clear.clicked.connect(self.clear_form)
        row3.addWidget(manage)
        row3.addWidget(clear)
        btn_layout.addLayout(row3)

        row4 = QHBoxLayout()
        delete = QPushButton("Delete Selected Book")
        set_kind(delete, "danger")
        delete.setIcon(get_icon("delete", color="#ffffff", size=15))
        delete.clicked.connect(self.delete_book)
        row4.addWidget(delete)
        btn_layout.addLayout(row4)

        outer.addLayout(btn_layout)
        outer.addStretch()
        return box

    def _values(self) -> dict:
        return dict(
            title=self.title.text(),
            author=self.author.text(),
            category=self.category.currentText(),
            isbn=self.isbn.text(),
            publisher=self.publisher.text(),
            publication_year=self.year.text().strip(),
            edition=self.edition.text(),
            shelf_location=self.shelf_location.text().strip() or None,
            description=self.description.text().strip() or None,
        )

    def clear_form(self) -> None:
        self.selected_id = None
        for edit in (self.title, self.author, self.isbn, self.publisher, self.year,
                     self.edition, self.shelf_location, self.description):
            edit.clear()
        self.category.setCurrentIndex(0)
        self.copies.setValue(1)
        self.table.table.clearSelection()

    def _load_selected(self) -> None:
        row = self.table.selected_row()
        if not row:
            return
        self.selected_id = row["id"]
        self.title.setText(row["title"])
        self.author.setText(row["author"])
        self.isbn.setText(row.get("isbn", ""))
        self.publisher.setText(row.get("publisher", ""))
        self.category.setCurrentText(row["category"])
        self.year.setText(str(row.get("publication_year", "")))
        self.edition.setText(row.get("edition", ""))
        self.shelf_location.setText(row.get("shelf_location", ""))
        self.description.setText(row.get("description", ""))

    # ---- loading ----------------------------------------------------------------
    def _reset_filters(self) -> None:
        self.search_edit.clear()
        self.category_filter.setCurrentIndex(0)
        self.author_filter.setCurrentIndex(0)
        self.availability_filter.setCurrentIndex(0)
        self.sort_filter.setCurrentIndex(0)
        self.refresh()

    def refresh(self) -> None:
        # Update authors list in author_filter
        current_author = self.author_filter.currentText()
        try:
            authors = self.ctx.search.list_authors()
            self.author_filter.blockSignals(True)
            self.author_filter.clear()
            self.author_filter.addItem("All Authors")
            for a in authors:
                if a:
                    self.author_filter.addItem(a)
            if current_author and current_author in [self.author_filter.itemText(i) for i in range(self.author_filter.count())]:
                self.author_filter.setCurrentText(current_author)
            self.author_filter.blockSignals(False)
        except Exception:
            pass

        author_selected = self.author_filter.currentText()
        author_arg = None if author_selected == "All Authors" else author_selected

        try:
            rows = self.ctx.search.search_books(
                text=self.search_edit.text(),
                category=self.category_filter.currentText(),
                availability=self.availability_filter.currentText(),
                author=author_arg,
                sort_by=self.sort_filter.currentText(),
            )
        except Exception as exc:
            handle_exception(self, exc)
            return

        filtered = (
            bool(self.search_edit.text().strip())
            or self.category_filter.currentIndex() > 0
            or self.author_filter.currentIndex() > 0
            or self.availability_filter.currentIndex() > 0
            or self.sort_filter.currentIndex() > 0
        )
        self.table.set_rows(rows, "No books match your search or filters." if filtered
                            else "The library has no books yet. Add the first book using the form.")
        self.count_label.setText(f"{len(rows)} book title(s) shown")

    # ---- actions -----------------------------------------------------------------
    def view_details(self) -> None:
        if not self._need_selection():
            return
        book = self.ctx.books.get_book(self.selected_id)
        if book is None:
            show_warning(self, "Not found", "This book no longer exists. Refresh the list.")
            return
        copies = self.ctx.books.list_copies(self.selected_id)
        dialog = BookDetailsDialog(self, book, copies)
        dialog.exec()

    def add_book(self) -> None:
        hint = ("Before adding, search for the book. If it already exists, cancel and use 'Add Copies' "
                "on the existing record instead of creating a duplicate.")
        dialog = SearchBeforeAddDialog(
            self, "Search before adding a book", hint, lambda t: self.ctx.search.search_books(t),
            self.ctx.search.suggest_book_terms, COLUMNS, initial_text=self.isbn.text().strip() or self.title.text().strip())
        if dialog.exec():
            self._save_new(confirmed=False)

    def _save_new(self, confirmed: bool) -> None:
        values = self._values()
        try:
            book = self.ctx.books.add_book(copies=self.copies.value(), confirmed_not_duplicate=confirmed, **values)
        except DuplicateError as exc:
            if not exc.matches:
                handle_exception(self, exc)
                return
            soft = exc.field == "title"
            rows = [dict(m, reason=("Same title and author" if soft else "Same ISBN")) for m in exc.matches]
            dlg = DuplicateDialog(self, "Possible duplicate found", str(exc), COLUMNS, rows, allow_override=soft)
            if dlg.exec() and dlg.choice == ADD_ANYWAY:
                self._save_new(confirmed=True)
            return
        except Exception as exc:
            handle_exception(self, exc)
            return
        show_info(self, "Book added", f"'{book['title']}' was added as {book['book_code']} with {book['total_copies']} copy(ies).")
        self.clear_form()
        self.refresh()
        self.data_changed.emit()

    def _need_selection(self) -> bool:
        if self.selected_id is None:
            show_warning(self, "No book selected", "Please select a book in the table first.")
            return False
        return True

    def update_book(self) -> None:
        if not self._need_selection():
            return
        if not confirm(self, "Update book", "Save the changes to the selected book?"):
            return
        try:
            self.ctx.books.update_book(self.selected_id, **self._values())
        except Exception as exc:
            handle_exception(self, exc)
            return
        show_info(self, "Book updated", "The book record was updated.")
        self.refresh()
        self.data_changed.emit()

    def delete_book(self) -> None:
        if not self._need_selection():
            return
        if not confirm(self, "Delete book",
                       f"Permanently delete '{self.title.text()}' and ALL of its copies?",
                       "This cannot be undone. Books with issue history cannot be deleted.",
                       yes_text="Yes, delete", dangerous=True):
            return
        try:
            code = self.ctx.books.delete_book(self.selected_id)
        except Exception as exc:
            handle_exception(self, exc)
            return
        show_info(self, "Book deleted", f"{code} was deleted.")
        self.clear_form()
        self.refresh()
        self.data_changed.emit()

    def add_copies(self) -> None:
        if not self._need_selection():
            return
        number, ok = QInputDialog.getInt(self, "Add copies", "How many new physical copies?", 1, 1,
                                         settings.MAX_COPIES_PER_ADD)
        if not ok:
            return
        try:
            self.ctx.books.add_copies(self.selected_id, number)
        except Exception as exc:
            handle_exception(self, exc)
            return
        show_info(self, "Copies added", f"{number} copy(ies) added.")
        self.refresh()
        self.data_changed.emit()

    def manage_copies(self) -> None:
        if not self._need_selection():
            return
        book = self.ctx.books.get_book(self.selected_id)
        if book is None:
            show_warning(self, "Not found", "This book no longer exists. Refresh the list.")
            return
        dialog = CopiesDialog(self, self.ctx, book)
        dialog.exec()
        if dialog.changed:
            self.refresh()
            self.data_changed.emit()

