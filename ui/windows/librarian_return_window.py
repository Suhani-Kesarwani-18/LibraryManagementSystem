"""Librarian Book Return screen: student-scoped active loans & Poka-Yoke fine processing."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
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

LOAN_COLUMNS = [
    ("book_code", "Book ID"),
    ("copy_code", "Copy Barcode"),
    ("title", "Book Title"),
    ("issue_date", "Issue Date"),
    ("due_date", "Due Date"),
    ("status", "Current Status"),
    ("overdue_days", "Overdue Days"),
    ("fine", "Applicable Fine"),
]


class LibrarianReturnWindow(BasePage):
    """Separate Book Return module restricted to the single designated Librarian."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Return Book",
            "Search a student to inspect only their active issued books, calculate overdue fines, and record the return.",
            scrollable=True,
        )
        self.ctx = ctx
        self._selected_member: dict | None = None
        self._selected_loan: dict | None = None

        # ---- Access Guard Banner ---------------------------------------------
        self.access_banner = QLabel(
            "Access Denied: Only the single authorized Librarian can perform Book Return operations."
        )
        self.access_banner.setWordWrap(True)
        self.access_banner.setStyleSheet(
            "background-color: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; "
            "border-radius: 6px; padding: 10px 14px; font-weight: 600; font-size: 9.5pt;"
        )
        self.root.addWidget(self.access_banner)

        # ---- Step 1: Search Student ------------------------------------------
        stu_box = QGroupBox("Step 1: Search Student (Displays Only Selected Student's Active Issued Books)")
        stu_lay = QVBoxLayout(stu_box)
        stu_lay.setSpacing(8)

        bar = QHBoxLayout()
        self.stu_query = QLineEdit()
        self.stu_query.setPlaceholderText("Search by Student ID, Student Name, or Email...")
        self.stu_query.returnPressed.connect(self._search_students)
        btn_search = QPushButton("Search Student")
        btn_search.setIcon(get_icon("search", color="#ffffff", size=14))
        btn_search.clicked.connect(self._search_students)
        bar.addWidget(self.stu_query, 1)
        bar.addWidget(btn_search)
        stu_lay.addLayout(bar)

        self.student_table = DataTable(STUDENT_COLUMNS, "No matching students found.")
        self.student_table.setMinimumHeight(160)
        self.student_table.selection_changed.connect(self._on_student_selected)
        stu_lay.addWidget(self.student_table)

        self.lbl_student_info = QLabel("Select a student above to view their currently issued books.")
        self.lbl_student_info.setStyleSheet(
            "background-color: #f0fdfa; border: 1px solid #99f6e4; color: #0f766e; "
            "padding: 8px 12px; border-radius: 6px; font-weight: 600; font-size: 9.5pt;"
        )
        stu_lay.addWidget(self.lbl_student_info)
        self.root.addWidget(stu_box)

        # ---- Step 2 & Step 3: Student's Active Issued Books ------------------
        loans_box = QGroupBox("Step 2 & Step 3: Issued Books for Selected Student (Select One Book to Return)")
        loans_lay = QVBoxLayout(loans_box)
        loans_lay.setSpacing(8)

        self.loans_table = DataTable(LOAN_COLUMNS, "Select a student to load their active issued books.")
        self.loans_table.setMinimumHeight(190)
        self.loans_table.selection_changed.connect(self._on_loan_selected)
        loans_lay.addWidget(self.loans_table)
        self.root.addWidget(loans_box)

        # ---- Step 4: Return Summary & Process Return -------------------------
        ret_box = QGroupBox("Step 4: Return Summary, Fine Calculation & Confirmation")
        ret_lay = QFormLayout(ret_box)
        ret_lay.setSpacing(8)

        self.return_date = make_date_edit(maximum_today=True)
        self.return_date.dateChanged.connect(self._update_return_summary)

        self.lbl_selected_book = QLabel("No issued book selected.")
        self.lbl_selected_book.setStyleSheet("color: #0f172a; font-weight: 600;")

        self.lbl_fine_preview = QLabel("Select an issued book from the table above to calculate dues.")
        self.lbl_fine_preview.setWordWrap(True)
        self.lbl_fine_preview.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #e2e8f0; color: #475569; "
            "padding: 8px 12px; border-radius: 6px; font-size: 9pt;"
        )

        self.lbl_librarian = QLabel("")
        self.lbl_librarian.setStyleSheet("color: #334155; font-weight: 600;")

        ret_lay.addRow("Selected Loan:", self.lbl_selected_book)
        ret_lay.addRow("Return Date:", self.return_date)
        ret_lay.addRow("Return Summary:", self.lbl_fine_preview)
        ret_lay.addRow("Librarian Operator:", self.lbl_librarian)

        btn_row = QHBoxLayout()
        self.btn_return = QPushButton("Confirm & Process Return")
        set_kind(self.btn_return, "navy")
        self.btn_return.setIcon(get_icon("book_return", color="#ffffff", size=16))
        self.btn_return.clicked.connect(self.return_book)
        btn_row.addWidget(self.btn_return)
        btn_row.addStretch()
        ret_lay.addRow("", btn_row)

        self.root.addWidget(ret_box)
        self.refresh()

    def _apply_access_guard(self) -> bool:
        allowed = has_session_permission(self.ctx.audit, PERM_CIRCULATE)
        self.access_banner.setVisible(not allowed)
        self.btn_return.setEnabled(allowed)
        return allowed

    def _search_students(self) -> None:
        try:
            rows = self.ctx.search.search_members(self.stu_query.text().strip())
            self.student_table.set_rows(rows)
        except Exception as exc:
            handle_exception(self, exc)

    def _on_student_selected(self) -> None:
        row = self.student_table.selected_row()
        self._selected_member = row
        self._selected_loan = None
        if not row:
            self.lbl_student_info.setText("Select a student above to view their currently issued books.")
            self.loans_table.set_rows([])
            self._update_return_summary()
            return

        try:
            loans = [
                ln for ln in self.ctx.members.get_member_loans(row["id"])
                if ln.get("returned_date") is None
            ]
        except Exception as exc:
            handle_exception(self, exc)
            loans = []

        self.lbl_student_info.setText(
            f"Selected Student: {row['member_code']} — {row['full_name']} | "
            f"Email: {row.get('email', '')} | Status: {row.get('status', '')} | "
            f"Active Issued Books: {len(loans)}"
        )
        self.loans_table.set_rows(loans)
        self._update_return_summary()

    def _on_loan_selected(self) -> None:
        self._selected_loan = self.loans_table.selected_row()
        self._update_return_summary()

    def _update_return_summary(self) -> None:
        uid = self.ctx.audit.current_user_id
        uname = self.ctx.audit.current_user or "System"
        self.lbl_librarian.setText(f"#{uid} ({uname})" if uid is not None else uname)

        if not self._selected_loan:
            self.lbl_selected_book.setText("No issued book selected.")
            self.lbl_fine_preview.setText("Select an issued book from the table above to calculate dues.")
            self.lbl_fine_preview.setStyleSheet(
                "background-color: #f8fafc; border: 1px solid #e2e8f0; color: #475569; "
                "padding: 8px 12px; border-radius: 6px; font-size: 9pt;"
            )
            return

        ln = self._selected_loan
        self.lbl_selected_book.setText(
            f"{ln['book_code']} / {ln['copy_code']} — {ln['title']} (Issued {ln['issue_date']:%d-%b-%Y})"
        )
        if not has_session_permission(self.ctx.audit, PERM_CIRCULATE):
            self.lbl_fine_preview.setText("Access denied: Librarian authorization required.")
            return
        try:
            info = self.ctx.circulation.preview_return(ln["copy_code"], qdate_to_date(self.return_date.date()))
            overdue = info["overdue_days"]
            if overdue > 0:
                self.lbl_fine_preview.setText(
                    f"OVERDUE RETURN: {info['member_name']} ({info['member_code']}) | "
                    f"Due: {info['due_date']:%d-%b-%Y} | Overdue: {overdue} day(s) | "
                    f"Applicable Fine: {settings.CURRENCY_SYMBOL}{info['fine']:.2f}"
                )
                self.lbl_fine_preview.setStyleSheet(
                    "background-color: #fffbeb; border: 1px solid #fde68a; color: #b45309; "
                    "font-weight: 600; padding: 8px 12px; border-radius: 6px; font-size: 9pt;"
                )
            else:
                self.lbl_fine_preview.setText(
                    f"ON-TIME RETURN: {info['member_name']} ({info['member_code']}) | "
                    f"Due: {info['due_date']:%d-%b-%Y} | Overdue: 0 days | Fine: {settings.CURRENCY_SYMBOL}0.00"
                )
                self.lbl_fine_preview.setStyleSheet(
                    "background-color: #f0fdf4; border: 1px solid #bbf7d0; color: #15803d; "
                    "font-weight: 600; padding: 8px 12px; border-radius: 6px; font-size: 9pt;"
                )
        except Exception as exc:
            self.lbl_fine_preview.setText(str(exc))
            self.lbl_fine_preview.setStyleSheet(
                "background-color: #fef2f2; border: 1px solid #fecaca; color: #dc2626; "
                "padding: 8px 12px; border-radius: 6px; font-size: 9pt;"
            )

    def return_book(self) -> None:
        if not self._apply_access_guard():
            msg = "Access denied. Only the authorized Librarian can perform Book Issue and Return operations."
            self.ctx.audit.log_activity(
                "UNAUTHORIZED_ACCESS", msg, entity_type="Security", entity_ref=PERM_CIRCULATE, result="DENIED"
            )
            show_warning(self, "Access Denied", msg)
            return

        if not self._selected_member:
            show_warning(self, "Select Student", "Step 1: Search and select a student first.")
            return
        if not self._selected_loan:
            show_warning(self, "Select Issued Book", "Step 3: Select one issued book from the student's active loans.")
            return

        copy_code = self._selected_loan["copy_code"]
        return_date = qdate_to_date(self.return_date.date())

        if not confirm(
            self,
            "Confirm Book Return",
            f"Process return for '{self._selected_loan['title']}' ({copy_code})?",
            f"{self.lbl_fine_preview.text()}\nAuthorized Librarian: {self.lbl_librarian.text()}",
            yes_text="Confirm & Return",
        ):
            return

        self.btn_return.setEnabled(False)
        try:
            res = self.ctx.circulation.return_book(copy_code, return_date)
        except Exception as exc:
            handle_exception(self, exc)
            return
        finally:
            self.btn_return.setEnabled(has_session_permission(self.ctx.audit, PERM_CIRCULATE))

        fine_line = f"\nFine Recorded: {settings.CURRENCY_SYMBOL}{res['fine']:.2f}" if res["fine"] > 0 else "\nFine: None"
        show_info(
            self,
            "Book Returned Successfully",
            f"Transaction #{res['transaction_id']} closed.\n"
            f"Book: '{res['title']}' ({res['copy_code']})\n"
            f"Student: {res['member_name']} ({res['member_code']})\n"
            f"Overdue Days: {res['overdue_days']}{fine_line}\n"
            f"Librarian User ID: #{res.get('returned_by_user_id')}",
        )
        self._on_student_selected()
        self.data_changed.emit()

    def refresh(self) -> None:
        self._apply_access_guard()
        self._search_students()
        if self._selected_member:
            self._on_student_selected()
        else:
            self._update_return_summary()
