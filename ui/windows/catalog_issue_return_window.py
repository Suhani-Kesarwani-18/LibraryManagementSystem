"""Combined Issue & Return Books screen for Catalog Manager (two tabs on one unified page)."""
from __future__ import annotations

from datetime import timedelta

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
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config import settings
from services.container import AppContext
from services.permissions import PERM_CIRCULATE, has_session_permission
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.widgets.masked_inputs import make_date_edit, qdate_to_date
from ui.windows.base_page import BasePage

ISSUE_STUDENT_COLUMNS = [
    ("member_code", "Student ID"),
    ("full_name", "Student Name"),
    ("email", "Student Email"),
    ("member_type", "Type"),
    ("status", "Status"),
]

ISSUE_BOOK_COLUMNS = [
    ("book_code", "Book ID"),
    ("isbn", "ISBN"),
    ("title", "Book Title"),
    ("author", "Author"),
    ("category", "Category"),
    ("available_copies", "Available Copies"),
    ("shelf_location", "Shelf"),
]

RETURN_STUDENT_COLUMNS = [
    ("member_code", "Student ID"),
    ("full_name", "Student Name"),
    ("email", "Student Email"),
    ("status", "Status"),
]

RETURN_LOAN_COLUMNS = [
    ("id", "Issue ID"),
    ("book_code", "Book ID"),
    ("copy_code", "Copy"),
    ("title", "Book Title"),
    ("issue_date", "Issue Date"),
    ("due_date", "Due Date"),
    ("status", "Status"),
    ("overdue_days", "Overdue Days"),
    ("fine", "Fine Amount"),
]


