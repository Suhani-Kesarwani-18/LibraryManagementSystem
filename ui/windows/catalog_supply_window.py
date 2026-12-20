"""Book Supply & External Supplier Management screen (Draft vs Verified stock control)."""
from __future__ import annotations

from datetime import date

import pandas as pd
from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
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
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.widgets.masked_inputs import IsbnLineEdit, make_date_edit, qdate_to_date
from ui.windows.base_page import BasePage

SUPPLY_COLUMNS = [
    ("supply_code", "Supply ID"),
    ("supplier_name", "Supplier"),
    ("invoice_number", "Invoice No."),
    ("po_number", "PO No."),
    ("date_received", "Received Date"),
    ("book_titles", "Book(s)"),
    ("total_quantity", "Qty"),
    ("total_cost", "Total Cost"),
    ("status", "Status"),
    ("received_by", "Received By"),
]

SUPPLIER_COLUMNS = [
    ("supplier_code", "Supplier ID"),
    ("name", "Supplier Name"),
    ("contact_number", "Contact"),
    ("email", "Email"),
    ("address", "Address"),
    ("total_supplies", "Deliveries"),
    ("status", "Status"),
]

RECEIVED_ITEM_COLUMNS = [
    ("supply_code", "Supply ID"),
    ("invoice_number", "Invoice"),
    ("supplier_name", "Supplier"),
    ("date_received", "Date Received"),
    ("book_title", "Book Title"),
    ("isbn", "ISBN"),
    ("author", "Author"),
    ("category", "Category"),
    ("quantity_received", "Qty"),
    ("shelf_location", "Shelf"),
    ("rack_number", "Rack"),
]


