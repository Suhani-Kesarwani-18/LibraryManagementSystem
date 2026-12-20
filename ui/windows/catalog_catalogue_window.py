"""Catalog Manager Book Catalogue, Facets (Categories/Authors/Publishers/Locations) & TQM Verification."""
from __future__ import annotations

from datetime import date

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config import settings
from reports.excel_exporter import export_excel
from reports.pdf_exporter import export_pdf
from services.container import AppContext
from ui.dialogs.book_details_dialog import BookDetailsDialog
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.duplicate_dialog import ADD_ANYWAY, DuplicateDialog
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.widgets.masked_inputs import IsbnLineEdit, make_year_edit
from ui.widgets.stat_card import StatCard
from ui.windows.base_page import BasePage
from validators.errors import DuplicateError

CATALOGUE_COLUMNS = [
    ("book_code", "Book ID"),
    ("isbn", "ISBN"),
    ("title", "Title"),
    ("author", "Author"),
    ("publisher", "Publisher"),
    ("category", "Category"),
    ("edition", "Edition"),
    ("publication_year", "Year"),
    ("language", "Language"),
    ("shelf_location", "Shelf"),
    ("rack_number", "Rack"),
    ("total_copies", "Total"),
    ("available_copies", "Avail"),
    ("issued_copies", "Issued"),
    ("book_status", "Book Status"),
]


