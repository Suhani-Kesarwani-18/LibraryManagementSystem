"""Issue and return circulation screen with auto due date calculation and fine preview."""
from __future__ import annotations

from datetime import timedelta

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (QComboBox, QFormLayout, QFrame, QGroupBox, QHBoxLayout,
                               QInputDialog, QLabel, QPushButton, QTabWidget, QVBoxLayout, QWidget)

from config import settings
from services.container import AppContext
from services.permissions import PERM_CIRCULATE, has_session_permission
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.autocomplete import AutoCompleteLineEdit
from ui.widgets.data_table import DataTable
from ui.widgets.masked_inputs import make_date_edit, qdate_to_date
from ui.windows.base_page import BasePage

COLUMNS = [("copy_code", "Copy"), ("title", "Title"), ("member_code", "Member"), ("member_name", "Name"),
           ("issue_date", "Issued"), ("due_date", "Due"), ("returned_date", "Returned"),
           ("overdue_days", "Overdue days"), ("fine", "Fine"), ("status", "Status"),
           ("issued_by", "Issued By"), ("returned_by", "Returned By")]

FINE_COLUMNS = [("id", "Txn ID"), ("member_code", "Member"), ("member_name", "Patron"),
                ("title", "Book Title"), ("fine", "Fine Amount"), ("fine_status", "Fine Status"),
                ("paid_date", "Paid Date")]

RES_COLUMNS = [("id", "Res ID"), ("book_code", "Book ID"), ("title", "Title"),
               ("member_code", "Member"), ("member_name", "Patron"),
               ("reservation_date", "Reserved Date"), ("status", "Hold Status")]


def code_from_label(text: str) -> str:
    """'MEM-00001 - Asha Rawat' -> 'MEM-00001' (also works when only a code was typed)."""
    return text.split(" - ")[0].strip().upper()


