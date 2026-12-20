"""Student Profile screen: view personal membership details and update password."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from services.container import AppContext
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind
from ui.windows.base_page import BasePage
from validators.errors import ValidationError


class StudentProfileWindow(BasePage):
    """View personal patron information and security management."""

    def __init__(self, ctx: AppContext, current_user: object = None):
        super().__init__(
            "My Profile",
            "Review your patron registry information and manage your login security.",
            scrollable=True,
        )
        self.ctx = ctx
        self.current_user = current_user
        self.user_id: int | None = None
        self.member_data: dict | None = None
        self._resolve_identity()

        # Split layout with Profile info on left and Change Password on right
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(16)
        cards_layout.addWidget(self._build_info_card(), 3)
        cards_layout.addWidget(self._build_password_card(), 2)

        self.root.addLayout(cards_layout)
        self.refresh()

    def _resolve_identity(self) -> None:
        self.user_id = getattr(self.current_user, "id", None) if self.current_user else None
        if not self.user_id and isinstance(self.current_user, dict):
            self.user_id = self.current_user.get("id")

        if self.user_id:
            self.member_data = self.ctx.members.get_by_user_id(self.user_id)

    def _build_info_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        header = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(get_pixmap("members", color="#14b8a6", size=36))
        header.addWidget(icon)

        t_col = QVBoxLayout()
        t_col.setSpacing(2)
        h_title = QLabel("Patron Membership Information")
        h_title.setStyleSheet("font-size: 11pt; font-weight: 700; color: #0f172a;")
        h_sub = QLabel("Official institutional library records")
        h_sub.setStyleSheet("font-size: 9pt; color: #475569;")
        t_col.addWidget(h_title)
        t_col.addWidget(h_sub)
        header.addLayout(t_col, 1)
        layout.addLayout(header)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)

        self.lbl_name = QLabel("—")
        self.lbl_email = QLabel("—")
        self.lbl_phone = QLabel("—")
        self.lbl_code = QLabel("—")
        self.lbl_type = QLabel("Student")
        self.lbl_status = QLabel("ACTIVE")
        self.lbl_joined = QLabel("—")

        items = [
            ("Full Name:", self.lbl_name),
            ("Email Address:", self.lbl_email),
            ("Mobile Phone:", self.lbl_phone),
            ("Library Card ID:", self.lbl_code),
            ("Membership Type:", self.lbl_type),
            ("Account Status:", self.lbl_status),
            ("Joined Date:", self.lbl_joined),
        ]

        for i, (label_txt, widget) in enumerate(items):
            lbl = QLabel(label_txt)
            lbl.setStyleSheet("font-weight: 600; color: #475569; font-size: 9.5pt;")
            widget.setStyleSheet("color: #0f172a; font-size: 9.5pt; font-weight: 600;")
            grid.addWidget(lbl, i, 0)
            grid.addWidget(widget, i, 1)

        layout.addLayout(grid)

        btn_phone = QPushButton("Update Mobile Phone")
        set_kind(btn_phone, "secondary")
        btn_phone.setIcon(get_icon("edit", color="#1e293b", size=14))
        btn_phone.clicked.connect(self._update_phone)
        layout.addWidget(btn_phone, 0, Qt.AlignmentFlag.AlignLeft)

        layout.addStretch()
        return card

    def _build_password_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        header = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(get_pixmap("lock", color="#0d9488", size=32))
        header.addWidget(icon)

        t_col = QVBoxLayout()
        t_col.setSpacing(2)
        h_title = QLabel("Account Security")
        h_title.setStyleSheet("font-size: 11pt; font-weight: 700; color: #0f172a;")
        h_sub = QLabel("Update your sign-in password")
        h_sub.setStyleSheet("font-size: 8.5pt; color: #64748b;")
        t_col.addWidget(h_title)
        t_col.addWidget(h_sub)
        header.addLayout(t_col, 1)
        layout.addLayout(header)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(10)

        self.txt_current_pw = QLineEdit()
        self.txt_current_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_current_pw.setPlaceholderText("Enter current password")

        self.txt_new_pw = QLineEdit()
        self.txt_new_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_new_pw.setPlaceholderText("Minimum 8 characters")

        self.txt_confirm_pw = QLineEdit()
        self.txt_confirm_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_confirm_pw.setPlaceholderText("Re-type new password")

        form.addRow("Current Password:", self.txt_current_pw)
        form.addRow("New Password:", self.txt_new_pw)
        form.addRow("Confirm Password:", self.txt_confirm_pw)
        layout.addLayout(form)

        hint = QLabel("• At least 8 characters\n• Include letters, numbers, and symbols")
        hint.setStyleSheet("font-size: 8pt; color: #64748b; line-height: 1.3;")
        layout.addWidget(hint)

        btn_save = QPushButton("Update Password")
        set_kind(btn_save, "primary")
        btn_save.setIcon(get_icon("check", color="#ffffff", size=15))
        btn_save.clicked.connect(self._change_password)
        layout.addWidget(btn_save)

        layout.addStretch()
        return card

    def refresh(self) -> None:
        self._resolve_identity()
        if not self.member_data:
            return

        self.lbl_name.setText(self.member_data.get("full_name", ""))
        self.lbl_email.setText(self.member_data.get("email", ""))
        self.lbl_phone.setText(self.member_data.get("phone", ""))
        self.lbl_code.setText(self.member_data.get("member_code", ""))
        self.lbl_type.setText(self.member_data.get("member_type", "Student"))
        self.lbl_status.setText(self.member_data.get("status", "ACTIVE"))
        self.lbl_joined.setText(str(self.member_data.get("joined_date", "")))

    def _update_phone(self) -> None:
        if not self.user_id:
            show_warning(self, "Session Error", "User session is invalid.")
            return
        cur = self.member_data.get("phone", "") if self.member_data else ""
        new_phone, ok = QInputDialog.getText(
            self, "Update Mobile Phone",
            "Enter 10-digit Indian mobile number (starts with 6, 7, 8, or 9):",
            text=cur,
        )
        if not ok or not new_phone.strip():
            return
        try:
            updated = self.ctx.members.update_own_phone(self.user_id, new_phone.strip())
            self.member_data = updated
            self.refresh()
            show_info(self, "Profile Updated", f"Mobile phone updated to {updated['phone']}.")
        except Exception as exc:
            handle_exception(self, exc)

    def _change_password(self) -> None:
        if not self.user_id:
            show_warning(self, "Security Error", "User session is invalid.")
            return

        current_pw = self.txt_current_pw.text()
        new_pw = self.txt_new_pw.text()
        confirm_pw = self.txt_confirm_pw.text()

        if not current_pw:
            show_warning(self, "Validation Error", "Please enter your current password.")
            self.txt_current_pw.setFocus()
            return

        if not new_pw:
            show_warning(self, "Validation Error", "Please enter a new password.")
            self.txt_new_pw.setFocus()
            return

        if new_pw != confirm_pw:
            show_warning(self, "Password Mismatch", "New Password and Confirm Password do not match.")
            self.txt_confirm_pw.setFocus()
            return

        try:
            self.ctx.auth.change_password(self.user_id, current_pw, new_pw)
            show_info(self, "Password Updated", "Your password has been changed successfully.")
            self.txt_current_pw.clear()
            self.txt_new_pw.clear()
            self.txt_confirm_pw.clear()
        except ValidationError as exc:
            msg = "\n".join(exc.errors.values())
            show_warning(self, "Validation Error", msg)
        except Exception as exc:
            handle_exception(self, exc)

