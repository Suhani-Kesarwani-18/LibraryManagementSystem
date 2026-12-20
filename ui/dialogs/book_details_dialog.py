"""Book Details dialog: comprehensive bibliographic and inventory inspection modal."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind


class BookDetailsDialog(QDialog):
    """View complete book record and physical copy inventory."""

    def __init__(self, parent: QWidget | None, book: dict, copies: list[dict]):
        super().__init__(parent)
        self.book = book
        self.copies = copies
        self.setWindowTitle(f"Book Details • {book.get('book_code', '')}")
        self.resize(650, 560)
        self.setMinimumSize(540, 460)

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
        icon_lbl.setPixmap(get_pixmap("books", color="#14b8a6", size=36))
        h_layout.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        h_title = QLabel(self.book.get("title", "Untitled Book"))
        h_title.setStyleSheet("color: #ffffff; font-size: 13pt; font-weight: 700;")
        h_title.setWordWrap(True)

        h_sub = QLabel(f"By {self.book.get('author', 'Unknown')} • {self.book.get('book_code', '')}")
        h_sub.setStyleSheet("color: #94a3b8; font-size: 9pt;")
        title_col.addWidget(h_title)
        title_col.addWidget(h_sub)
        h_layout.addLayout(title_col, 1)

        # Availability Status Badge
        avail = self.book.get("available_copies", 0)
        total = self.book.get("total_copies", 0)
        status_bg = "#16a34a" if avail > 0 else "#dc2626"
        status_lbl = QLabel(f"{avail}/{total} Available")
        status_lbl.setStyleSheet(
            f"background-color: {status_bg}; color: #ffffff; font-size: 8.5pt; font-weight: 700; "
            f"padding: 5px 12px; border-radius: 12px;"
        )
        status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h_layout.addWidget(status_lbl)

        layout.addWidget(header)

        # Bibliographic Metadata Grid
        meta_frame = QFrame()
        meta_frame.setObjectName("card")
        meta_grid = QGridLayout(meta_frame)
        meta_grid.setContentsMargins(14, 12, 14, 12)
        meta_grid.setHorizontalSpacing(16)
        meta_grid.setVerticalSpacing(8)

        fields = [
            ("ISBN", self.book.get("isbn") or "None assigned"),
            ("Category", self.book.get("category", "General")),
            ("Publisher", self.book.get("publisher") or "Not recorded"),
            ("Publication Year", str(self.book.get("publication_year") or "Not recorded")),
            ("Edition", self.book.get("edition") or "Standard edition"),
            ("Shelf Location", self.book.get("shelf_location") or "Not assigned"),
        ]

        for i, (label, val) in enumerate(fields):
            r, c = i // 2, (i % 2) * 2
            lbl = QLabel(f"{label}:")
            lbl.setStyleSheet("font-weight: 600; color: #64748b; font-size: 8.5pt;")
            value = QLabel(str(val))
            value.setStyleSheet("color: #1e293b; font-size: 9pt; font-weight: 500;")
            meta_grid.addWidget(lbl, r, c)
            meta_grid.addWidget(value, r, c + 1)

        layout.addWidget(meta_frame)

        # Description / Synopsis Section (if available)
        desc_text = self.book.get("description", "").strip()
        if desc_text:
            desc_lbl = QLabel("Description / Notes:")
            desc_lbl.setStyleSheet("font-weight: 600; color: #334155; font-size: 8.5pt;")
            layout.addWidget(desc_lbl)

            desc_browser = QTextBrowser()
            desc_browser.setText(desc_text)
            desc_browser.setMaximumHeight(70)
            desc_browser.setStyleSheet(
                "background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 6px;"
            )
            layout.addWidget(desc_browser)

        # Physical Copies Section
        copies_lbl = QLabel(f"Physical Copies Inventory ({len(self.copies)} copy/copies):")
        copies_lbl.setStyleSheet("font-weight: 600; color: #334155; font-size: 9pt;")
        layout.addWidget(copies_lbl)

        table = QTableWidget()
        table.setColumnCount(3)
        table.setHorizontalHeaderLabels(["Copy Barcode", "Inventory Status", "Physical Condition"])
        table.horizontalHeader().setStretchLastSection(True)
        table.setRowCount(len(self.copies))
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setAlternatingRowColors(True)
        table.setStyleSheet("QTableWidget { border: 1px solid #e2e8f0; border-radius: 6px; }")

        for row_idx, copy in enumerate(self.copies):
            c_code = QTableWidgetItem(copy.get("copy_code", ""))
            status = copy.get("status", "AVAILABLE")
            c_status = QTableWidgetItem(status)
            c_cond = QTableWidgetItem(copy.get("condition", "Good"))

            # Color status
            if status == "AVAILABLE":
                c_status.setForeground(Qt.GlobalColor.darkGreen)
            elif status == "ISSUED":
                c_status.setForeground(Qt.GlobalColor.darkBlue)
            else:
                c_status.setForeground(Qt.GlobalColor.red)

            table.setItem(row_idx, 0, c_code)
            table.setItem(row_idx, 1, c_status)
            table.setItem(row_idx, 2, c_cond)

        table.setMinimumHeight(130)
        layout.addWidget(table, 1)

        # Footer Button
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_close = QPushButton("Close")
        set_kind(btn_close, "secondary")
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_close)
        layout.addLayout(btn_row)

