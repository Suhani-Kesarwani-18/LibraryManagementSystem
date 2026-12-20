"""Librarian Book Issue screen: guided 4-step Poka-Yoke issue workflow."""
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
    QVBoxLayout,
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

STUDENT_COLUMNS = [
    ("member_code", "Student ID"),
    ("full_name", "Name"),
    ("email", "Email"),
    ("member_type", "Type"),
    ("status", "Status"),
]

BOOK_COLUMNS = [
    ("book_code", "Book ID"),
    ("title", "Book Title"),
    ("author", "Author"),
    ("category", "Category"),
    ("available_copies", "Available Copies"),
    ("shelf_location", "Shelf No."),
]


class LibrarianIssueWindow(BasePage):
    """Step-by-step Book Issue module accessible only to the designated Librarian."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Issue Book",
            "Search one student, select an available book copy, verify borrowing rules, and save the issue transaction.",
            scrollable=True,
        )
        self.ctx = ctx
        self._selected_member: dict | None = None
        self._selected_book: dict | None = None
        self._selected_active_loans: int = 0

        # ---- Access Guard Banner ---------------------------------------------
        self.access_banner = QLabel(
            "Access Denied: Only the single authorized Librarian can perform Book Issue operations."
        )
        self.access_banner.setWordWrap(True)
        self.access_banner.setStyleSheet(
            "background-color: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; "
            "border-radius: 6px; padding: 10px 14px; font-weight: 600; font-size: 9.5pt;"
        )
        self.root.addWidget(self.access_banner)

        # ---- Step 1 & Step 2 Split -------------------------------------------
        top_split = QSplitter(Qt.Orientation.Horizontal)
        top_split.setChildrenCollapsible(False)

        # Step 1: Search Student
        stu_box = QGroupBox("Step 1: Search & Select Student (1 at a time)")
        stu_box.setMinimumWidth(0)
        stu_lay = QVBoxLayout(stu_box)
        stu_lay.setSpacing(8)

        stu_bar = QHBoxLayout()
        self.stu_query = QLineEdit()
        self.stu_query.setPlaceholderText("Search Student ID, Name, or Email...")
        self.stu_query.returnPressed.connect(self._search_students)
        btn_stu = QPushButton("Find")
        btn_stu.setIcon(get_icon("search", color="#ffffff", size=14))
        btn_stu.clicked.connect(self._search_students)
        stu_bar.addWidget(self.stu_query, 1)
        stu_bar.addWidget(btn_stu)
        stu_lay.addLayout(stu_bar)

        self.student_table = DataTable(STUDENT_COLUMNS, "No matching patrons found.")
        self.student_table.setMinimumHeight(160)
        self.student_table.setMinimumWidth(0)
        self.student_table.selection_changed.connect(self._on_student_selected)
        stu_lay.addWidget(self.student_table)

        self.student_card = QFrame()
        self.student_card.setObjectName("card")
        sc_form = QFormLayout(self.student_card)
        sc_form.setContentsMargins(10, 8, 10, 8)
        sc_form.setSpacing(4)
        self.lbl_stu_id = QLabel("—")
        self.lbl_stu_name = QLabel("No student selected")
        self.lbl_stu_course = QLabel("—")
        self.lbl_stu_sem = QLabel("—")
        self.lbl_stu_contact = QLabel("—")
        self.lbl_stu_status = QLabel("—")
        self.lbl_stu_loans = QLabel("—")
        for cap, w in (
            ("Student ID:", self.lbl_stu_id),
            ("Name:", self.lbl_stu_name),
            ("Course / Branch:", self.lbl_stu_course),
            ("Semester:", self.lbl_stu_sem),
            ("Contact Info:", self.lbl_stu_contact),
            ("Account Status:", self.lbl_stu_status),
            ("Active Borrowings:", self.lbl_stu_loans),
        ):
            w.setStyleSheet("color: #0f172a; font-weight: 600;")
            sc_form.addRow(cap, w)
        stu_lay.addWidget(self.student_card)
        top_split.addWidget(stu_box)

        # Step 2: Select Book
        book_box = QGroupBox("Step 2: Search & Select Book (Available > 0)")
        book_box.setMinimumWidth(0)
        book_lay = QVBoxLayout(book_box)
        book_lay.setSpacing(8)

        book_bar = QHBoxLayout()
        self.book_query = QLineEdit()
        self.book_query.setPlaceholderText("Search Book ID, Title, ISBN, or Author...")
        self.book_query.returnPressed.connect(self._search_books)
        btn_book = QPushButton("Find")
        btn_book.setIcon(get_icon("search", color="#ffffff", size=14))
        btn_book.clicked.connect(self._search_books)
        book_bar.addWidget(self.book_query, 1)
        book_bar.addWidget(btn_book)
        book_lay.addLayout(book_bar)

        self.book_table = DataTable(BOOK_COLUMNS, "No matching books found.")
        self.book_table.setMinimumHeight(160)
        self.book_table.setMinimumWidth(0)
        self.book_table.selection_changed.connect(self._on_book_selected)
        book_lay.addWidget(self.book_table)

        self.book_card = QFrame()
        self.book_card.setObjectName("card")
        bk_form = QFormLayout(self.book_card)
        bk_form.setContentsMargins(10, 8, 10, 8)
        bk_form.setSpacing(4)
        self.lbl_bk_title = QLabel("No book selected")
        self.lbl_bk_author = QLabel("—")
        self.lbl_bk_cat = QLabel("—")
        self.lbl_bk_avail = QLabel("—")
        self.lbl_bk_shelf = QLabel("—")
        self.copy_combo = QComboBox()
        for cap, w in (
            ("Book Title:", self.lbl_bk_title),
            ("Author:", self.lbl_bk_author),
            ("Category:", self.lbl_bk_cat),
            ("Available Copies:", self.lbl_bk_avail),
            ("Shelf Number:", self.lbl_bk_shelf),
            ("Available Copy *:", self.copy_combo),
        ):
            if isinstance(w, QLabel):
                w.setStyleSheet("color: #0f172a; font-weight: 600;")
            bk_form.addRow(cap, w)
        book_lay.addWidget(self.book_card)
        top_split.addWidget(book_box)
        top_split.setStretchFactor(0, 1)
        top_split.setStretchFactor(1, 1)

        self.root.addWidget(top_split)

        # ---- Step 3 & Step 4: Issue Rules, Preview & Save Transaction --------
        issue_box = QGroupBox("Step 3 & Step 4: Verify Rules, Preview Dates & Save Transaction")
        issue_lay = QVBoxLayout(issue_box)
        issue_lay.setSpacing(10)

        form_row = QHBoxLayout()
        form_row.setSpacing(16)
        self.issue_date = make_date_edit(maximum_today=True)
        self.issue_date.dateChanged.connect(self._update_summary)

        self.due_date_lbl = QLabel("")
        self.due_date_lbl.setStyleSheet("color: #0f766e; font-weight: 700; font-size: 10pt;")

        self.librarian_lbl = QLabel("")
        self.librarian_lbl.setStyleSheet("color: #334155; font-weight: 600;")

        form_left = QFormLayout()
        form_left.addRow("Issue Date:", self.issue_date)
        form_left.addRow("Auto Due Date:", self.due_date_lbl)
        form_left.addRow("Librarian Operator:", self.librarian_lbl)
        form_row.addLayout(form_left, 1)

        self.validation_banner = QLabel("Select a student and an available book to verify eligibility.")
        self.validation_banner.setWordWrap(True)
        self.validation_banner.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #e2e8f0; color: #475569; "
            "padding: 10px 12px; border-radius: 6px; font-size: 9pt;"
        )
        form_row.addWidget(self.validation_banner, 2)
        issue_lay.addLayout(form_row)

        btn_row = QHBoxLayout()
        self.btn_issue = QPushButton("Confirm & Save Issue Transaction")
        self.btn_issue.setIcon(get_icon("book_issue", color="#ffffff", size=16))
        self.btn_issue.clicked.connect(self.issue)
        btn_clear = QPushButton("Reset Selection")
        set_kind(btn_clear, "secondary")
        btn_clear.setIcon(get_icon("reset", color="#1e293b", size=14))
        btn_clear.clicked.connect(self._reset_selection)
        btn_row.addWidget(self.btn_issue)
        btn_row.addWidget(btn_clear)
        btn_row.addStretch()
        issue_lay.addLayout(btn_row)

        self.root.addWidget(issue_box)
        self.refresh()

    def _apply_access_guard(self) -> bool:
        allowed = has_session_permission(self.ctx.audit, PERM_CIRCULATE)
        self.access_banner.setVisible(not allowed)
        self.btn_issue.setEnabled(allowed)
        return allowed

    def _search_students(self) -> None:
        try:
            rows = self.ctx.search.search_members(self.stu_query.text().strip())
            self.student_table.set_rows(rows)
        except Exception as exc:
            handle_exception(self, exc)

    def _search_books(self) -> None:
        try:
            rows = self.ctx.search.search_books(self.book_query.text().strip())
            self.book_table.set_rows(rows)
        except Exception as exc:
            handle_exception(self, exc)

    def _on_student_selected(self) -> None:
        row = self.student_table.selected_row()
        self._selected_member = row
        if not row:
            self._selected_active_loans = 0
            self.lbl_stu_id.setText("—")
            self.lbl_stu_name.setText("No student selected")
            self.lbl_stu_course.setText("—")
            self.lbl_stu_sem.setText("—")
            self.lbl_stu_contact.setText("—")
            self.lbl_stu_status.setText("—")
            self.lbl_stu_loans.setText("—")
            self._update_summary()
            return

        try:
            summary = self.ctx.members.get_member_summary(row["id"])
            self._selected_active_loans = int(summary["active_loans"])
        except Exception:
            self._selected_active_loans = 0

        self.lbl_stu_id.setText(row["member_code"])
        self.lbl_stu_name.setText(row["full_name"])
        self.lbl_stu_course.setText(row.get("course_branch") or row.get("member_type") or "Student")
        self.lbl_stu_sem.setText(row.get("semester") or "N/A")
        self.lbl_stu_contact.setText(f"{row.get('email', '')} | {row.get('phone', '')}")
        status = row.get("status", "")
        color = "#15803d" if status == "ACTIVE" else "#dc2626"
        self.lbl_stu_status.setText(status)
        self.lbl_stu_status.setStyleSheet(f"color: {color}; font-weight: 700;")
        self.lbl_stu_loans.setText(f"{self._selected_active_loans} / {settings.MAX_ACTIVE_LOANS_PER_MEMBER}")
        self._update_summary()

    def _on_book_selected(self) -> None:
        row = self.book_table.selected_row()
        self._selected_book = row
        self.copy_combo.clear()
        if not row:
            self.lbl_bk_title.setText("No book selected")
            self.lbl_bk_author.setText("—")
            self.lbl_bk_cat.setText("—")
            self.lbl_bk_avail.setText("—")
            self.lbl_bk_shelf.setText("—")
            self._update_summary()
            return

        self.lbl_bk_title.setText(f"{row['title']} ({row['book_code']})")
        self.lbl_bk_author.setText(row.get("author", "—"))
        self.lbl_bk_cat.setText(row.get("category", "—"))
        avail = int(row.get("available_copies") or 0)
        avail_color = "#15803d" if avail > 0 else "#dc2626"
        self.lbl_bk_avail.setText(f"{avail} of {row.get('total_copies', 0)}")
        self.lbl_bk_avail.setStyleSheet(f"color: {avail_color}; font-weight: 700;")
        self.lbl_bk_shelf.setText(row.get("shelf_location") or "General Stack")

        copies = self.ctx.books.available_copies(row["book_code"])
        self.copy_combo.addItems([c["copy_code"] for c in copies])
        self._update_summary()

    def _update_summary(self) -> None:
        iss_dt = qdate_to_date(self.issue_date.date())
        due_dt = iss_dt + timedelta(days=settings.LOAN_PERIOD_DAYS)
        self.due_date_lbl.setText(f"{due_dt:%d-%b-%Y} ({settings.LOAN_PERIOD_DAYS} days)")
        uid = self.ctx.audit.current_user_id
        uname = self.ctx.audit.current_user or "System"
        self.librarian_lbl.setText(f"#{uid} ({uname})" if uid is not None else uname)

        issues: list[str] = []
        if not self._selected_member:
            issues.append("Select an active student/patron.")
        else:
            if self._selected_member.get("status") != "ACTIVE":
                issues.append(f"Account status is {self._selected_member.get('status')} (must be ACTIVE).")
            if self._selected_active_loans >= settings.MAX_ACTIVE_LOANS_PER_MEMBER:
                issues.append(
                    f"Borrowing limit reached ({self._selected_active_loans}/{settings.MAX_ACTIVE_LOANS_PER_MEMBER})."
                )
        if not self._selected_book:
            issues.append("Select a book to issue.")
        elif int(self._selected_book.get("available_copies") or 0) <= 0 or not self.copy_combo.currentText():
            issues.append("Selected book has 0 available copies.")

        if issues:
            self.validation_banner.setText("Poka-Yoke Checks: " + " | ".join(issues))
            self.validation_banner.setStyleSheet(
                "background-color: #fffbeb; border: 1px solid #fde68a; color: #92400e; "
                "padding: 10px 12px; border-radius: 6px; font-size: 9pt; font-weight: 500;"
            )
        else:
            self.validation_banner.setText(
                f"Ready to Issue: '{self._selected_book['title']}' ({self.copy_combo.currentText()}) "
                f"-> {self._selected_member['full_name']} ({self._selected_member['member_code']}) | "
                f"Due {due_dt:%d-%b-%Y}"
            )
            self.validation_banner.setStyleSheet(
                "background-color: #f0fdf4; border: 1px solid #bbf7d0; color: #15803d; "
                "padding: 10px 12px; border-radius: 6px; font-size: 9pt; font-weight: 600;"
            )

    def issue(self) -> None:
        if not self._apply_access_guard():
            msg = "Access denied. Only the authorized Librarian can perform Book Issue and Return operations."
            self.ctx.audit.log_activity(
                "UNAUTHORIZED_ACCESS", msg, entity_type="Security", entity_ref=PERM_CIRCULATE, result="DENIED"
            )
            show_warning(self, "Access Denied", msg)
            return

        if not self._selected_member:
            self.ctx.audit.record_quality_event("INVALID_OPERATION", "Issue", "Issue attempted without selecting student", None, "NO_MEMBER_SELECTED")
            show_warning(self, "Select Student", "Step 1: Search and select a student first.")
            return
        if not self._selected_book or not self.copy_combo.currentText():
            self.ctx.audit.record_quality_event("INVALID_OPERATION", "Issue", "Issue attempted without available book copy", None, "NO_COPY_SELECTED")
            show_warning(self, "Select Available Book", "Step 2: Select a book with available copies.")
            return

        member_code = self._selected_member["member_code"]
        copy_code = self.copy_combo.currentText()
        issue_date = qdate_to_date(self.issue_date.date())
        due_date = issue_date + timedelta(days=settings.LOAN_PERIOD_DAYS)

        if not confirm(
            self,
            "Confirm Issue Transaction",
            f"Issue '{self._selected_book['title']}' ({copy_code}) to {self._selected_member['full_name']} ({member_code})?",
            f"Issue Date: {issue_date:%d-%b-%Y}\nDue Date: {due_date:%d-%b-%Y}\nAuthorized Librarian: {self.librarian_lbl.text()}",
            yes_text="Confirm & Issue",
        ):
            return

        self.btn_issue.setEnabled(False)
        try:
            res = self.ctx.circulation.issue_book(copy_code, member_code, issue_date)
        except Exception as exc:
            handle_exception(self, exc)
            return
        finally:
            self.btn_issue.setEnabled(has_session_permission(self.ctx.audit, PERM_CIRCULATE))

        show_info(
            self,
            "Book Issued Successfully",
            f"Transaction #{res['transaction_id']} committed.\n"
            f"Book: '{res['title']}' ({res['copy_code']})\n"
            f"Student: {res['member_name']} ({res['member_code']})\n"
            f"Due Date: {res['due_date']:%d-%b-%Y}\n"
            f"Librarian User ID: #{res.get('issued_by_user_id')}",
        )
        self._reset_selection()
        self.data_changed.emit()

    def _reset_selection(self) -> None:
        self._selected_member = None
        self._selected_book = None
        self.stu_query.clear()
        self.book_query.clear()
        self.refresh()
        self._on_student_selected()
        self._on_book_selected()

    def refresh(self) -> None:
        self._apply_access_guard()
        self._search_students()
        self._search_books()
        self._update_summary()