class CirculationWindow(BasePage):
    def __init__(self, ctx: AppContext):
        super().__init__(
            "Issue and Return",
            f"Circulation counter. Standard loan period: {settings.LOAN_PERIOD_DAYS} days. Overdue fine: "
            f"{settings.CURRENCY_SYMBOL}{settings.FINE_PER_DAY}/day (cap {settings.CURRENCY_SYMBOL}{settings.FINE_MAX}). "
            f"Holding limit: {settings.MAX_ACTIVE_LOANS_PER_MEMBER} books per patron.",
            scrollable=True
        )
        self.ctx = ctx

        # Access-control banner (shown if opened by an unauthorized account)
        self.access_banner = QLabel(
            "Access Denied: Only the single authorized Librarian can perform Book Issue and Return operations."
        )
        self.access_banner.setWordWrap(True)
        self.access_banner.setStyleSheet(
            "background-color: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; "
            "border-radius: 6px; padding: 10px 14px; font-weight: 600; font-size: 9.5pt;"
        )
        self.root.addWidget(self.access_banner)

        # Top Action Panels (Issue & Return)
        panels = QHBoxLayout()
        panels.setSpacing(14)
        panels.addWidget(self._issue_box(), 1)
        panels.addWidget(self._return_box(), 1)
        self.root.addLayout(panels)
        self._apply_circulation_access_guard()

        # Bottom Loan Status Tables with Tabs
        self.tabs = QTabWidget()
        self.active_table = DataTable(COLUMNS, "No books are currently issued.")
        self.overdue_table = DataTable(COLUMNS, "No overdue books. All active loans are within due date.")

        # Full Loan History tab with dropdown filters
        history_tab = QWidget()
        h_layout = QVBoxLayout(history_tab)
        h_layout.setContentsMargins(0, 10, 0, 0)
        h_layout.setSpacing(8)

        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(10)
        lbl_status = QLabel("Transaction Status:")
        lbl_status.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.txn_status_filter = QComboBox()
        self.txn_status_filter.addItems(["All"] + settings.TRANSACTION_STATUSES)
        self.txn_status_filter.currentIndexChanged.connect(self._refresh_history)

        lbl_fine = QLabel("Fine Status:")
        lbl_fine.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.txn_fine_filter = QComboBox()
        self.txn_fine_filter.addItems(["All", "With Fine", "No Fine"])
        self.txn_fine_filter.currentIndexChanged.connect(self._refresh_history)

        btn_reset_history = QPushButton("Reset Filter")
        set_kind(btn_reset_history, "secondary")
        btn_reset_history.setIcon(get_icon("reset", color="#1e293b", size=14))
        btn_reset_history.clicked.connect(self._reset_history_filters)

        filter_bar.addWidget(lbl_status)
        filter_bar.addWidget(self.txn_status_filter)
        filter_bar.addWidget(lbl_fine)
        filter_bar.addWidget(self.txn_fine_filter)
        filter_bar.addWidget(btn_reset_history)
        filter_bar.addStretch()

        self.history_table = DataTable(COLUMNS, "No circulation transactions match the selected filters.")
        h_layout.addLayout(filter_bar)
        h_layout.addWidget(self.history_table, 1)

        self.tabs.addTab(self.active_table, get_icon("books", color="#0d9488", size=16), "Active Loans")
        self.tabs.addTab(self.overdue_table, get_icon("alert", color="#dc2626", size=16), "Overdue Loans")
        self.tabs.addTab(history_tab, get_icon("reports", color="#64748b", size=16), "Full Loan History")
        self.tabs.addTab(self._build_fines_tab(), get_icon("alert", color="#e11d48", size=16), "Fine Management")
        self.tabs.addTab(self._build_reservations_tab(), get_icon("circulation", color="#6366f1", size=16), "Reservations Queue")
        self.root.addWidget(self.tabs, 1)

    # ---- issue panel -------------------------------------------------------------
    def _issue_box(self) -> QGroupBox:
        box = QGroupBox("Issue a Book to Member")
        form = QFormLayout(box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)

        self.member_edit = AutoCompleteLineEdit(
            self.ctx.search.suggest_member_labels,
            placeholder="Type member name or ID (active patrons only)"
        )
        self.book_edit = AutoCompleteLineEdit(
            self.ctx.search.suggest_book_labels,
            placeholder="Type book title or book ID"
        )
        self.book_edit.on_suggestion_chosen(self._load_copies)
        self.book_edit.editingFinished.connect(lambda: self._load_copies(self.book_edit.text()))

        self.copy_combo = QComboBox()
        self.issue_date = make_date_edit(maximum_today=True)
        self.issue_date.dateChanged.connect(self._update_due)

        self.due_label = QLabel("")
        self.due_label.setStyleSheet(
            "background-color: #f0fdfa; border: 1px solid #99f6e4; color: #0f766e; "
            "font-weight: 600; padding: 4px 10px; border-radius: 4px; font-size: 9.5pt;"
        )

        for label, widget in (("Member *", self.member_edit), ("Book *", self.book_edit),
                              ("Available copy *", self.copy_combo), ("Issue date", self.issue_date),
                              ("Auto due date", self.due_label)):
            form.addRow(label, widget)

        self.btn_issue = QPushButton("Confirm & Issue Book")
        set_kind(self.btn_issue, "success")
        self.btn_issue.setIcon(get_icon("book_issue", color="#ffffff", size=16))
        self.btn_issue.clicked.connect(self.issue)
        form.addRow("", self.btn_issue)

        self._update_due()
        return box

    def _update_due(self) -> None:
        due = qdate_to_date(self.issue_date.date()) + timedelta(days=settings.LOAN_PERIOD_DAYS)
        self.due_label.setText(f"{due.strftime('%d-%b-%Y')} ({settings.LOAN_PERIOD_DAYS} days)")

    def _load_copies(self, text: str) -> None:
        self.copy_combo.clear()
        code = code_from_label(text)
        if not code:
            return
        copies = self.ctx.books.available_copies(code)
        self.copy_combo.addItems([c["copy_code"] for c in copies])

    def _apply_circulation_access_guard(self) -> bool:
        allowed = has_session_permission(self.ctx.audit, PERM_CIRCULATE)
        self.access_banner.setVisible(not allowed)
        self.btn_issue.setEnabled(allowed)
        self.btn_return.setEnabled(allowed)
        return allowed

    def issue(self) -> None:
        if not self._apply_circulation_access_guard():
            msg = "Access denied. Only the authorized Librarian can perform Book Issue and Return operations."
            self.ctx.audit.log_activity(
                "UNAUTHORIZED_ACCESS", msg, entity_type="Security", entity_ref=PERM_CIRCULATE, result="DENIED"
            )
            show_warning(self, "Access Denied", msg)
            return
        member_code = code_from_label(self.member_edit.text())
        copy_code = self.copy_combo.currentText()
        if not copy_code:
            self.ctx.audit.record_quality_event("INVALID_OPERATION", "Issue", "Issue attempted without an available copy",
                                                None, "NO_COPY_SELECTED")
            show_info(self, "Choose a copy", "Select a book that has an available copy first.")
            return
        issue_date = qdate_to_date(self.issue_date.date())
        due = issue_date + timedelta(days=settings.LOAN_PERIOD_DAYS)
        if not confirm(self, "Confirm issue", f"Issue copy {copy_code} to {self.member_edit.text() or '(no member)'}?",
                       f"Issue date: {issue_date:%d-%b-%Y}\nDue date: {due:%d-%b-%Y}", yes_text="Yes, issue"):
            return
        self.btn_issue.setEnabled(False)
        try:
            result = self.ctx.circulation.issue_book(copy_code, member_code, issue_date)
        except Exception as exc:
            handle_exception(self, exc)
            return
        finally:
            self.btn_issue.setEnabled(True)
        show_info(self, "Book issued", f"'{result['title']}' issued to {result['member_name']}.\n"
                                       f"Due date: {result['due_date']:%d-%b-%Y}")
        self.member_edit.clear()
        self.book_edit.clear()
        self.copy_combo.clear()
        self.refresh()
        self.data_changed.emit()

    # ---- return panel ------------------------------------------------------------
    def _return_box(self) -> QGroupBox:
        box = QGroupBox("Return a Book")
        form = QFormLayout(box)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)

        self.return_edit = AutoCompleteLineEdit(
            self.ctx.circulation.issued_copy_labels, min_chars=1,
            placeholder="Type copy barcode or title of issued book..."
        )
        self.return_edit.on_suggestion_chosen(lambda _t: self._update_preview())
        self.return_edit.editingFinished.connect(self._update_preview)

        self.return_date = make_date_edit(maximum_today=True)
        self.return_date.dateChanged.connect(self._update_preview)

        self.preview_label = QLabel("Select an issued copy to calculate dues.")
        self.preview_label.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #e2e8f0; color: #64748b; "
            "padding: 6px 10px; border-radius: 4px; font-size: 9pt;"
        )
        self.preview_label.setWordWrap(True)

        for label, widget in (("Issued copy *", self.return_edit), ("Return date", self.return_date),
                              ("Loan status", self.preview_label)):
            form.addRow(label, widget)

        self.btn_return = QPushButton("Confirm & Return Book")
        set_kind(self.btn_return, "navy")
        self.btn_return.setIcon(get_icon("book_return", color="#ffffff", size=16))
        self.btn_return.clicked.connect(self.return_book)
        form.addRow("", self.btn_return)
        return box

    def _update_preview(self, *_args) -> None:
        if not has_session_permission(self.ctx.audit, PERM_CIRCULATE):
            self.preview_label.setText("Access denied: Librarian authorization required.")
            return
        code = code_from_label(self.return_edit.text())
        if not code:
            self.preview_label.setText("Select an issued copy to calculate dues.")
            self.preview_label.setStyleSheet(
                "background-color: #f8fafc; border: 1px solid #e2e8f0; color: #64748b; "
                "padding: 6px 10px; border-radius: 4px; font-size: 9pt;"
            )
            return
        try:
            info = self.ctx.circulation.preview_return(code, qdate_to_date(self.return_date.date()))
            overdue = info['overdue_days']
            if overdue > 0:
                self.preview_label.setText(
                    f"⚠️ OVERDUE: {info['member_name']} | Due: {info['due_date']:%d-%b-%Y} | "
                    f"Overdue: {overdue} day(s) | Fine: {settings.CURRENCY_SYMBOL}{info['fine']}"
                )
                self.preview_label.setStyleSheet(
                    "background-color: #fffbeb; border: 1px solid #fde68a; color: #b45309; "
                    "font-weight: 600; padding: 6px 10px; border-radius: 4px; font-size: 9pt;"
                )
            else:
                self.preview_label.setText(
                    f"✓ ON TIME: {info['member_name']} | Due: {info['due_date']:%d-%b-%Y} | No fine"
                )
                self.preview_label.setStyleSheet(
                    "background-color: #f0fdf4; border: 1px solid #bbf7d0; color: #15803d; "
                    "font-weight: 600; padding: 6px 10px; border-radius: 4px; font-size: 9pt;"
                )
        except Exception:
            self.preview_label.setText("This copy barcode is not currently issued in the system.")
            self.preview_label.setStyleSheet(
                "background-color: #fef2f2; border: 1px solid #fecaca; color: #dc2626; "
                "padding: 6px 10px; border-radius: 4px; font-size: 9pt;"
            )

    def return_book(self) -> None:
        if not self._apply_circulation_access_guard():
            msg = "Access denied. Only the authorized Librarian can perform Book Issue and Return operations."
            self.ctx.audit.log_activity(
                "UNAUTHORIZED_ACCESS", msg, entity_type="Security", entity_ref=PERM_CIRCULATE, result="DENIED"
            )
            show_warning(self, "Access Denied", msg)
            return
        code = code_from_label(self.return_edit.text())
        return_date = qdate_to_date(self.return_date.date())
        if not confirm(self, "Confirm return", f"Return copy {code or '(none selected)'}?",
                       self.preview_label.text() or None, yes_text="Yes, return"):
            return
        self.btn_return.setEnabled(False)
        try:
            result = self.ctx.circulation.return_book(code, return_date)
        except Exception as exc:
            handle_exception(self, exc)
            return
        finally:
            self.btn_return.setEnabled(True)
        fine = f"\nFine to collect: {settings.CURRENCY_SYMBOL}{result['fine']}" if result["fine"] > 0 else ""
        show_info(self, "Book returned", f"'{result['title']}' returned by {result['member_name']}.\n"
                                         f"Overdue days: {result['overdue_days']}{fine}")
        self.return_edit.clear()
        self.preview_label.setText("Select an issued copy to calculate dues.")
        self.preview_label.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #e2e8f0; color: #64748b; "
            "padding: 6px 10px; border-radius: 4px; font-size: 9pt;"
        )
        self.refresh()
        self.data_changed.emit()

    def _refresh_history(self) -> None:
        status_filter = self.txn_status_filter.currentText()
        fine_filter = self.txn_fine_filter.currentText()
        try:
            rows = self.ctx.circulation.history(status_filter=status_filter, fine_filter=fine_filter)
            self.history_table.set_rows(rows)
        except Exception as exc:
            handle_exception(self, exc)

    def _reset_history_filters(self) -> None:
        self.txn_status_filter.setCurrentIndex(0)
        self.txn_fine_filter.setCurrentIndex(0)
        self._refresh_history()

    def _build_fines_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(8)

        bar = QHBoxLayout()
        bar.setSpacing(10)
        lbl = QLabel("Fine Status:")
        lbl.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.fine_status_filter = QComboBox()
        self.fine_status_filter.addItems(["All", "UNPAID", "PAID", "WAIVED"])
        self.fine_status_filter.currentIndexChanged.connect(self._refresh_fines)

        self.btn_pay_fine = QPushButton("Record Payment")
        set_kind(self.btn_pay_fine, "success")
        self.btn_pay_fine.setIcon(get_icon("check", color="#ffffff", size=15))
        self.btn_pay_fine.clicked.connect(self.pay_fine)

        self.btn_waive_fine = QPushButton("Waive Fine")
        set_kind(self.btn_waive_fine, "secondary")
        self.btn_waive_fine.setIcon(get_icon("delete", color="#1e293b", size=15))
        self.btn_waive_fine.clicked.connect(self.waive_fine)

        btn_refresh = QPushButton("Refresh")
        set_kind(btn_refresh, "secondary")
        btn_refresh.setIcon(get_icon("refresh", color="#1e293b", size=15))
        btn_refresh.clicked.connect(self._refresh_fines)

        bar.addWidget(lbl)
        bar.addWidget(self.fine_status_filter)
        bar.addWidget(self.btn_pay_fine)
        bar.addWidget(self.btn_waive_fine)
        bar.addWidget(btn_refresh)
        bar.addStretch()

        self.fines_table = DataTable(FINE_COLUMNS, "No fines match the selected filter.")
        layout.addLayout(bar)
        layout.addWidget(self.fines_table, 1)
        return tab

    def _build_reservations_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.setSpacing(8)

        bar = QHBoxLayout()
        bar.setSpacing(10)
        lbl = QLabel("Hold Status:")
        lbl.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.res_status_filter = QComboBox()
        self.res_status_filter.addItems(["All", "PENDING", "NOTIFIED", "FULFILLED", "CANCELLED"])
        self.res_status_filter.currentIndexChanged.connect(self._refresh_reservations)

        self.btn_notify_res = QPushButton("Notify Patron (Ready)")
        set_kind(self.btn_notify_res, "navy")
        self.btn_notify_res.setIcon(get_icon("user_check", color="#ffffff", size=15))
        self.btn_notify_res.clicked.connect(self.notify_reservation)

        self.btn_fulfill_res = QPushButton("Mark Fulfilled")
        set_kind(self.btn_fulfill_res, "success")
        self.btn_fulfill_res.setIcon(get_icon("check", color="#ffffff", size=15))
        self.btn_fulfill_res.clicked.connect(self.fulfill_reservation)

        self.btn_cancel_res = QPushButton("Cancel Reservation")
        set_kind(self.btn_cancel_res, "danger")
        self.btn_cancel_res.setIcon(get_icon("delete", color="#ffffff", size=15))
        self.btn_cancel_res.clicked.connect(self.cancel_reservation)

        btn_refresh = QPushButton("Refresh")
        set_kind(btn_refresh, "secondary")
        btn_refresh.setIcon(get_icon("refresh", color="#1e293b", size=15))
        btn_refresh.clicked.connect(self._refresh_reservations)

        bar.addWidget(lbl)
        bar.addWidget(self.res_status_filter)
        bar.addWidget(self.btn_notify_res)
        bar.addWidget(self.btn_fulfill_res)
        bar.addWidget(self.btn_cancel_res)
        bar.addWidget(btn_refresh)
        bar.addStretch()

        self.reservations_table = DataTable(RES_COLUMNS, "No reservations match the selected filter.")
        layout.addLayout(bar)
        layout.addWidget(self.reservations_table, 1)
        return tab

    def _refresh_fines(self) -> None:
        try:
            status = self.fine_status_filter.currentText()
            rows = self.ctx.circulation.list_fines(status_filter=status)
            self.fines_table.set_rows(rows)
        except Exception as exc:
            handle_exception(self, exc)

    def _refresh_reservations(self) -> None:
        try:
            status = self.res_status_filter.currentText()
            rows = self.ctx.reservations.list_reservations(status=status)
            self.reservations_table.set_rows(rows)
        except Exception as exc:
            handle_exception(self, exc)

    def pay_fine(self) -> None:
        row = self.fines_table.selected_row()
        if not row:
            show_info(self, "Select fine", "Please select a fine transaction from the table first.")
            return
        if row.get("fine_status") == "PAID":
            show_info(self, "Already paid", "This fine is already recorded as paid.")
            return
        if not confirm(self, "Collect fine", f"Record payment of ₹{row['fine']} from {row['member_name']}?",
                       yes_text="Yes, record payment"):
            return
        try:
            res = self.ctx.circulation.pay_fine(row["id"])
            show_info(self, "Payment recorded", f"Payment of ₹{res['fine_amount']:.2f} recorded.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def waive_fine(self) -> None:
        row = self.fines_table.selected_row()
        if not row:
            show_info(self, "Select fine", "Please select a fine transaction from the table first.")
            return
        if row.get("fine_status") in ["PAID", "WAIVED"]:
            show_info(self, "Cannot waive", f"This fine is already {row.get('fine_status')}.")
            return
        reason, ok = QInputDialog.getText(self, "Waive Fine", f"Reason for waiving fine of ₹{row['fine']} for {row['member_name']}:")
        if not ok or not reason.strip():
            return
        try:
            self.ctx.circulation.waive_fine(row["id"], reason.strip())
            show_info(self, "Fine waived", f"Fine of ₹{row['fine']} waived successfully.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def notify_reservation(self) -> None:
        row = self.reservations_table.selected_row()
        if not row:
            show_info(self, "Select reservation", "Please select a reservation from the table first.")
            return
        if row.get("status") != "PENDING":
            show_info(self, "Cannot notify", f"Only PENDING reservations can be notified (current: {row.get('status')}).")
            return
        try:
            self.ctx.reservations.notify_reservation(row["id"])
            show_info(self, "Patron notified", f"Patron {row['member_name']} has been notified that '{row['title']}' is ready.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def fulfill_reservation(self) -> None:
        row = self.reservations_table.selected_row()
        if not row:
            show_info(self, "Select reservation", "Please select a reservation from the table first.")
            return
        if row.get("status") not in ["PENDING", "NOTIFIED"]:
            show_info(self, "Cannot fulfill", f"Cannot fulfill a reservation with status: {row.get('status')}.")
            return
        try:
            self.ctx.reservations.fulfill_reservation(row["id"])
            show_info(self, "Reservation fulfilled", f"Reservation #{row['id']} marked as fulfilled.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def cancel_reservation(self) -> None:
        row = self.reservations_table.selected_row()
        if not row:
            show_info(self, "Select reservation", "Please select a reservation from the table first.")
            return
        if row.get("status") in ["FULFILLED", "CANCELLED"]:
            show_info(self, "Cannot cancel", f"This reservation is already {row.get('status')}.")
            return
        if not confirm(self, "Cancel reservation", f"Cancel reservation for '{row['title']}'?",
                       yes_text="Yes, cancel", dangerous=True):
            return
        try:
            self.ctx.reservations.cancel_reservation(row["id"])
            show_info(self, "Reservation cancelled", "The reservation has been cancelled.")
            self.refresh()
            self.data_changed.emit()
        except Exception as exc:
            handle_exception(self, exc)

    def refresh(self) -> None:
        self._apply_circulation_access_guard()
        try:
            self.active_table.set_rows(self.ctx.circulation.active_loans())
            self.overdue_table.set_rows(self.ctx.circulation.overdue_loans())
            self._refresh_history()
            self._refresh_fines()
            self._refresh_reservations()
            self._load_copies(self.book_edit.text())
        except Exception as exc:
            handle_exception(self, exc)
