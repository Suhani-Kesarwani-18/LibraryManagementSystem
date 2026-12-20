"""Librarian Student Search screen: circulation-focused student profile, active loans, history & fines."""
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
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config import settings
from services.container import AppContext
from ui.dialogs.message import handle_exception
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

STUDENT_COLUMNS = [
    ("member_code", "Student ID"),
    ("full_name", "Name"),
    ("member_type", "Type"),
    ("email", "Email"),
    ("phone", "Phone"),
    ("status", "Status"),
]

LOAN_COLUMNS = [
    ("book_code", "Book ID"),
    ("copy_code", "Copy"),
    ("title", "Title"),
    ("issue_date", "Issued"),
    ("due_date", "Due Date"),
    ("returned_date", "Returned"),
    ("overdue_days", "Overdue Days"),
    ("status", "Status"),
    ("fine", "Fine"),
    ("fine_status", "Fine Status"),
]


class LibrarianStudentSearchWindow(BasePage):
    """Read-only circulation view of students: profile, active loans, borrowing history, and fines."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Student Search",
            "Search students by ID, Name, or Email to inspect active loans, due dates, history, and fine status.",
            scrollable=False,
        )
        self.ctx = ctx

        # ---- Search Bar ------------------------------------------------------
        search_card = QFrame()
        search_card.setObjectName("card")
        bar = QHBoxLayout(search_card)
        bar.setContentsMargins(12, 10, 12, 10)
        bar.setSpacing(10)

        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText("Search by Student ID, Name, or Email...")
        self.query_edit.returnPressed.connect(self.refresh)

        btn_search = QPushButton("Search")
        btn_search.setIcon(get_icon("search", color="#ffffff", size=14))
        btn_search.clicked.connect(self.refresh)

        btn_reset = QPushButton("Reset")
        set_kind(btn_reset, "secondary")
        btn_reset.setIcon(get_icon("reset", color="#1e293b", size=14))
        btn_reset.clicked.connect(self._reset)

        bar.addWidget(self.query_edit, 1)
        bar.addWidget(btn_search)
        bar.addWidget(btn_reset)
        self.root.addWidget(search_card)

        # ---- Split: Student List + Inspection Tabs ---------------------------
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        left = QWidget()
        l_lay = QVBoxLayout(left)
        l_lay.setContentsMargins(0, 0, 0, 0)
        self.student_table = DataTable(STUDENT_COLUMNS, "No matching students found.")
        self.student_table.selection_changed.connect(self._on_selected)
        l_lay.addWidget(self.student_table, 1)

        right = QWidget()
        r_lay = QVBoxLayout(right)
        r_lay.setContentsMargins(6, 0, 0, 0)
        r_lay.setSpacing(8)

        prof_box = QGroupBox("Student Circulation Profile")
        prof_form = QFormLayout(prof_box)
        prof_form.setSpacing(4)
        self.lbl_id = QLabel("—")
        self.lbl_name = QLabel("Select a student from the list")
        self.lbl_course = QLabel("—")
        self.lbl_contact = QLabel("—")
        self.lbl_status = QLabel("—")
        self.lbl_fine_summary = QLabel("—")
        for cap, w in (
            ("Student ID:", self.lbl_id),
            ("Full Name:", self.lbl_name),
            ("Course / Branch:", self.lbl_course),
            ("Contact Info:", self.lbl_contact),
            ("Account Status:", self.lbl_status),
            ("Fines Summary:", self.lbl_fine_summary),
        ):
            w.setStyleSheet("color: #0f172a; font-weight: 600;")
            prof_form.addRow(cap, w)
        r_lay.addWidget(prof_box)

        self.tabs = QTabWidget()
        self.active_loans_table = DataTable(LOAN_COLUMNS, "No currently issued books.")
        self.history_table = DataTable(LOAN_COLUMNS, "No borrowing history.")
        self.fines_table = DataTable(LOAN_COLUMNS, "No fine records for this student.")
        self.tabs.addTab(self.active_loans_table, "Currently Issued Books")
        self.tabs.addTab(self.history_table, "Borrowing History")
        self.tabs.addTab(self.fines_table, "Fine Information")
        r_lay.addWidget(self.tabs, 1)

        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 3)
        self.root.addWidget(split, 1)

        self.refresh()

    def _reset(self) -> None:
        self.query_edit.clear()
        self.refresh()

    def refresh(self) -> None:
        try:
            rows = self.ctx.search.search_members(self.query_edit.text().strip())
            self.student_table.set_rows(rows)
        except Exception as exc:
            handle_exception(self, exc)

    def _on_selected(self) -> None:
        row = self.student_table.selected_row()
        if not row:
            self.lbl_id.setText("—")
            self.lbl_name.setText("Select a student from the list")
            self.lbl_course.setText("—")
            self.lbl_contact.setText("—")
            self.lbl_status.setText("—")
            self.lbl_fine_summary.setText("—")
            self.active_loans_table.set_rows([])
            self.history_table.set_rows([])
            self.fines_table.set_rows([])
            return

        try:
            summary = self.ctx.members.get_member_summary(row["id"])
        except Exception as exc:
            handle_exception(self, exc)
            return

        m = summary["member"]
        loans = summary["loans"]
        active = [ln for ln in loans if ln["returned_date"] is None]
        fines = [ln for ln in loans if float(ln.get("fine") or 0) > 0 or ln.get("fine_status") == "WAIVED"]

        self.lbl_id.setText(m["member_code"])
        self.lbl_name.setText(m["full_name"])
        course = m.get("course_branch") or m.get("member_type") or ""
        sem = f" (Sem: {m['semester']})" if m.get("semester") else ""
        self.lbl_course.setText(f"{course}{sem}")
        self.lbl_contact.setText(f"{m['email']} | {m['phone']}")
        self.lbl_status.setText(
            f"{m['status']}  |  Active Loans: {summary['active_loans']}  |  Overdue: {summary['overdue_loans']}"
        )
        self.lbl_fine_summary.setText(
            f"Unpaid: {settings.CURRENCY_SYMBOL}{summary['unpaid_fines']:.2f}  |  "
            f"Paid: {settings.CURRENCY_SYMBOL}{summary['paid_fines']:.2f}"
        )
        self.active_loans_table.set_rows(active)
        self.history_table.set_rows(loans)
        self.fines_table.set_rows(fines)