class CatalogSupplyWindow(BasePage):
    """Manage external book suppliers, supply receipts, verification, and supply reports."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Book Supply Management",
            "Record deliveries from external suppliers. Inventory updates ONLY after Catalog Manager verification.",
            scrollable=True,
        )
        self.ctx = ctx
        self._selected_supplier_id: int | None = None
        self._filtered_supplies: list[dict] = []

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_supplies_tab(), get_icon("package", color="#0d9488", size=15), "Book Supplies & Verification")
        self.tabs.addTab(self._build_suppliers_tab(), get_icon("members", color="#0284c7", size=15), "External Suppliers")
        self.tabs.addTab(self._build_recent_tab(), get_icon("books", color="#059669", size=15), "Recently Received Books")
        self.root.addWidget(self.tabs, 1)

        self.refresh()

    # ---- Tab 1: Supplies -----------------------------------------------------
    def _build_supplies_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)

        # Record New Supply Box
        box = QGroupBox("Record New Book Supply Receipt")
        outer = QVBoxLayout(box)
        outer.setSpacing(8)

        row_top = QHBoxLayout()
        row_top.setSpacing(12)
        f_left = QFormLayout()
        self.cmb_supplier = QComboBox()
        self.txt_invoice = QLineEdit()
        self.txt_invoice.setPlaceholderText("Unique supplier invoice #")
        self.txt_po = QLineEdit()
        self.txt_po.setPlaceholderText("Optional PO number")
        self.dt_received = make_date_edit(maximum_today=True)
        self.txt_remarks = QLineEdit()
        self.txt_remarks.setPlaceholderText("Optional delivery remarks")
        f_left.addRow("Supplier *:", self.cmb_supplier)
        f_left.addRow("Invoice Number *:", self.txt_invoice)
        f_left.addRow("PO Number:", self.txt_po)
        f_left.addRow("Date Received *:", self.dt_received)
        f_left.addRow("Remarks:", self.txt_remarks)

        f_right = QFormLayout()
        self.txt_title = QLineEdit()
        self.txt_title.setPlaceholderText("Supplied book title *")
        self.txt_isbn = IsbnLineEdit()
        self.txt_author = QLineEdit()
        self.txt_author.setPlaceholderText("Author name *")
        self.txt_publisher = QLineEdit()
        self.cmb_cat = QComboBox()
        self.cmb_cat.addItems(settings.BOOK_CATEGORIES)
        self.txt_edition = QLineEdit()
        self.txt_year = QLineEdit()
        self.txt_year.setPlaceholderText("e.g. 2024")
        self.sp_qty = QSpinBox()
        self.sp_qty.setRange(1, settings.MAX_COPIES_PER_ADD)
        self.txt_cost = QLineEdit()
        self.txt_cost.setPlaceholderText("Optional cost/copy (₹)")
        self.txt_shelf = QLineEdit()
        self.txt_shelf.setPlaceholderText("Shelf (e.g. A1)")
        self.txt_rack = QLineEdit()
        self.txt_rack.setPlaceholderText("Rack (e.g. R-02)")

        f_right.addRow("Book Title *:", self.txt_title)
        f_right.addRow("ISBN:", self.txt_isbn)
        f_right.addRow("Author *:", self.txt_author)
        f_right.addRow("Publisher / Category *:", self._pair(self.txt_publisher, self.cmb_cat))
        f_right.addRow("Edition / Year:", self._pair(self.txt_edition, self.txt_year))
        f_right.addRow("Quantity * / Cost:", self._pair(self.sp_qty, self.txt_cost))
        f_right.addRow("Shelf / Rack:", self._pair(self.txt_shelf, self.txt_rack))

        row_top.addLayout(f_left, 1)
        row_top.addLayout(f_right, 1)
        outer.addLayout(row_top)

        btns = QHBoxLayout()
        btn_draft = QPushButton("Save as Draft (Awaiting Verification)")
        set_kind(btn_draft, "secondary")
        btn_draft.setIcon(get_icon("edit", color="#1e293b", size=14))
        btn_draft.clicked.connect(lambda: self._record_supply(verify_now=False))

        btn_verify_now = QPushButton("Record & Verify Stock Immediately")
        btn_verify_now.setIcon(get_icon("check", color="#ffffff", size=14))
        btn_verify_now.clicked.connect(lambda: self._record_supply(verify_now=True))

        btns.addWidget(btn_draft)
        btns.addWidget(btn_verify_now)
        btns.addStretch()
        outer.addLayout(btns)
        lay.addWidget(box)

        # Search & Verify Bar
        bar = QFrame()
        bar.setObjectName("card")
        b_lay = QHBoxLayout(bar)
        b_lay.setContentsMargins(10, 8, 10, 8)
        b_lay.setSpacing(8)
        self.sup_search = QLineEdit()
        self.sup_search.setPlaceholderText("Search by Supply ID, Supplier, Invoice, or Book...")
        self.sup_search.textChanged.connect(self._refresh_supplies)

        self.sup_status = QComboBox()
        self.sup_status.addItems(["All", "DRAFT", "VERIFIED"])
        self.sup_status.currentIndexChanged.connect(self._refresh_supplies)

        self.sup_date_from = QDateEdit()
        self.sup_date_from.setCalendarPopup(True)
        self.sup_date_from.setDisplayFormat("dd-MM-yyyy")
        self.sup_date_from.setDate(QDate(2020, 1, 1))
        self.sup_date_from.dateChanged.connect(self._refresh_supplies)

        btn_verify = QPushButton("Verify Selected Draft")
        set_kind(btn_verify, "success")
        btn_verify.setIcon(get_icon("check", color="#ffffff", size=14))
        btn_verify.clicked.connect(self._verify_selected)

        btn_pdf = QPushButton("Export PDF")
        set_kind(btn_pdf, "danger")
        btn_pdf.clicked.connect(lambda: self._export_supplies("pdf"))

        btn_xlsx = QPushButton("Export Excel")
        set_kind(btn_xlsx, "secondary")
        btn_xlsx.clicked.connect(lambda: self._export_supplies("excel"))

        b_lay.addWidget(self.sup_search, 1)
        b_lay.addWidget(self.sup_status)
        b_lay.addWidget(QLabel("From:"))
        b_lay.addWidget(self.sup_date_from)
        b_lay.addWidget(btn_verify)
        b_lay.addWidget(btn_pdf)
        b_lay.addWidget(btn_xlsx)
        lay.addWidget(bar)

        self.supply_table = DataTable(SUPPLY_COLUMNS, "No book supply records found.")
        self.supply_table.setMinimumHeight(230)
        lay.addWidget(self.supply_table, 1)
        return w

    # ---- Tab 2: Suppliers ----------------------------------------------------
    def _build_suppliers_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(8)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(6)
        sbar = QHBoxLayout()
        self.supplier_q = QLineEdit()
        self.supplier_q.setPlaceholderText("Search supplier by ID, name, or email...")
        self.supplier_q.textChanged.connect(self._refresh_suppliers)
        btn_hist = QPushButton("View Supplier History")
        set_kind(btn_hist, "secondary")
        btn_hist.clicked.connect(self._show_supplier_history)
        sbar.addWidget(self.supplier_q, 1)
        sbar.addWidget(btn_hist)
        ll.addLayout(sbar)

        self.supplier_table = DataTable(SUPPLIER_COLUMNS, "No suppliers registered yet.")
        self.supplier_table.setMinimumHeight(260)
        self.supplier_table.selection_changed.connect(self._load_supplier)
        ll.addWidget(self.supplier_table, 1)

        right = QGroupBox("Add / Update Supplier")
        rl = QFormLayout(right)
        rl.setSpacing(8)
        self.s_name = QLineEdit()
        self.s_phone = QLineEdit()
        self.s_email = QLineEdit()
        self.s_address = QLineEdit()
        self.s_active = QCheckBox("Supplier is Active")
        self.s_active.setChecked(True)

        rl.addRow("Supplier Name *:", self.s_name)
        rl.addRow("Contact Number *:", self.s_phone)
        rl.addRow("Email *:", self.s_email)
        rl.addRow("Address:", self.s_address)
        rl.addRow("", self.s_active)

        sbtns = QHBoxLayout()
        btn_add = QPushButton("Add Supplier")
        btn_add.clicked.connect(self._add_supplier)
        btn_upd = QPushButton("Update Selected")
        set_kind(btn_upd, "secondary")
        btn_upd.clicked.connect(self._update_supplier)
        btn_clr = QPushButton("Clear")
        set_kind(btn_clr, "secondary")
        btn_clr.clicked.connect(self._clear_supplier)
        sbtns.addWidget(btn_add)
        sbtns.addWidget(btn_upd)
        sbtns.addWidget(btn_clr)
        rl.addRow("", sbtns)

        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        lay.addWidget(split, 1)
        return w

    # ---- Tab 3: Recently Received Books --------------------------------------
    def _build_recent_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        self.recent_table = DataTable(RECEIVED_ITEM_COLUMNS, "No verified book deliveries yet.")
        self.recent_table.setMinimumHeight(320)
        lay.addWidget(self.recent_table, 1)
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
        self._refresh_suppliers()
        self._refresh_supplies()
        try:
            self.recent_table.set_rows(self.ctx.supplies.recent_received_items(100))
        except Exception as exc:
            handle_exception(self, exc)

    def _refresh_suppliers(self) -> None:
        try:
            all_sups = self.ctx.supplies.list_suppliers("")
            filtered = self.ctx.supplies.list_suppliers(self.supplier_q.text().strip())
            self.supplier_table.set_rows(filtered)
            cur_id = self.cmb_supplier.currentData()
            self.cmb_supplier.clear()
            for s in all_sups:
                if s["is_active"]:
                    self.cmb_supplier.addItem(f"{s['supplier_code']} - {s['name']}", s["id"])
            if cur_id is not None:
                idx = self.cmb_supplier.findData(cur_id)
                if idx >= 0:
                    self.cmb_supplier.setCurrentIndex(idx)
        except Exception as exc:
            handle_exception(self, exc)

    def _refresh_supplies(self) -> None:
        try:
            d_from = date(
                self.sup_date_from.date().year(),
                self.sup_date_from.date().month(),
                self.sup_date_from.date().day(),
            )
            rows = self.ctx.supplies.list_supplies(
                query=self.sup_search.text().strip(),
                status=self.sup_status.currentText(),
                date_from=d_from,
            )
            self._filtered_supplies = rows
            self.supply_table.set_rows(rows)
        except Exception as exc:
            handle_exception(self, exc)

    def _load_supplier(self) -> None:
        row = self.supplier_table.selected_row()
        if not row:
            return
        self._selected_supplier_id = row["id"]
        self.s_name.setText(row["name"])
        self.s_phone.setText(row["contact_number"])
        self.s_email.setText(row["email"])
        self.s_address.setText(row["address"])
        self.s_active.setChecked(bool(row["is_active"]))

    def _clear_supplier(self) -> None:
        self._selected_supplier_id = None
        for w in (self.s_name, self.s_phone, self.s_email, self.s_address):
            w.clear()
        self.s_active.setChecked(True)

    def _add_supplier(self) -> None:
        try:
            s = self.ctx.supplies.create_supplier(
                self.s_name.text(), self.s_phone.text(), self.s_email.text(), self.s_address.text()
            )
            show_info(self, "Supplier Added", f"Supplier '{s['name']}' registered as {s['supplier_code']}.")
            self._clear_supplier()
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def _update_supplier(self) -> None:
        if not self._selected_supplier_id:
            show_warning(self, "Select Supplier", "Select a supplier from the table first.")
            return
        try:
            s = self.ctx.supplies.update_supplier(
                self._selected_supplier_id,
                self.s_name.text(),
                self.s_phone.text(),
                self.s_email.text(),
                self.s_address.text(),
                self.s_active.isChecked(),
            )
            show_info(self, "Supplier Updated", f"Supplier {s['supplier_code']} updated.")
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def _show_supplier_history(self) -> None:
        row = self.supplier_table.selected_row()
        if not row:
            show_warning(self, "Select Supplier", "Select a supplier first.")
            return
        try:
            deliveries = self.ctx.supplies.list_supplies(supplier_id=row["id"])
            if not deliveries:
                show_info(self, "Supplier History", f"No deliveries recorded yet for {row['name']}.")
                return
            lines = [
                f"{d['supply_code']} | Inv: {d['invoice_number']} | {d['date_received']} | "
                f"{d['total_quantity']} copies | {d['status']} | {d['book_titles']}"
                for d in deliveries[:15]
            ]
            show_info(self, f"Delivery History — {row['name']}", "\n".join(lines))
        except Exception as exc:
            handle_exception(self, exc)

    def _record_supply(self, verify_now: bool) -> None:
        sup_id = self.cmb_supplier.currentData()
        if sup_id is None:
            show_warning(self, "Supplier Required", "Register and select an active external supplier first.")
            return
        if verify_now and not confirm(
            self,
            "Confirm Supply Verification",
            f"Record invoice '{self.txt_invoice.text().strip()}' and add {self.sp_qty.value()} copy(ies) to live inventory?",
            yes_text="Verify & Add Stock",
        ):
            return
        item = {
            "book_title": self.txt_title.text().strip(),
            "isbn": self.txt_isbn.text().strip(),
            "author": self.txt_author.text().strip(),
            "publisher": self.txt_publisher.text().strip(),
            "category": self.cmb_cat.currentText(),
            "edition": self.txt_edition.text().strip(),
            "publication_year": self.txt_year.text().strip() or None,
            "quantity_received": self.sp_qty.value(),
            "cost_per_copy": self.txt_cost.text().strip() or None,
            "shelf_location": self.txt_shelf.text().strip(),
            "rack_number": self.txt_rack.text().strip(),
        }
        try:
            res = self.ctx.supplies.record_supply(
                supplier_id=sup_id,
                invoice_number=self.txt_invoice.text(),
                date_received=qdate_to_date(self.dt_received.date()),
                items=[item],
                po_number=self.txt_po.text(),
                remarks=self.txt_remarks.text(),
                verify_now=verify_now,
            )
            msg = (
                f"Supply {res['supply_code']} verified and {res['total_quantity']} copies stocked."
                if res["status"] == "VERIFIED"
                else f"Supply {res['supply_code']} saved as DRAFT. Inventory unchanged until verified."
            )
            show_info(self, "Supply Saved", msg)
            for w in (self.txt_invoice, self.txt_po, self.txt_remarks, self.txt_title, self.txt_isbn,
                      self.txt_author, self.txt_publisher, self.txt_edition, self.txt_year,
                      self.txt_cost, self.txt_shelf, self.txt_rack):
                w.clear()
            self.sp_qty.setValue(1)
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def _verify_selected(self) -> None:
        row = self.supply_table.selected_row()
        if not row:
            show_info(self, "Select Supply", "Select a DRAFT supply row to verify.")
            return
        if row["status"] == "VERIFIED":
            show_info(self, "Already Verified", f"{row['supply_code']} is already verified.")
            return
        if not confirm(
            self,
            "Verify Supply & Update Inventory",
            f"Confirm receipt of {row['total_quantity']} copy(ies) on {row['supply_code']} (Invoice {row['invoice_number']})?",
            "Verified copies will immediately enter Book Catalogue and Physical Inventory.",
            yes_text="Verify & Stock",
        ):
            return
        try:
            res = self.ctx.supplies.verify_supply(row["id"])
            show_info(self, "Inventory Updated", f"{res['supply_code']} verified; stock increased by {res['total_quantity']} copy(ies).")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def _export_supplies(self, fmt: str) -> None:
        try:
            ext = "pdf" if fmt == "pdf" else "xlsx"
            settings.EXPORT_DIR.mkdir(parents=True, exist_ok=True)
            chosen, _ = QFileDialog.getSaveFileName(
                self, f"Export Supply Report ({fmt.upper()})",
                str(settings.EXPORT_DIR / f"book_supplies_{date.today():%Y%m%d}.{ext}"),
                "PDF Files (*.pdf)" if fmt == "pdf" else "Excel Files (*.xlsx)",
            )
            if not chosen:
                return
            df = pd.DataFrame([
                {
                    "Supply ID": r["supply_code"],
                    "Supplier": r["supplier_name"],
                    "Invoice": r["invoice_number"],
                    "Date Received": str(r["date_received"]),
                    "Books": r["book_titles"],
                    "Qty": r["total_quantity"],
                    "Total Cost": r["total_cost"],
                    "Status": r["status"],
                }
                for r in self._filtered_supplies
            ])
            summary = [f"Total Supplies: {len(df)}"]
            if fmt == "pdf":
                export_pdf(df, chosen, "LibriQ Book Supply Report", summary)
            else:
                export_excel(df, chosen, "LibriQ Book Supply Report", summary)
            show_info(self, "Export Complete", f"Saved supply report to:\n{chosen}")
        except Exception as exc:
            handle_exception(self, exc)
