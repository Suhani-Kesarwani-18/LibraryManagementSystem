"""Librarian Reservations Management screen: view queue, check availability, place/notify/fulfill/cancel."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from services.container import AppContext
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.autocomplete import AutoCompleteLineEdit
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

RES_COLUMNS = [
    ("id", "Res ID"),
    ("member_code", "Student ID"),
    ("member_name", "Student Name"),
    ("book_code", "Book ID"),
    ("title", "Book Title"),
    ("available_copies", "Available Copies"),
    ("reservation_date", "Reserved Date"),
    ("status", "Status"),
]


class LibrarianReservationsWindow(BasePage):
    """Manage student book reservations, availability verification, and hold lifecycle."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Reservations Management",
            "Inspect pending holds, verify book availability, notify patrons, and update reservation status.",
            scrollable=False,
        )
        self.ctx = ctx

        # ---- Search & Status Filter ------------------------------------------
        bar_card = QFrame()
        bar_card.setObjectName("card")
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(12, 10, 12, 10)
        bar.setSpacing(10)

        self.stu_filter = QLineEdit()
        self.stu_filter.setPlaceholderText("Filter by Student ID, Student Name, or Book Title...")
        self.stu_filter.textChanged.connect(self.refresh)

        bar.addWidget(self.stu_filter, 1)
        bar.addWidget(QLabel("Hold Status:"))
        self.status_combo = QComboBox()
        self.status_combo.addItems(["All", "PENDING", "NOTIFIED", "FULFILLED", "CANCELLED"])
        self.status_combo.currentIndexChanged.connect(self.refresh)
        bar.addWidget(self.status_combo)

        btn_refresh = QPushButton("Refresh")
        set_kind(btn_refresh, "secondary")
        btn_refresh.setIcon(get_icon("refresh", color="#1e293b", size=14))
        btn_refresh.clicked.connect(self.refresh)
        bar.addWidget(btn_refresh)
        self.root.addWidget(bar_card)

        # ---- Place New Reservation (Poka-Yoke Duplicate Check) ---------------
        create_box = QGroupBox("Place New Reservation Hold (Prevents Duplicate Active Holds)")
        c_lay = QHBoxLayout(create_box)
        c_lay.setSpacing(8)
        self.new_member = AutoCompleteLineEdit(
            self.ctx.search.suggest_member_labels,
            placeholder="Type student ID or name (MEM-00001 - Name)...",
        )
        self.new_book = AutoCompleteLineEdit(
            self.ctx.search.suggest_book_labels,
            placeholder="Type book ID or title (BK-00001 - Title)...",
        )
        btn_create = QPushButton("Place Hold")
        btn_create.setIcon(get_icon("add", color="#ffffff", size=14))
        btn_create.clicked.connect(self._create_hold)
        c_lay.addWidget(self.new_member, 1)
        c_lay.addWidget(self.new_book, 1)
        c_lay.addWidget(btn_create)
        self.root.addWidget(create_box)

        # ---- Reservations Table ----------------------------------------------
        self.table = DataTable(RES_COLUMNS, "No reservations match the current filter.")
        self.root.addWidget(self.table, 1)

        # ---- Action Buttons --------------------------------------------------
        act = QHBoxLayout()
        btn_notify = QPushButton("Notify Patron (Book Ready)")
        btn_notify.setIcon(get_icon("badge_tqm", color="#ffffff", size=14))
        btn_notify.clicked.connect(self.notify_selected)

        btn_fulfill = QPushButton("Mark Fulfilled")
        set_kind(btn_fulfill, "success")
        btn_fulfill.setIcon(get_icon("check", color="#ffffff", size=14))
        btn_fulfill.clicked.connect(self.fulfill_selected)

        btn_cancel = QPushButton("Cancel Reservation")
        set_kind(btn_cancel, "danger")
        btn_cancel.setIcon(get_icon("delete", color="#ffffff", size=14))
        btn_cancel.clicked.connect(self.cancel_selected)

        act.addWidget(btn_notify)
        act.addWidget(btn_fulfill)
        act.addWidget(btn_cancel)
        act.addStretch()
        self.root.addLayout(act)

        self.refresh()

    def refresh(self) -> None:
        try:
            rows = self.ctx.reservations.list_reservations(status=self.status_combo.currentText())
            q = self.stu_filter.text().strip().lower()
            if q:
                rows = [
                    r for r in rows
                    if q in r["member_code"].lower()
                    or q in r["member_name"].lower()
                    or q in r["title"].lower()
                    or q in r["book_code"].lower()
                ]
            self.table.set_rows(rows)
        except Exception as exc:
            handle_exception(self, exc)

    def _create_hold(self) -> None:
        m_code = self.new_member.text().split(" - ")[0].strip().upper()
        b_code = self.new_book.text().split(" - ")[0].strip().upper()
        if not m_code or not b_code:
            show_warning(self, "Missing Input", "Select both a student and a book to place a reservation.")
            return
        members = self.ctx.search.search_members(m_code)
        member = next((m for m in members if m["member_code"].upper() == m_code), None)
        books = self.ctx.search.search_books(b_code)
        book = next((b for b in books if b["book_code"].upper() == b_code), None)
        if not member or not book:
            show_warning(self, "Not Found", "Could not resolve the selected student ID or book ID.")
            return
        try:
            res = self.ctx.reservations.create_reservation(book["id"], member["id"])
            show_info(self, "Reservation Created", f"Reservation #{res['id']} placed for '{res['title']}'.")
            self.new_member.clear()
            self.new_book.clear()
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def notify_selected(self) -> None:
        row = self.table.selected_row()
        if not row:
            show_info(self, "Select Reservation", "Select a reservation row first.")
            return
        try:
            self.ctx.reservations.notify_reservation(row["id"])
            show_info(self, "Patron Notified", f"Notification sent to {row['member_name']} for '{row['title']}'.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def fulfill_selected(self) -> None:
        row = self.table.selected_row()
        if not row:
            show_info(self, "Select Reservation", "Select a reservation row first.")
            return
        try:
            self.ctx.reservations.fulfill_reservation(row["id"])
            show_info(self, "Reservation Fulfilled", f"Reservation #{row['id']} marked FULFILLED.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def cancel_selected(self) -> None:
        row = self.table.selected_row()
        if not row:
            show_info(self, "Select Reservation", "Select a reservation row first.")
            return
        if not confirm(
            self,
            "Confirm Cancellation",
            f"Cancel reservation #{row['id']} for '{row['title']}' ({row['member_name']})?",
            "Cancelled reservations are logged in the audit trail.",
            yes_text="Yes, cancel",
            dangerous=True,
        ):
            return
        try:
            self.ctx.reservations.cancel_reservation(row["id"])
            show_info(self, "Reservation Cancelled", f"Reservation #{row['id']} has been cancelled and logged.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)