class CatalogCatalogueWindow(BasePage):
    """Complete Catalogue CRUD, ISBN duplicate copy-merge, directory facets, and TQM Audit."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Book Catalogue Management",
            "Maintain complete bibliographic metadata, physical stock counts, shelf/rack locations, and TQM data quality.",
            scrollable=True,
        )
        self.ctx = ctx
        self.selected_book_id: int | None = None
        self._filtered_books: list[dict] = []

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_catalogue_tab(), get_icon("books", color="#0d9488", size=15), "Catalogue & Inventory")
        self.tabs.addTab(self._build_facets_tab(), get_icon("copies", color="#0284c7", size=15), "Categories, Authors, Publishers & Racks")
        self.tabs.addTab(self._build_quality_tab(), get_icon("quality", color="#d97706", size=15), "Catalogue Data Quality Audit")
        self.root.addWidget(self.tabs, 1)

        self.refresh()

    def _build_catalogue_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(8)

        # Search & Filter Card
        bar_card = QFrame()
        bar_card.setObjectName("card")
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(10, 8, 10, 8)
        bar.setSpacing(8)

        self.q_edit = QLineEdit()
        self.q_edit.setPlaceholderText("Search by Book ID, ISBN, Title, Author, or Category...")
        self.q_edit.returnPressed.connect(self._refresh_catalogue)

        self.cat_filter = QComboBox()
        self.cat_filter.addItems(["All"] + settings.BOOK_CATEGORIES)
        self.cat_filter.currentIndexChanged.connect(self._refresh_catalogue)

        self.avail_filter = QComboBox()
        self.avail_filter.addItems(["All", "Available", "Not available"])
        self.avail_filter.currentIndexChanged.connect(self._refresh_catalogue)

        btn_go = QPushButton("Search")
        btn_go.setIcon(get_icon("search", color="#ffffff", size=14))
        btn_go.clicked.connect(self._refresh_catalogue)

        btn_pdf = QPushButton("Export PDF")
        set_kind(btn_pdf, "danger")
        btn_pdf.clicked.connect(lambda: self._export_catalogue("pdf"))

        btn_xlsx = QPushButton("Export Excel")
        set_kind(btn_xlsx, "secondary")
        btn_xlsx.clicked.connect(lambda: self._export_catalogue("excel"))

        bar.addWidget(self.q_edit, 1)
        bar.addWidget(self.cat_filter)
        bar.addWidget(self.avail_filter)
        bar.addWidget(btn_go)
        bar.addWidget(btn_pdf)
        bar.addWidget(btn_xlsx)
        lay.addWidget(bar_card)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.table = DataTable(CATALOGUE_COLUMNS, "No matching books found.")
        self.table.setMinimumHeight(320)
        self.table.selection_changed.connect(self._load_selected)
        self.table.table.doubleClicked.connect(lambda _: self._view_details())
        ll.addWidget(self.table, 1)

        right = QGroupBox("Book Record Details (Add / Edit / Copies / Archive)")
        rl = QFormLayout(right)
        rl.setSpacing(6)
        self.f_title = QLineEdit()
        self.f_author = QLineEdit()
        self.f_isbn = IsbnLineEdit()
        self.f_publisher = QLineEdit()
        self.f_cat = QComboBox()
        self.f_cat.addItems(settings.BOOK_CATEGORIES)
        self.f_edition = QLineEdit()
        self.f_year = make_year_edit()
        self.f_lang = QLineEdit("English")
        self.f_shelf = QLineEdit()
        self.f_rack = QLineEdit()
        self.f_desc = QLineEdit()
        self.f_copies = QSpinBox()
        self.f_copies.setRange(1, settings.MAX_COPIES_PER_ADD)

        for lbl, wid in (
            ("Title *:", self.f_title),
            ("Author *:", self.f_author),
            ("ISBN:", self.f_isbn),
            ("Publisher:", self.f_publisher),
            ("Category *:", self.f_cat),
            ("Edition / Year:", self._pair(self.f_edition, self.f_year)),
            ("Language:", self.f_lang),
            ("Shelf / Rack:", self._pair(self.f_shelf, self.f_rack)),
            ("Description:", self.f_desc),
            ("Copies (New):", self.f_copies),
        ):
            rl.addRow(lbl, wid)

        row1_btns = QHBoxLayout()
        btn_add = QPushButton("Add Book")
        btn_add.clicked.connect(self._add_book)
        btn_upd = QPushButton("Update Selected")
        set_kind(btn_upd, "secondary")
        btn_upd.clicked.connect(self._update_book)
        btn_clr = QPushButton("Clear")
        set_kind(btn_clr, "secondary")
        btn_clr.clicked.connect(self._clear_form)
        row1_btns.addWidget(btn_add)
        row1_btns.addWidget(btn_upd)
        row1_btns.addWidget(btn_clr)
        rl.addRow("", row1_btns)

        row2_btns = QHBoxLayout()
        btn_more = QPushButton("+ Add Copies")
        set_kind(btn_more, "secondary")
        btn_more.clicked.connect(self._add_copies_to_selected)
        btn_arch = QPushButton("Archive / Restore")
        set_kind(btn_arch, "danger")
        btn_arch.clicked.connect(self._toggle_archive)
        btn_det = QPushButton("View Details")
        set_kind(btn_det, "secondary")
        btn_det.clicked.connect(self._view_details)
        row2_btns.addWidget(btn_more)
        row2_btns.addWidget(btn_arch)
        row2_btns.addWidget(btn_det)
        rl.addRow("", row2_btns)

        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        lay.addWidget(split, 1)
        return w

    def _build_facets_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        self.cat_list_table = DataTable([("name", "Categories")], "No categories.")
        self.author_list_table = DataTable([("name", "Authors")], "No authors.")
        self.pub_list_table = DataTable([("name", "Publishers")], "No publishers.")
        self.loc_list_table = DataTable([("shelf", "Shelf No."), ("rack", "Rack No.")], "No locations assigned yet.")
        for t in (self.cat_list_table, self.author_list_table, self.pub_list_table, self.loc_list_table):
            t.setMinimumHeight(300)
            lay.addWidget(t, 1)
        return w

    def _build_quality_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(10)
        self.q_dup = StatCard("Duplicates prevented")
        self.q_inc = StatCard("Incomplete Metadata", "0")
        self.q_isbn = StatCard("Invalid ISBNs", "0")
        self.q_mis = StatCard("Inventory Mismatches", "0")
        self.q_sup = StatCard("Pending Supplies", "0")
        for c in (self.q_dup, self.q_inc, self.q_isbn, self.q_mis, self.q_sup):
            cards_row.addWidget(c)
        lay.addLayout(cards_row)

        self.quality_table = DataTable(
            [("entity", "Entity"), ("ref", "Reference"), ("title", "Title / Item"), ("rule", "Issue Code"), ("problem", "Required Action")],
            "All checked catalogue records pass Poka-Yoke verification.",
        )
        self.quality_table.setMinimumHeight(260)
        lay.addWidget(self.quality_table, 1)
        return w

    @staticmethod
    def _pair(a: QWidget, b: QWidget) -> QWidget:
        wrap = QWidget()
        h = QHBoxLayout(wrap)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        h.addWidget(a, 1)
        h.addWidget(b, 1)
        return wrap

    def refresh(self) -> None:
        self._refresh_catalogue()
        self._refresh_facets_and_quality()

    def _refresh_catalogue(self) -> None:
        try:
            rows = self.ctx.search.search_books(
                text=self.q_edit.text().strip(),
                category=self.cat_filter.currentText(),
                availability=self.avail_filter.currentText(),
            )
            enriched = []
            for r in rows:
                copies = self.ctx.books.list_copies(r["id"])
                issued = sum(1 for c in copies if c["status"] == "ISSUED")
                d = dict(r)
                d["issued_copies"] = issued
                enriched.append(d)
            self._filtered_books = enriched
            self.table.set_rows(enriched)
        except Exception as exc:
            handle_exception(self, exc)

    def _refresh_facets_and_quality(self) -> None:
        try:
            facets = self.ctx.books.list_catalogue_facets()
            self.cat_list_table.set_rows([{"name": c} for c in facets["categories"]])
            self.author_list_table.set_rows([{"name": a} for a in facets["authors"]])
            self.pub_list_table.set_rows([{"name": p} for p in facets["publishers"]])
            self.loc_list_table.set_rows(facets["locations"])

            qa = self.ctx.quality.catalog_quality_audit()
            self.q_dup.set_value(qa["duplicate_count"])
            self.q_inc.set_value(qa["incomplete_count"])
            self.q_isbn.set_value(qa["invalid_isbn_count"])
            self.q_mis.set_value(qa["mismatch_count"])
            self.q_sup.set_value(qa["pending_supply_count"])
            self.quality_table.set_rows(qa["items"])
        except Exception as exc:
            handle_exception(self, exc)

    def _load_selected(self) -> None:
        row = self.table.selected_row()
        if not row:
            return
        self.selected_book_id = row["id"]
        self.f_title.setText(row["title"])
        self.f_author.setText(row["author"])
        self.f_isbn.setText(row.get("isbn", ""))
        self.f_publisher.setText(row.get("publisher", ""))
        idx = self.f_cat.findText(row["category"])
        if idx >= 0:
            self.f_cat.setCurrentIndex(idx)
        self.f_edition.setText(row.get("edition", ""))
        self.f_year.setText(str(row.get("publication_year", "")))
        self.f_lang.setText(row.get("language", "English"))
        self.f_shelf.setText(row.get("shelf_location", ""))
        self.f_rack.setText(row.get("rack_number", ""))
        self.f_desc.setText(row.get("description", ""))

    def _clear_form(self) -> None:
        self.selected_book_id = None
        for w in (self.f_title, self.f_author, self.f_isbn, self.f_publisher,
                  self.f_edition, self.f_year, self.f_shelf, self.f_rack, self.f_desc):
            w.clear()
        self.f_lang.setText("English")
        self.f_copies.setValue(1)

    def _add_book(self) -> None:
        kwargs = dict(
            title=self.f_title.text(),
            author=self.f_author.text(),
            category=self.f_cat.currentText(),
            copies=self.f_copies.value(),
            isbn=self.f_isbn.text() or None,
            publisher=self.f_publisher.text() or None,
            publication_year=self.f_year.text().strip() or None,
            edition=self.f_edition.text() or None,
            shelf_location=self.f_shelf.text() or None,
            rack_number=self.f_rack.text() or None,
            language=self.f_lang.text() or "English",
            description=self.f_desc.text() or None,
        )
        try:
            b = self.ctx.books.add_book(**kwargs)
            show_info(self, "Book Added", f"'{b['title']}' ({b['book_code']}) added with {b['total_copies']} copies.")
            self._clear_form()
            self.refresh()
            self.data_changed.emit()
        except DuplicateError as exc:
            if exc.field == "isbn" and self.f_isbn.text().strip():
                if confirm(
                    self,
                    "Existing ISBN Detected",
                    str(exc),
                    f"Add {self.f_copies.value()} new physical copy(ies) to the existing book title instead?",
                    yes_text="Add Copies to Existing ISBN",
                ):
                    try:
                        res = self.ctx.books.add_copies_by_isbn(self.f_isbn.text(), self.f_copies.value())
                        show_info(
                            self,
                            "Copies Added",
                            f"Added {len(res['added_copies'])} copies to '{res['book']['title']}' ({res['book']['book_code']}).",
                        )
                        self._clear_form()
                        self.refresh()
                        self.data_changed.emit()
                    except Exception as inner_exc:
                        handle_exception(self, inner_exc)
                return
            dlg = DuplicateDialog(self, "Possible Duplicate Book", str(exc), exc.matches)
            if dlg.exec() == ADD_ANYWAY:
                try:
                    b = self.ctx.books.add_book(**kwargs, confirmed_not_duplicate=True)
                    show_info(self, "Book Added", f"'{b['title']}' ({b['book_code']}) added.")
                    self._clear_form()
                    self.refresh()
                    self.data_changed.emit()
                except Exception as inner_exc:
                    handle_exception(self, inner_exc)
        except Exception as exc:
            handle_exception(self, exc)

    def _update_book(self) -> None:
        if not self.selected_book_id:
            show_warning(self, "Select Book", "Select a book row to update first.")
            return
        try:
            b = self.ctx.books.update_book(
                self.selected_book_id,
                title=self.f_title.text(),
                author=self.f_author.text(),
                category=self.f_cat.currentText(),
                isbn=self.f_isbn.text() or None,
                publisher=self.f_publisher.text() or None,
                publication_year=self.f_year.text().strip() or None,
                edition=self.f_edition.text() or None,
                shelf_location=self.f_shelf.text() or None,
                rack_number=self.f_rack.text() or None,
                language=self.f_lang.text() or "English",
                description=self.f_desc.text() or None,
            )
            show_info(self, "Book Updated", f"'{b['title']}' updated cleanly.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def _add_copies_to_selected(self) -> None:
        row = self.table.selected_row()
        if not row:
            show_warning(self, "Select Book", "Select a book first to add copies.")
            return
        cnt, ok = QInputDialog.getInt(self, "Add Physical Copies", f"How many copies to add to '{row['title']}'?", 1, 1, 50)
        if not ok:
            return
        try:
            self.ctx.books.add_copies(row["id"], cnt)
            show_info(self, "Copies Added", f"Added {cnt} physical copy(ies) to '{row['title']}'.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def _toggle_archive(self) -> None:
        row = self.table.selected_row()
        if not row:
            show_warning(self, "Select Book", "Select a book row first.")
            return
        is_archived = row.get("book_status") == "ARCHIVED"
        action = "Restore" if is_archived else "Archive"
        if not confirm(
            self,
            f"{action} Book Title",
            f"{action} '{row['title']}' ({row['book_code']})?",
            "Archived books preserve all history and cannot be issued until restored.",
            yes_text=f"Yes, {action}",
        ):
            return
        try:
            if is_archived:
                self.ctx.books.restore_book(row["id"])
            else:
                self.ctx.books.archive_book(row["id"])
            show_info(self, f"Book {action}d", f"'{row['title']}' status updated.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def _view_details(self) -> None:
        row = self.table.selected_row()
        if not row:
            return
        BookDetailsDialog(self, self.ctx, row["id"]).exec()

    def _export_catalogue(self, fmt: str) -> None:
        try:
            ext = "pdf" if fmt == "pdf" else "xlsx"
            settings.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
            chosen, _ = QFileDialog.getSaveFileName(
                self, f"Export Catalogue ({fmt.upper()})",
                str(settings.EXPORT_DIR / f"book_catalogue_{date.today():%Y%m%d}.{ext}"),
                "PDF Files (*.pdf)" if fmt == "pdf" else "Excel Files (*.xlsx)",
            )
            if not chosen:
                return
            df = pd.DataFrame([
                {
                    "Book ID": r["book_code"],
                    "ISBN": r.get("isbn", ""),
                    "Title": r["title"],
                    "Author": r["author"],
                    "Publisher": r.get("publisher", ""),
                    "Category": r["category"],
                    "Language": r.get("language", "English"),
                    "Shelf": r.get("shelf_location", ""),
                    "Rack": r.get("rack_number", ""),
                    "Total": r["total_copies"],
                    "Available": r["available_copies"],
                    "Issued": r["issued_copies"],
                    "Status": r.get("book_status", "ACTIVE"),
                }
                for r in self._filtered_books
            ])
            summary = [f"Total Titles Exported: {len(df)}"]
            if fmt == "pdf":
                export_pdf(df, chosen, "LibriQ Book Catalogue Inventory", summary)
            else:
                export_excel(df, chosen, "LibriQ Book Catalogue Inventory", summary)
            show_info(self, "Export Complete", f"Saved catalogue report to:\n{chosen}")
        except Exception as exc:
            handle_exception(self, exc)