class CatalogIssueReturnWindow(BasePage):
    """Single combined page providing Issue Book and Return Book tabs for Catalog Manager."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Issue & Return Books",
            "Issue books to eligible students and process book returns with condition tracking and automatic fine calculation.",
            scrollable=True,
        )
        self.ctx = ctx

        # Issue tab state
        self._iss_member: dict | None = None
        self._iss_book: dict | None = None
        self._iss_active_loans: int = 0

        # Return tab state
        self._ret_member: dict | None = None
        self._ret_loan: dict | None = None

        # ---- Access Guard Banner ---------------------------------------------
        self.access_banner = QLabel(
            "Access Denied: Only the authorized Catalog Manager can perform routine Book Issue and Return operations."
        )
        self.access_banner.setWordWrap(True)
        self.access_banner.setStyleSheet(
            "background-color: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; "
            "border-radius: 6px; padding: 10px 14px; font-weight: 600; font-size: 9.5pt;"
        )
        self.root.addWidget(self.access_banner)

        # ---- Segmented Tabs: Issue Book | Return Book ------------------------
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_issue_tab(), get_icon("book_issue", color="#0d9488", size=15), "Issue Book")
        self.tabs.addTab(self._build_return_tab(), get_icon("book_return", color="#0284c7", size=15), "Return Book")
        self.root.addWidget(self.tabs, 1)

        self.refresh()

    def select_tab(self, target: int | str) -> None:
        """Activate Issue Book (0) or Return Book (1) tab programmatically."""
        if isinstance(target, str):
            idx = 1 if "return" in target.lower() else 0
        else:
            idx = 1 if int(target) == 1 else 0
        self.tabs.setCurrentIndex(idx)

    # =========================================================================
    # TAB 1: ISSUE BOOK SECTION
    # =========================================================================
    def _build_issue_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 10, 0, 0)
        lay.setSpacing(10)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        # Left: Search Student
        stu_box = QGroupBox("1. Search & Select Registered Student")
        stu_lay = QVBoxLayout(stu_box)
        stu_bar = QHBoxLayout()
        self.iss_stu_query = QLineEdit()
        self.iss_stu_query.setPlaceholderText("Search by Student ID, Name, or Email...")
        self.iss_stu_query.returnPressed.connect(self._search_issue_students)
        btn_stu = QPushButton("Find")
        btn_stu.clicked.connect(self._search_issue_students)
        stu_bar.addWidget(self.iss_stu_query, 1)
        stu_bar.addWidget(btn_stu)
        stu_lay.addLayout(stu_bar)

        self.student_table = DataTable(ISSUE_STUDENT_COLUMNS, "No matching students found.")
        self.student_table.setMinimumHeight(165)
        self.student_table.selection_changed.connect(self._on_issue_student_selected)
        stu_lay.addWidget(self.student_table)

        stu_card = QFrame()
        stu_card.setObjectName("card")
        sf = QFormLayout(stu_card)
        sf.setContentsMargins(10, 8, 10, 8)
        self.lbl_stu_id = QLabel("—")
        self.lbl_stu_name = QLabel("No student selected")
        self.lbl_stu_email = QLabel("—")
        self.lbl_stu_status = QLabel("—")
        self.lbl_stu_loans = QLabel("—")
        for cap, lbl in (
            ("Student ID:", self.lbl_stu_id),
            ("Student Name:", self.lbl_stu_name),
            ("Student Email:", self.lbl_stu_email),
            ("Account Status:", self.lbl_stu_status),
            ("Active Loans:", self.lbl_stu_loans),
        ):
            lbl.setStyleSheet("color: #0f172a; font-weight: 600;")
            sf.addRow(cap, lbl)
        stu_lay.addWidget(stu_card)
        split.addWidget(stu_box)

        # Right: Search Book
        bk_box = QGroupBox("2. Select Available Book & Copy")
        bk_lay = QVBoxLayout(bk_box)
        bk_bar = QHBoxLayout()
        self.iss_bk_query = QLineEdit()
        self.iss_bk_query.setPlaceholderText("Search by Book ID, Title, ISBN, or Author...")
        self.iss_bk_query.returnPressed.connect(self._search_issue_books)
        btn_bk = QPushButton("Find")
        btn_bk.clicked.connect(self._search_issue_books)
        bk_bar.addWidget(self.iss_bk_query, 1)
        bk_bar.addWidget(btn_bk)
        bk_lay.addLayout(bk_bar)

        self.book_table = DataTable(ISSUE_BOOK_COLUMNS, "No matching books found.")
        self.book_table.setMinimumHeight(165)
        self.book_table.selection_changed.connect(self._on_issue_book_selected)
        bk_lay.addWidget(self.book_table)

        bk_card = QFrame()
        bk_card.setObjectName("card")
        bf = QFormLayout(bk_card)
        bf.setContentsMargins(10, 8, 10, 8)
        self.lbl_bk_id = QLabel("—")
        self.lbl_bk_title = QLabel("No book selected")
        self.lbl_bk_avail = QLabel("—")
        self.copy_combo = QComboBox()
        for cap, wid in (
            ("Book ID:", self.lbl_bk_id),
            ("Book Title:", self.lbl_bk_title),
            ("Available Copies:", self.lbl_bk_avail),
            ("Copy Barcode *:", self.copy_combo),
        ):
            if isinstance(wid, QLabel):
                wid.setStyleSheet("color: #0f172a; font-weight: 600;")
            bf.addRow(cap, wid)
        bk_lay.addWidget(bk_card)
        split.addWidget(bk_box)

        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        lay.addWidget(split)

        # Issue Form Summary & Action
        iss_box = QGroupBox("3. Issue Transaction Details & Confirmation")
        iss_lay = QVBoxLayout(iss_box)
        row = QHBoxLayout()
        left_form = QFormLayout()
        self.issue_date = make_date_edit(maximum_today=True)
        self.issue_date.dateChanged.connect(self._update_issue_summary)
        self.lbl_due = QLabel("")
        self.lbl_issued_by = QLabel("")
        self.cmb_reservation = QComboBox()
        self.cmb_reservation.addItem("None (Direct Issue)", None)
        self.lbl_due.setStyleSheet("color: #0f766e; font-weight: 700;")
        self.lbl_issued_by.setStyleSheet("color: #0f172a; font-weight: 600;")
        left_form.addRow("Issue Date:", self.issue_date)
        left_form.addRow("Due Date:", self.lbl_due)
        left_form.addRow("Reservation Hold:", self.cmb_reservation)
        left_form.addRow("Issued By:", self.lbl_issued_by)

        self.issue_validation_banner = QLabel("Select a student and an available book copy.")
        self.issue_validation_banner.setWordWrap(True)
        self.issue_validation_banner.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #e2e8f0; padding: 10px; border-radius: 6px;"
        )
        row.addLayout(left_form, 1)
        row.addWidget(self.issue_validation_banner, 2)
        iss_lay.addLayout(row)

        btns = QHBoxLayout()
        self.btn_issue = QPushButton("Confirm & Issue Book")
        self.btn_issue.setIcon(get_icon("book_issue", color="#ffffff", size=15))
        self.btn_issue.clicked.connect(self.issue)
        btn_reset = QPushButton("Reset Issue Form")
        set_kind(btn_reset, "secondary")
        btn_reset.clicked.connect(self._reset_issue)
        btns.addWidget(self.btn_issue)
        btns.addWidget(btn_reset)
        btns.addStretch()
        iss_lay.addLayout(btns)
        lay.addWidget(iss_box)
        return w

    # =========================================================================
    # TAB 2: RETURN BOOK SECTION
    # =========================================================================
    def _build_return_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 10, 0, 0)
        lay.setSpacing(10)

        stu_box = QGroupBox("1. Search Student to View Currently Issued Books")
        sl = QVBoxLayout(stu_box)
        bar = QHBoxLayout()
        self.ret_stu_query = QLineEdit()
        self.ret_stu_query.setPlaceholderText("Search Student ID, Name, or Email...")
        self.ret_stu_query.returnPressed.connect(self._search_return_students)
        btn_s = QPushButton("Find")
        btn_s.clicked.connect(self._search_return_students)
        bar.addWidget(self.ret_stu_query, 1)
        bar.addWidget(btn_s)
        sl.addLayout(bar)

        self.ret_student_table = DataTable(RETURN_STUDENT_COLUMNS, "No matching students found.")
        self.ret_student_table.setMinimumHeight(140)
        self.ret_student_table.selection_changed.connect(self._on_return_student_selected)
        sl.addWidget(self.ret_student_table)
        lay.addWidget(stu_box)

        loans_box = QGroupBox("2. Currently Issued Books for Selected Student")
        ll = QVBoxLayout(loans_box)
        self.loans_table = DataTable(RETURN_LOAN_COLUMNS, "Select a student above to display their active issued books.")
        self.loans_table.setMinimumHeight(165)
        self.loans_table.selection_changed.connect(self._on_return_loan_selected)
        ll.addWidget(self.loans_table)
        lay.addWidget(loans_box)

        ret_box = QGroupBox("3. Return Details, Fine Calculation & Book Condition")
        rf_outer = QVBoxLayout(ret_box)
        cols = QHBoxLayout()
        f1 = QFormLayout()
        self.lbl_ret_stu_id = QLabel("—")
        self.lbl_ret_stu_name = QLabel("—")
        self.lbl_ret_book_id = QLabel("—")
        self.lbl_ret_book_title = QLabel("No issued book selected")
        self.lbl_ret_issue_date = QLabel("—")
        for cap, lbl in (
            ("Student ID:", self.lbl_ret_stu_id),
            ("Student Name:", self.lbl_ret_stu_name),
            ("Book ID:", self.lbl_ret_book_id),
            ("Book Title:", self.lbl_ret_book_title),
            ("Issue Date:", self.lbl_ret_issue_date),
        ):
            lbl.setStyleSheet("color: #0f172a; font-weight: 600;")
            f1.addRow(cap, lbl)

        f2 = QFormLayout()
        self.lbl_ret_due_date = QLabel("—")
        self.return_date = make_date_edit(maximum_today=True)
        self.return_date.dateChanged.connect(self._update_return_preview)
        self.lbl_ret_overdue = QLabel("0")
        self.lbl_ret_fine = QLabel(f"{settings.CURRENCY_SYMBOL}0.00")
        self.cmb_condition = QComboBox()
        self.cmb_condition.addItems(["Good", "Damaged", "Lost"])
        self.cmb_condition.currentIndexChanged.connect(self._update_return_preview)
        self.lbl_returned_by = QLabel("")
        for lbl in (self.lbl_ret_due_date, self.lbl_ret_overdue, self.lbl_ret_fine, self.lbl_returned_by):
            lbl.setStyleSheet("color: #0f172a; font-weight: 600;")

        f2.addRow("Due Date:", self.lbl_ret_due_date)
        f2.addRow("Actual Return Date:", self.return_date)
        f2.addRow("Overdue Days:", self.lbl_ret_overdue)
        f2.addRow("Fine Amount:", self.lbl_ret_fine)
        f2.addRow("Book Condition *:", self.cmb_condition)
        f2.addRow("Returned By:", self.lbl_returned_by)

        cols.addLayout(f1, 1)
        cols.addLayout(f2, 1)
        rf_outer.addLayout(cols)

        self.ret_summary_banner = QLabel("Select an issued book from the student's active loans.")
        self.ret_summary_banner.setWordWrap(True)
        self.ret_summary_banner.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #e2e8f0; padding: 8px 12px; border-radius: 6px;"
        )
        rf_outer.addWidget(self.ret_summary_banner)

        r_btns = QHBoxLayout()
        self.btn_return = QPushButton("Confirm & Return Book")
        set_kind(self.btn_return, "navy")
        self.btn_return.setIcon(get_icon("book_return", color="#ffffff", size=15))
        self.btn_return.clicked.connect(self.return_book)
        r_btns.addWidget(self.btn_return)
        r_btns.addStretch()
        rf_outer.addLayout(r_btns)
        lay.addWidget(ret_box)
        return w

    # =========================================================================
    # SHARED GUARD & HANDLERS
    # =========================================================================
    def _apply_access_guard(self) -> bool:
        allowed = has_session_permission(self.ctx.audit, PERM_CIRCULATE)
        self.access_banner.setVisible(not allowed)
        self.btn_issue.setEnabled(allowed)
        self.btn_return.setEnabled(allowed)
        return allowed

    def _search_issue_students(self) -> None:
        try:
            self.student_table.set_rows(self.ctx.search.search_members(self.iss_stu_query.text().strip()))
        except Exception as exc:
            handle_exception(self, exc)

    def _search_issue_books(self) -> None:
        try:
            self.book_table.set_rows(self.ctx.search.search_books(self.iss_bk_query.text().strip()))
        except Exception as exc:
            handle_exception(self, exc)

    def _search_return_students(self) -> None:
        try:
            self.ret_student_table.set_rows(self.ctx.search.search_members(self.ret_stu_query.text().strip()))
        except Exception as exc:
            handle_exception(self, exc)

    def _on_issue_student_selected(self) -> None:
        row = self.student_table.selected_row()
        self._iss_member = row
        if not row:
            self._iss_active_loans = 0
            for lbl in (self.lbl_stu_id, self.lbl_stu_email, self.lbl_stu_status, self.lbl_stu_loans):
                lbl.setText("—")
            self.lbl_stu_name.setText("No student selected")
            self._update_issue_summary()
            return
        try:
            s = self.ctx.members.get_member_summary(row["id"])
            self._iss_active_loans = int(s["active_loans"])
        except Exception:
            self._iss_active_loans = 0
        self.lbl_stu_id.setText(row["member_code"])
        self.lbl_stu_name.setText(row["full_name"])
        self.lbl_stu_email.setText(row.get("email", ""))
        self.lbl_stu_status.setText(row.get("status", ""))
        self.lbl_stu_loans.setText(f"{self._iss_active_loans} / {settings.MAX_ACTIVE_LOANS_PER_MEMBER}")
        self._refresh_matching_reservations()
        self._update_issue_summary()

    def _on_issue_book_selected(self) -> None:
        row = self.book_table.selected_row()
        self._iss_book = row
        self.copy_combo.clear()
        if not row:
            self.lbl_bk_id.setText("—")
            self.lbl_bk_title.setText("No book selected")
            self.lbl_bk_avail.setText("—")
            self._refresh_matching_reservations()
            self._update_issue_summary()
            return
        self.lbl_bk_id.setText(row["book_code"])
        self.lbl_bk_title.setText(row["title"])
        self.lbl_bk_avail.setText(f"{row.get('available_copies', 0)} / {row.get('total_copies', 0)}")
        copies = self.ctx.books.available_copies(row["book_code"])
        self.copy_combo.addItems([c["copy_code"] for c in copies])
        self._refresh_matching_reservations()
        self._update_issue_summary()

    def _refresh_matching_reservations(self) -> None:
        self.cmb_reservation.clear()
        self.cmb_reservation.addItem("None (Direct Issue)", None)
        if not self._iss_member or not self._iss_book:
            return
        try:
            holds = self.ctx.reservations.list_reservations(status="All", member_id=self._iss_member["id"])
            matching = [
                h for h in holds
                if h.get("book_id") == self._iss_book["id"] and h.get("status") in ("PENDING", "NOTIFIED")
            ]
            for h in matching:
                self.cmb_reservation.addItem(
                    f"Fulfill Hold #{h['id']} ({h['status']} • {h['reservation_date']})",
                    h["id"],
                )
            if matching:
                self.cmb_reservation.setCurrentIndex(1)
        except Exception:
            pass

    def _update_issue_summary(self) -> None:
        iss_d = qdate_to_date(self.issue_date.date())
        due_d = iss_d + timedelta(days=settings.LOAN_PERIOD_DAYS)
        self.lbl_due.setText(f"{due_d:%d-%b-%Y}")
        uid = self.ctx.audit.current_user_id
        uname = self.ctx.audit.current_user or "System"
        self.lbl_issued_by.setText(f"#{uid} ({uname})" if uid is not None else uname)

        errs: list[str] = []
        if not self._iss_member:
            errs.append("Select a student.")
        else:
            if self._iss_member.get("status") != "ACTIVE":
                errs.append(f"Account is {self._iss_member.get('status')}.")
            if self._iss_active_loans >= settings.MAX_ACTIVE_LOANS_PER_MEMBER:
                errs.append("Borrowing limit reached.")
        if not self._iss_book or not self.copy_combo.currentText():
            errs.append("Select a book with available copies.")
        elif self._iss_book.get("book_status") == "ARCHIVED":
            errs.append("Book is ARCHIVED.")

        if errs:
            self.issue_validation_banner.setText("Poka-Yoke Validation: " + " | ".join(errs))
            self.issue_validation_banner.setStyleSheet(
                "background-color: #fffbeb; border: 1px solid #fde68a; color: #92400e; padding: 10px; border-radius: 6px;"
            )
        else:
            self.issue_validation_banner.setText(
                f"Ready: Issue '{self._iss_book['title']}' ({self.copy_combo.currentText()}) "
                f"to {self._iss_member['full_name']} ({self._iss_member['member_code']}) | Due {due_d:%d-%b-%Y}"
            )
            self.issue_validation_banner.setStyleSheet(
                "background-color: #f0fdf4; border: 1px solid #bbf7d0; color: #15803d; padding: 10px; border-radius: 6px; font-weight: 600;"
            )

    def issue(self) -> None:
        if not self._apply_access_guard():
            msg = "Access denied. Only the authorized Catalog Manager can perform routine Book Issue operations."
            self.ctx.audit.log_activity("UNAUTHORIZED_ACCESS", msg, "Security", PERM_CIRCULATE, result="DENIED")
            show_warning(self, "Access Denied", msg)
            return
        if not self._iss_member or not self._iss_book or not self.copy_combo.currentText():
            show_warning(self, "Selection Required", "Select an active student and an available book copy first.")
            return
        issue_date = qdate_to_date(self.issue_date.date())
        due_date = issue_date + timedelta(days=settings.LOAN_PERIOD_DAYS)
        copy_code = self.copy_combo.currentText()
        member_code = self._iss_member["member_code"]
        if not confirm(
            self,
            "Confirm Issue",
            f"Issue '{self._iss_book['title']}' ({copy_code}) to {self._iss_member['full_name']} ({member_code})?",
            f"Issue Date: {issue_date:%d-%b-%Y}\nDue Date: {due_date:%d-%b-%Y}\nIssued By: {self.lbl_issued_by.text()}",
            yes_text="Confirm & Issue",
        ):
            return
        try:
            res_id = self.cmb_reservation.currentData()
            res = self.ctx.circulation.issue_book(copy_code, member_code, issue_date, reservation_id=res_id)
            extra = f"\nReservation #{res['fulfilled_reservation_id']} marked FULFILLED." if res.get("fulfilled_reservation_id") else ""
            show_info(self, "Book Issued", f"Issue ID #{res['transaction_id']} saved.\nDue: {res['due_date']:%d-%b-%Y}{extra}")
            self._reset_issue()
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def _reset_issue(self) -> None:
        self._iss_member = None
        self._iss_book = None
        self.iss_stu_query.clear()
        self.iss_bk_query.clear()
        self._search_issue_students()
        self._search_issue_books()
        self._on_issue_student_selected()
        self._on_issue_book_selected()

    def _on_return_student_selected(self) -> None:
        row = self.ret_student_table.selected_row()
        self._ret_member = row
        self._ret_loan = None
        if not row:
            self.loans_table.set_rows([])
            self._update_return_preview()
            return
        self.lbl_ret_stu_id.setText(row["member_code"])
        self.lbl_ret_stu_name.setText(row["full_name"])
        try:
            loans = [ln for ln in self.ctx.members.get_member_loans(row["id"]) if ln.get("returned_date") is None]
            self.loans_table.set_rows(loans)
        except Exception as exc:
            handle_exception(self, exc)
        self._update_return_preview()

    def _on_return_loan_selected(self) -> None:
        self._ret_loan = self.loans_table.selected_row()
        self._update_return_preview()

    def _update_return_preview(self) -> None:
        uid = self.ctx.audit.current_user_id
        uname = self.ctx.audit.current_user or "System"
        self.lbl_returned_by.setText(f"#{uid} ({uname})" if uid is not None else uname)

        if not self._ret_loan:
            if not self._ret_member:
                self.lbl_ret_stu_id.setText("—")
                self.lbl_ret_stu_name.setText("—")
            self.lbl_ret_book_id.setText("—")
            self.lbl_ret_book_title.setText("No issued book selected")
            self.lbl_ret_issue_date.setText("—")
            self.lbl_ret_due_date.setText("—")
            self.lbl_ret_overdue.setText("0")
            self.lbl_ret_fine.setText(f"{settings.CURRENCY_SYMBOL}0.00")
            self.ret_summary_banner.setText("Select an issued book from the student's active loans.")
            return

        ln = self._ret_loan
        self.lbl_ret_stu_id.setText(ln["member_code"])
        self.lbl_ret_stu_name.setText(ln["member_name"])
        self.lbl_ret_book_id.setText(f"{ln['book_code']} ({ln['copy_code']})")
        self.lbl_ret_book_title.setText(ln["title"])
        self.lbl_ret_issue_date.setText(f"{ln['issue_date']:%d-%b-%Y}")
        self.lbl_ret_due_date.setText(f"{ln['due_date']:%d-%b-%Y}")

        if not has_session_permission(self.ctx.audit, PERM_CIRCULATE):
            self.ret_summary_banner.setText("Access denied: Catalog Manager permission required.")
            return

        try:
            info = self.ctx.circulation.preview_return(ln["copy_code"], qdate_to_date(self.return_date.date()))
            self.lbl_ret_overdue.setText(f"{info['overdue_days']} day(s)")
            self.lbl_ret_fine.setText(f"{settings.CURRENCY_SYMBOL}{info['fine']:.2f}")
            cond = self.cmb_condition.currentText()
            inv_note = (
                "Available Stock +1 (Good)"
                if cond == "Good"
                else ("Damaged -> WITHDRAWN (Not Available)" if cond == "Damaged" else "Lost -> LOST (Not Available)")
            )
            self.ret_summary_banner.setText(
                f"Issue #{ln['id']} | Overdue: {info['overdue_days']} day(s) | "
                f"Fine: {settings.CURRENCY_SYMBOL}{info['fine']:.2f} | {inv_note}"
            )
        except Exception as exc:
            self.ret_summary_banner.setText(str(exc))

    def return_book(self) -> None:
        if not self._apply_access_guard():
            msg = "Access denied. Only the authorized Catalog Manager can perform routine Book Return operations."
            self.ctx.audit.log_activity("UNAUTHORIZED_ACCESS", msg, "Security", PERM_CIRCULATE, result="DENIED")
            show_warning(self, "Access Denied", msg)
            return
        if not self._ret_loan:
            show_warning(self, "Select Issued Book", "Select one active issued book row first.")
            return
        cond = self.cmb_condition.currentText()
        ret_date = qdate_to_date(self.return_date.date())
        copy_code = self._ret_loan["copy_code"]
        if not confirm(
            self,
            "Confirm Return Transaction",
            f"Process return for '{self._ret_loan['title']}' ({copy_code}) in '{cond}' condition?",
            self.ret_summary_banner.text(),
            yes_text="Confirm & Return",
        ):
            return
        try:
            res = self.ctx.circulation.return_book(copy_code, ret_date, condition=cond)
            show_info(
                self,
                "Book Returned",
                f"Return saved (Issue #{res['transaction_id']}).\n"
                f"Condition: {res['condition']} (Copy status: {res['copy_status']})\n"
                f"Overdue: {res['overdue_days']} day(s) | Fine: {settings.CURRENCY_SYMBOL}{res['fine']:.2f}",
            )
            self._ret_loan = None
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def refresh(self) -> None:
        self._apply_access_guard()
        self._search_issue_students()
        self._search_issue_books()
        self._search_return_students()
        self._update_issue_summary()
        if self._ret_member:
            self._on_return_student_selected()
        else:
            self._update_return_preview()
