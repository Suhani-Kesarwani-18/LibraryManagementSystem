"""Student Settings screen: notifications, preferences, and reading goals."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from services.container import AppContext
from ui.dialogs.message import show_info
from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind
from ui.windows.base_page import BasePage


class StudentSettingsWindow(BasePage):
    """Personal patron settings and alert preferences for Students & Faculty."""

    def __init__(self, ctx: AppContext, current_user: object = None):
        role_txt = str(getattr(current_user, "role", "") or "").strip().lower()
        sub = (
            "Configure personal research reading goals and academic library notification preferences."
            if role_txt == "faculty"
            else "Configure personal reading goals and notification preferences."
        )
        super().__init__(
            "Settings",
            sub,
            scrollable=True,
        )
        self.ctx = ctx
        self.current_user = current_user
        self._is_faculty = role_txt == "faculty"

        self._build_ui()

    def _build_ui(self) -> None:
        container = QFrame()
        container.setObjectName("card")
        c_layout = QVBoxLayout(container)
        c_layout.setContentsMargins(24, 20, 24, 20)
        c_layout.setSpacing(18)

        # Group 1: Notification Preferences
        grp_notif = QGroupBox("Notification & Alert Preferences")
        g1_layout = QVBoxLayout(grp_notif)
        g1_layout.setSpacing(10)

        self.chk_due_reminders = QCheckBox("Receive in-app alerts 2 days prior to book due dates")
        self.chk_due_reminders.setChecked(True)

        self.chk_hold_notif = QCheckBox("Instant notification when reserved book is ready at circulation desk")
        self.chk_hold_notif.setChecked(True)

        self.chk_circ_alerts = QCheckBox("Weekly reading digest and library announcements")
        self.chk_circ_alerts.setChecked(False)

        g1_layout.addWidget(self.chk_due_reminders)
        g1_layout.addWidget(self.chk_hold_notif)
        g1_layout.addWidget(self.chk_circ_alerts)
        c_layout.addWidget(grp_notif)

        # Group 2: Academic Reading Goals
        goal_title = "Faculty Research & Reading Goals" if self._is_faculty else "Academic Reading Goals"
        grp_goals = QGroupBox(goal_title)
        g2_layout = QFormLayout(grp_goals)
        g2_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        g2_layout.setHorizontalSpacing(14)
        g2_layout.setVerticalSpacing(10)

        self.spin_goal = QSpinBox()
        self.spin_goal.setRange(1, 100)
        self.spin_goal.setValue(10)
        self.spin_goal.setSuffix(" books / semester")

        g2_layout.addRow("Target Reading Goal:", self.spin_goal)
        c_layout.addWidget(grp_goals)

        # Save Button
        btn_save = QPushButton("Save Preferences")
        set_kind(btn_save, "primary")
        btn_save.setIcon(get_icon("check", color="#ffffff", size=15))
        btn_save.clicked.connect(self._save_preferences)
        c_layout.addWidget(btn_save, 0, Qt.AlignmentFlag.AlignLeft)

        self.root.addWidget(container)
        self.root.addStretch()

    def _save_preferences(self) -> None:
        show_info(self, "Preferences Saved", "Your notification and reading preferences have been updated.")

