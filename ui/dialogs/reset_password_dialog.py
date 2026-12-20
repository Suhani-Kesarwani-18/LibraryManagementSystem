"""Password reset dialog: allows authorized users to reset their password."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from services.auth_service import AuthService
from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind


class ResetPasswordDialog(QDialog):
    """Secure password reset dialog for existing user accounts."""

    def __init__(self, parent: QWidget | None, auth: AuthService, prefill_identifier: str = ""):
        super().__init__(parent)
        self.auth = auth
        self.setWindowTitle("Reset Password • LibriQ")
        self.setFixedWidth(440)
        self.reset_identifier = ""

        self._build_ui(prefill_identifier)

    def _build_ui(self, prefill_identifier: str) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        # Header Banner
        header = QFrame()
        header.setStyleSheet(
            "background-color: #0f172a; border-radius: 10px; padding: 14px 16px;"
        )
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(0, 0, 0, 0)
        h_layout.setSpacing(12)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_pixmap("lock", color="#14b8a6", size=30))
        h_layout.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        h_title = QLabel("Reset Password")
        h_title.setStyleSheet("color: #ffffff; font-size: 13pt; font-weight: 700;")
        h_sub = QLabel("Update credentials for your account")
        h_sub.setStyleSheet("color: #94a3b8; font-size: 9pt;")
        title_col.addWidget(h_title)
        title_col.addWidget(h_sub)
        h_layout.addLayout(title_col, 1)
        layout.addWidget(header)

        # Error Banner
        self.banner = QFrame()
        self.banner.setStyleSheet(
            "background-color: #fef2f2; border: 1px solid #fecaca; border-radius: 6px; padding: 6px 10px;"
        )
        self.banner.hide()
        b_box = QHBoxLayout(self.banner)
        b_box.setContentsMargins(0, 0, 0, 0)
        b_box.setSpacing(8)
        self.banner_icon = QLabel()
        self.banner_icon.setPixmap(get_pixmap("alert", color="#dc2626", size=16))
        self.banner_text = QLabel()
        self.banner_text.setStyleSheet("color: #b91c1c; font-size: 9pt; font-weight: 500;")
        self.banner_text.setWordWrap(True)
        b_box.addWidget(self.banner_icon)
        b_box.addWidget(self.banner_text, 1)
        layout.addWidget(self.banner)

        # Identifier
        lbl_id = QLabel("Username or Registered Email")
        lbl_id.setStyleSheet("font-weight: 600; font-size: 9pt; color: #334155;")
        self.txt_id = QLineEdit()
        self.txt_id.setPlaceholderText("Enter your username or email")
        self.txt_id.setText(prefill_identifier.strip())
        layout.addWidget(lbl_id)
        layout.addWidget(self.txt_id)

        # New Password
        lbl_pw = QLabel("New Password")
        lbl_pw.setStyleSheet("font-weight: 600; font-size: 9pt; color: #334155;")
        self.txt_pw = QLineEdit()
        self.txt_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_pw.setPlaceholderText("Minimum 6 characters")
        layout.addWidget(lbl_pw)
        layout.addWidget(self.txt_pw)

        # Confirm Password
        lbl_cpw = QLabel("Confirm New Password")
        lbl_cpw.setStyleSheet("font-weight: 600; font-size: 9pt; color: #334155;")
        self.txt_cpw = QLineEdit()
        self.txt_cpw.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_cpw.setPlaceholderText("Re-enter new password")
        layout.addWidget(lbl_cpw)
        layout.addWidget(self.txt_cpw)

        # Buttons
        layout.addSpacing(6)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.btn_cancel = QPushButton("Cancel")
        set_kind(self.btn_cancel, "secondary")
        self.btn_cancel.clicked.connect(self.reject)

        self.btn_save = QPushButton("Reset Password")
        set_kind(self.btn_save, "navy")
        self.btn_save.setIcon(get_icon("check", color="#ffffff", size=16))
        self.btn_save.clicked.connect(self._on_submit)

        btn_row.addStretch()
        btn_row.addWidget(self.btn_cancel)
        btn_row.addWidget(self.btn_save)
        layout.addLayout(btn_row)

        for field in (self.txt_id, self.txt_pw, self.txt_cpw):
            field.textChanged.connect(self._clear_error)

    def _clear_error(self) -> None:
        self.banner.hide()

    def _show_error(self, message: str) -> None:
        self.banner_text.setText(message)
        self.banner.show()

    def _on_submit(self) -> None:
        ident = self.txt_id.text().strip()
        pw = self.txt_pw.text()
        cpw = self.txt_cpw.text()

        if not ident:
            self._show_error("Please enter username or registered email.")
            self.txt_id.setFocus()
            return

        if len(pw) < 6:
            self._show_error("New password must be at least 6 characters.")
            self.txt_pw.setFocus()
            return

        if pw != cpw:
            self._show_error("Passwords do not match.")
            self.txt_cpw.setFocus()
            return

        try:
            success = self.auth.reset_password(ident, pw)
            if not success:
                self._show_error(f"No account found matching '{ident}'.")
                return
            self.reset_identifier = ident
            self.accept()
        except Exception as exc:
            self._show_error(str(exc))

