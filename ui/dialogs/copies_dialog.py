"""Manage the physical copies of one book (status and condition)."""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QVBoxLayout)

from config import settings
from services.container import AppContext
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception, show_info
from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind
from ui.widgets.data_table import DataTable


class CopiesDialog(QDialog):
    def __init__(self, parent, ctx: AppContext, book: dict):
        super().__init__(parent)
        self.ctx, self.book = ctx, book
        self.changed = False
        self.setWindowTitle(f"Manage Copies: {book['book_code']} — {book['title']}")
        self.resize(680, 440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header Banner
        banner = QFrame()
        banner.setStyleSheet("background-color: #f0fdfa; border: 1px solid #99f6e4; border-radius: 6px; padding: 6px 10px;")
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(4, 4, 4, 4)
        b_layout.setSpacing(8)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_pixmap("copies", color="#0d9488", size=20))
        b_layout.addWidget(icon_lbl)

        info_lbl = QLabel(
            "<b>Physical Copy Tracking:</b> ISSUED status is managed automatically by Circulation. "
            "Use this dialog to update physical copy conditions or declare copies Lost/Withdrawn."
        )
        info_lbl.setStyleSheet("color: #0f766e; font-size: 9pt;")
        info_lbl.setWordWrap(True)
        b_layout.addWidget(info_lbl, 1)
        layout.addWidget(banner)

        # Table
        self.table = DataTable([
            ("copy_code", "Copy Barcode"),
            ("status", "Current Status"),
            ("condition", "Physical Condition")
        ], "This book has no registered physical copies.")
        layout.addWidget(self.table, 1)

        # Controls
        ctrl_card = QFrame()
        ctrl_card.setObjectName("card")
        row = QHBoxLayout(ctrl_card)
        row.setContentsMargins(10, 8, 10, 8)
        row.setSpacing(8)

        btn_avail = QPushButton("Mark Available")
        set_kind(btn_avail, "success")
        btn_avail.setIcon(get_icon("check", color="#ffffff", size=14))
        btn_avail.clicked.connect(lambda: self._set_status("AVAILABLE"))
        row.addWidget(btn_avail)

        btn_lost = QPushButton("Mark Lost")
        set_kind(btn_lost, "danger")
        btn_lost.setIcon(get_icon("alert", color="#ffffff", size=14))
        btn_lost.clicked.connect(lambda: self._set_status("LOST"))
        row.addWidget(btn_lost)

        btn_withdrawn = QPushButton("Mark Withdrawn")
        set_kind(btn_withdrawn, "secondary")
        btn_withdrawn.setIcon(get_icon("delete", color="#1e293b", size=14))
        btn_withdrawn.clicked.connect(lambda: self._set_status("WITHDRAWN"))
        row.addWidget(btn_withdrawn)

        row.addStretch()

        self.condition = QComboBox()
        self.condition.addItems(settings.COPY_CONDITIONS)
        row.addWidget(self.condition)

        set_cond = QPushButton("Set Condition")
        set_kind(set_cond, "navy")
        set_cond.setIcon(get_icon("edit", color="#ffffff", size=14))
        set_cond.clicked.connect(self._set_condition)
        row.addWidget(set_cond)

        layout.addWidget(ctrl_card)
        self._reload()

    def _reload(self) -> None:
        self.table.set_rows(self.ctx.books.list_copies(self.book["id"]))

    def _selected(self) -> dict | None:
        row = self.table.selected_row()
        if row is None:
            show_info(self, "Select a copy", "Please select a copy in the table first.")
        return row

    def _set_status(self, status: str) -> None:
        row = self._selected()
        if row and confirm(self, "Change copy status", f"Mark copy {row['copy_code']} as {status}?"):
            try:
                self.ctx.books.update_copy(row["copy_code"], status=status)
                self.changed = True
            except Exception as exc:
                handle_exception(self, exc)
            self._reload()

    def _set_condition(self) -> None:
        row = self._selected()
        if row and confirm(self, "Change condition", f"Set the condition of {row['copy_code']} to {self.condition.currentText()}?"):
            try:
                self.ctx.books.update_copy(row["copy_code"], condition=self.condition.currentText())
                self.changed = True
            except Exception as exc:
                handle_exception(self, exc)
            self._reload()
