"""Library Policy & System Settings Dialog for Administrators."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from services.container import AppContext
from ui.dialogs.message import handle_exception, show_info
from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind


class SettingsDialog(QDialog):
    """Admin configuration modal for dynamic library rules and parameters."""

    settings_updated = Signal()

    def __init__(self, parent: QWidget | None, ctx: AppContext):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Library Policy & Settings • LibriQ")
        self.resize(500, 420)
        self.setMinimumSize(440, 360)

        self._build_ui()
        self._load_current_settings()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        # Header Banner
        header = QFrame()
        header.setStyleSheet("background-color: #0f172a; border-radius: 8px; padding: 12px 16px;")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(0, 0, 0, 0)
        h_layout.setSpacing(12)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_pixmap("reset", color="#14b8a6", size=30))
        h_layout.addWidget(icon_lbl)

        t_col = QVBoxLayout()
        t_col.setSpacing(2)
        h_title = QLabel("System Policies & Parameters")
        h_title.setStyleSheet("color: #ffffff; font-size: 11pt; font-weight: 700;")
        h_sub = QLabel("Configure rules, loan durations, and fine structures")
        h_sub.setStyleSheet("color: #94a3b8; font-size: 8.5pt;")
        t_col.addWidget(h_title)
        t_col.addWidget(h_sub)
        h_layout.addLayout(t_col, 1)

        layout.addWidget(header)

        # Settings Form Card
        form_card = QFrame()
        form_card.setObjectName("card")
        form = QFormLayout(form_card)
        form.setContentsMargins(16, 14, 16, 14)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(12)

        self.txt_library_name = QLineEdit()
        self.txt_library_name.setPlaceholderText("Institutional library title")

        self.spin_loan_days = QSpinBox()
        self.spin_loan_days.setRange(1, 90)
        self.spin_loan_days.setSuffix(" days")

        self.spin_fine_rate = QDoubleSpinBox()
        self.spin_fine_rate.setRange(0.0, 100.0)
        self.spin_fine_rate.setPrefix("₹ ")
        self.spin_fine_rate.setSuffix(" / day")
        self.spin_fine_rate.setDecimals(2)

        self.spin_fine_max = QDoubleSpinBox()
        self.spin_fine_max.setRange(0.0, 5000.0)
        self.spin_fine_max.setPrefix("₹ ")
        self.spin_fine_max.setDecimals(2)

        self.spin_max_loans = QSpinBox()
        self.spin_max_loans.setRange(1, 20)
        self.spin_max_loans.setSuffix(" books")

        self.spin_hold_days = QSpinBox()
        self.spin_hold_days.setRange(1, 30)
        self.spin_hold_days.setSuffix(" days")

        self.txt_timings = QLineEdit()
        self.txt_timings.setPlaceholderText("e.g. 09:00 AM - 05:00 PM")

        form.addRow("Library Name:", self.txt_library_name)
        form.addRow("Library Timings:", self.txt_timings)
        form.addRow("Loan Period:", self.spin_loan_days)
        form.addRow("Overdue Fine Rate:", self.spin_fine_rate)
        form.addRow("Max Fine Cap:", self.spin_fine_max)
        form.addRow("Max Books Per Patron:", self.spin_max_loans)
        form.addRow("Reservation Hold Window:", self.spin_hold_days)

        layout.addWidget(form_card)
        layout.addStretch()

        # Footer Buttons
        footer = QHBoxLayout()
        footer.addStretch()

        btn_cancel = QPushButton("Cancel")
        set_kind(btn_cancel, "secondary")
        btn_cancel.clicked.connect(self.reject)
        footer.addWidget(btn_cancel)

        btn_save = QPushButton("Save Settings")
        set_kind(btn_save, "primary")
        btn_save.setIcon(get_icon("check", color="#ffffff", size=15))
        btn_save.clicked.connect(self._save_settings)
        footer.addWidget(btn_save)

        layout.addLayout(footer)

    def _load_current_settings(self) -> None:
        self.txt_library_name.setText(self.ctx.settings_svc.get("LIBRARY_NAME", "LibriQ Central Library"))
        self.txt_timings.setText(self.ctx.settings_svc.get("LIBRARY_TIMINGS", "09:00 AM - 05:00 PM"))
        self.spin_loan_days.setValue(self.ctx.settings_svc.get_int("LOAN_PERIOD_DAYS", 14))
        self.spin_fine_rate.setValue(self.ctx.settings_svc.get_float("FINE_PER_DAY", 2.0))
        self.spin_fine_max.setValue(self.ctx.settings_svc.get_float("FINE_MAX", 500.0))
        self.spin_max_loans.setValue(self.ctx.settings_svc.get_int("MAX_ACTIVE_LOANS_PER_MEMBER", 3))
        self.spin_hold_days.setValue(self.ctx.settings_svc.get_int("RESERVATION_HOLD_DAYS", 3))

    def _save_settings(self) -> None:
        try:
            self.ctx.settings_svc.set("LIBRARY_NAME", self.txt_library_name.text().strip() or "LibriQ")
            self.ctx.settings_svc.set("LIBRARY_TIMINGS", self.txt_timings.text().strip())
            self.ctx.settings_svc.set("LOAN_PERIOD_DAYS", str(self.spin_loan_days.value()))
            self.ctx.settings_svc.set("FINE_PER_DAY", f"{self.spin_fine_rate.value():.2f}")
            self.ctx.settings_svc.set("FINE_MAX", f"{self.spin_fine_max.value():.2f}")
            self.ctx.settings_svc.set("MAX_ACTIVE_LOANS_PER_MEMBER", str(self.spin_max_loans.value()))
            self.ctx.settings_svc.set("RESERVATION_HOLD_DAYS", str(self.spin_hold_days.value()))

            show_info(self, "Settings Saved", "Library policy configuration updated successfully.")
            self.settings_updated.emit()
            self.accept()
        except Exception as exc:
            handle_exception(self, exc)

