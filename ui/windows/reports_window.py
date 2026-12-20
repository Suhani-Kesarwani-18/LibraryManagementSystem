"""Reports screen: preview a report and export it to PDF or Excel."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QPushButton, QVBoxLayout, QWidget)

from reports.report_data import REPORT_TITLES
from services.container import AppContext
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage


class ReportsWindow(BasePage):
    def __init__(self, ctx: AppContext, role: str | None = None):
        super().__init__(
            "Reports and Exports",
            "Real-time operational and analytical reports compiled from live SQLite data with one-click export.",
            scrollable=False
        )
        self.ctx = ctx
        self.role = role or getattr(ctx.audit, "current_role", None)

        # Report Controls Card
        bar_card = QFrame()
        bar_card.setObjectName("card")
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(14, 10, 14, 10)
        bar.setSpacing(10)

        lbl = QLabel("Choose Report:")
        lbl.setStyleSheet("color: #475569; font-weight: 600; font-size: 9.5pt;")
        bar.addWidget(lbl)

        self.combo = QComboBox()
        self.combo.setMinimumWidth(260)
        titles = self.ctx.report_data.available_titles(self.role)
        for key, title in titles.items():
            self.combo.addItem(title, key)
        self.combo.currentIndexChanged.connect(self.refresh)
        bar.addWidget(self.combo)

        preview = QPushButton("Preview")
        preview.setIcon(get_icon("reports", color="#ffffff", size=15))
        preview.clicked.connect(self.refresh)
        bar.addWidget(preview)

        pdf = QPushButton("Export PDF")
        set_kind(pdf, "danger")
        pdf.setIcon(get_icon("pdf", color="#ffffff", size=15))
        pdf.clicked.connect(lambda: self.export("pdf"))
        bar.addWidget(pdf)

        excel = QPushButton("Export Excel")
        set_kind(excel, "success")
        excel.setIcon(get_icon("excel", color="#ffffff", size=15))
        excel.clicked.connect(lambda: self.export("excel"))
        bar.addWidget(excel)

        csv_btn = QPushButton("Export CSV")
        set_kind(csv_btn, "secondary")
        csv_btn.setIcon(get_icon("reports", color="#1e293b", size=15))
        csv_btn.clicked.connect(lambda: self.export("csv"))
        bar.addWidget(csv_btn)

        bar.addStretch()
        self.root.addWidget(bar_card)

        # Summary Info Strip
        self.summary = QLabel("")
        self.summary.setStyleSheet(
            "background-color: #f0fdfa; border: 1px solid #99f6e4; color: #0f766e; "
            "font-weight: 600; padding: 8px 14px; border-radius: 6px; font-size: 9.5pt;"
        )
        self.summary.setWordWrap(True)
        self.root.addWidget(self.summary)

        # Preview Table
        self.table = DataTable([], "Select a report above and click Preview to view live data.")
        self.root.addWidget(self.table, 1)

    def refresh(self) -> None:
        key = self.combo.currentData()
        if key is None:
            return
        try:
            report = self.ctx.exports.preview(key)
        except Exception as exc:
            handle_exception(self, exc)
            return
        self.summary.setText("   •   ".join(report.summary))
        self.table.set_columns([(str(c), str(c)) for c in report.data.columns])
        self.table.set_rows(report.data.to_dict("records"))

    def export(self, fmt: str) -> None:
        key = self.combo.currentData()
        default = self.ctx.exports.default_filename(key, fmt)
        default.parent.mkdir(parents=True, exist_ok=True)
        if fmt == "pdf":
            pattern = "PDF files (*.pdf)"
        elif fmt == "excel":
            pattern = "Excel files (*.xlsx)"
        else:
            pattern = "CSV files (*.csv)"
        path, _ = QFileDialog.getSaveFileName(self, "Save report", str(default), pattern)
        if not path:
            return                                   # user cancelled: nothing is written
        try:
            saved = self.ctx.exports.export(key, fmt, path)
        except Exception as exc:
            handle_exception(self, exc)
            return
        if confirm(self, "Export complete", f"Report saved to:\n{saved}", "Open the file now?",
                   yes_text="Open file", no_text="Close"):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(saved).resolve())))
