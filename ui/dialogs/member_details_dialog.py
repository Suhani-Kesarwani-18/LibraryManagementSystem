"""Member Details dialog: comprehensive patron inspection modal."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind


class MemberDetailsDialog(QDialog):
    """View complete member profile, active loans, and fine status."""

    def __init__(self, parent: QWidget | None, member_summary: dict):
        super().__init__(parent)
        self.summary = member_summary
        self.member = member_summary.get("member", {})
        self.loans = member_summary.get("loans", [])
        self.setWindowTitle(f"Member Details • {self.member.get('member_code', '')}")
        self.resize(700, 600)
        self.setMinimumSize(580, 480)

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # Header Banner
        header = QFrame()
        header.setStyleSheet(
            "background-color: #0f172a; border-radius: 10px; padding: 14px 16px;"
        )
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(0, 0, 0, 0)
        h_layout.setSpacing(14)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_pixmap("members", color="#14b8a6", size=36))
        h_layout.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        h_name = QLabel(self.member.get("full_name", "Unknown Member"))
        h_name.setStyleSheet("color: #ffffff; font-size: 13pt; font-weight: 700;")
        h_name.setWordWrap(True)

        h_sub = QLabel(f"Code: {self.member.get('member_code', '')} • Type: {self.member.get('member_type', 'Student')}")
        h_sub.setStyleSheet("color: #94a3b8; font-size: 9pt;")
        title_col.addWidget(h_name)
        title_col.addWidget(h_sub)
        h_layout.addLayout(title_col, 1)

        # Status Badge
        status = self.member.get("status", "ACTIVE")
        status_bg = "#16a34a" if status == "ACTIVE" else "#dc2626"
        status_lbl = QLabel(status)
        status_lbl.setStyleSheet(
            f"background-color: {status_bg}; color: #ffffff; font-size: 8.5pt; font-weight: 700; "
            f"padding: 5px 12px; border-radius: 12px;"
        )
        status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h_layout.addWidget(status_lbl)

        layout.addWidget(header)

        # Patron Information Grid
        info_frame = QFrame()
        info_frame.setObjectName("card")
        info_grid = QGridLayout(info_frame)
        info_grid.setContentsMargins(14, 12, 14, 12)
        info_grid.setHorizontalSpacing(16)
        info_grid.setVerticalSpacing(8)

        unpaid = self.summary.get("unpaid_fines", 0.0)
        unpaid_text = f"₹{unpaid:.2f}" if unpaid > 0 else "₹0.00 (Clear)"
        unpaid_color = "#dc2626" if unpaid > 0 else "#16a34a"

        fields = [
            ("Email", self.member.get("email") or "Not provided"),
            ("Phone", self.member.get("phone") or "Not provided"),
            ("Joined Date", str(self.member.get("joined_date") or "Unknown")),
            ("Active Loans", f"{self.summary.get('active_loans', 0)} book(s)"),
            ("Total Borrowings", f"{self.summary.get('total_loans', 0)} time(s)"),
            ("Outstanding Fines", unpaid_text),
        ]

        for i, (label, val) in enumerate(fields):
            r, c = i // 2, (i % 2) * 2
            lbl = QLabel(f"{label}:")
            lbl.setStyleSheet("font-weight: 600; color: #64748b; font-size: 8.5pt;")
            val_lbl = QLabel(str(val))
            if label == "Outstanding Fines":
                val_lbl.setStyleSheet(f"color: {unpaid_color}; font-size: 8.5pt; font-weight: 700;")
            else:
                val_lbl.setStyleSheet("color: #0f172a; font-size: 8.5pt;")
            info_grid.addWidget(lbl, r, c)
            info_grid.addWidget(val_lbl, r, c + 1)

        layout.addWidget(info_frame)

        # Loans Table Header
        lbl_loans = QLabel("Borrowing & Circulation Records")
        lbl_loans.setStyleSheet("font-size: 10pt; font-weight: 700; color: #0f172a; margin-top: 4px;")
        layout.addWidget(lbl_loans)

        # Loans Table
        self.table = QTableWidget()
        headers = ["Copy Code", "Book Title", "Issue Date", "Due Date", "Returned Date", "Overdue", "Fine", "Status"]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(self.loans))
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        header_view = self.table.horizontalHeader()
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for col in [0, 2, 3, 4, 5, 6, 7]:
            header_view.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)

        for row_idx, loan in enumerate(self.loans):
            self.table.setItem(row_idx, 0, QTableWidgetItem(str(loan.get("copy_code", ""))))
            self.table.setItem(row_idx, 1, QTableWidgetItem(str(loan.get("title", ""))))
            self.table.setItem(row_idx, 2, QTableWidgetItem(str(loan.get("issue_date", ""))))
            self.table.setItem(row_idx, 3, QTableWidgetItem(str(loan.get("due_date", ""))))
            self.table.setItem(row_idx, 4, QTableWidgetItem(str(loan.get("returned_date") or "—")))
            overdue = loan.get("overdue_days", 0)
            self.table.setItem(row_idx, 5, QTableWidgetItem(f"{overdue} day(s)" if overdue > 0 else "0"))
            fine = loan.get("fine", 0)
            self.table.setItem(row_idx, 6, QTableWidgetItem(f"₹{fine:.2f}" if fine else "₹0.00"))
            status_item = QTableWidgetItem(str(loan.get("status", "")))
            if loan.get("status") == "Overdue":
                status_item.setForeground(Qt.GlobalColor.red)
            elif loan.get("status") == "Returned":
                status_item.setForeground(Qt.GlobalColor.darkGreen)
            self.table.setItem(row_idx, 7, status_item)

        if not self.loans:
            placeholder = QLabel("No loan records found for this member.")
            placeholder.setStyleSheet("color: #64748b; font-style: italic; padding: 12px;")
            placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(placeholder, 1)
        else:
            layout.addWidget(self.table, 1)

        # Footer Buttons
        footer = QHBoxLayout()
        footer.addStretch()
        btn_close = QPushButton("Close")
        set_kind(btn_close, "secondary")
        btn_close.setIcon(get_icon("cancel", color="#1e293b", size=15))
        btn_close.clicked.connect(self.accept)
        footer.addWidget(btn_close)

        layout.addLayout(footer)

