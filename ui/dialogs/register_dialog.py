"""Registration dialog: allows new students to create library accounts."""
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
from ui.styles import set_kind, set_state
from ui.widgets.masked_inputs import make_email_edit, make_phone_edit


class RegisterDialog(QDialog):
    """Student account registration dialog with input validation and linked member creation."""

    def __init__(self, parent: QWidget | None, auth: AuthService, prefill_identifier: str = ""):
        super().__init__(parent)
        self.auth = auth
        self.setWindowTitle("Create Student Account • LibriQ")
        self.setFixedWidth(460)
        self.created_username = ""
        self.created_email = ""

        self._build_ui(prefill_identifier)

    def _build_ui(self, prefill_identifier: str) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        # Header Banner
        header = QFrame()
        header.setStyleSheet(
            "background-color: #0f172a; border-radius: 10px; padding: 14px 16px;"
        )
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(0, 0, 0, 0)
        h_layout.setSpacing(12)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_pixmap("logo", color="#14b8a6", size=32))
        h_layout.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        h_title = QLabel("Create Student Account")
        h_title.setStyleSheet("color: #ffffff; font-size: 13pt; font-weight: 700;")
        h_sub = QLabel("Register for library access, book loans, and hold requests")
        h_sub.setStyleSheet("color: #94a3b8; font-size: 8.5pt;")
        title_col.addWidget(h_title)
        title_col.addWidget(h_sub)
        h_layout.addLayout(title_col, 1)
        layout.addWidget(header)

        # Role Information Badge (TQM Poka-Yoke: public registration is strictly Student)
        role_badge = QFrame()
        role_badge.setStyleSheet(
            "background-color: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 6px; padding: 6px 10px;"
        )
        rb_layout = QHBoxLayout(role_badge)
        rb_layout.setContentsMargins(0, 0, 0, 0)
        rb_layout.setSpacing(6)
        rb_icon = QLabel()
        rb_icon.setPixmap(get_pixmap("user", color="#16a34a", size=14))
        rb_text = QLabel("Account Type: Student Member (Automatic Library Card Generated)")
        rb_text.setStyleSheet("color: #166534; font-size: 8.5pt; font-weight: 600;")
        rb_layout.addWidget(rb_icon)
        rb_layout.addWidget(rb_text, 1)
        layout.addWidget(role_badge)

        # Error Banner (hidden by default)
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

        # Full Name
        lbl_name = QLabel("Full Name *")
        lbl_name.setStyleSheet("font-weight: 600; font-size: 9pt; color: #334155;")
        self.txt_name = QLineEdit()
        self.txt_name.setPlaceholderText("e.g. Suhani Kesarwani")
        layout.addWidget(lbl_name)
        layout.addWidget(self.txt_name)

        # Email Address
        lbl_email = QLabel("Email Address *")
        lbl_email.setStyleSheet("font-weight: 600; font-size: 9pt; color: #334155;")
        self.txt_email = make_email_edit(placeholder="e.g. student@college.edu")
        if "@" in prefill_identifier:
            self.txt_email.setText(prefill_identifier.strip())
        layout.addWidget(lbl_email)
        layout.addWidget(self.txt_email)

        # Username (auto-derived or customized)
        lbl_user = QLabel("Username (Optional)")
        lbl_user.setStyleSheet("font-weight: 600; font-size: 9pt; color: #334155;")
        self.txt_user = QLineEdit()
        self.txt_user.setPlaceholderText("Auto-derived from email if left blank")
        if "@" in prefill_identifier:
            self.txt_user.setText(prefill_identifier.split("@")[0].replace(".", "_"))
        elif prefill_identifier:
            self.txt_user.setText(prefill_identifier.strip())
        layout.addWidget(lbl_user)
        layout.addWidget(self.txt_user)

        # Auto-update username placeholder/suggestion when email changes
        def _on_email_changed(text: str) -> None:
            if not self.txt_user.text() or self.txt_user.property("auto_set"):
                if "@" in text:
                    self.txt_user.setText(text.split("@")[0].replace(".", "_"))
                    self.txt_user.setProperty("auto_set", True)

        self.txt_email.textChanged.connect(_on_email_changed)

        # Phone Number (Optional)
        lbl_phone = QLabel("Phone Number (Optional)")
        lbl_phone.setStyleSheet("font-weight: 600; font-size: 9pt; color: #334155;")
        self.txt_phone = make_phone_edit()
        layout.addWidget(lbl_phone)
        layout.addWidget(self.txt_phone)

        # Password
        lbl_pw = QLabel("Password *")
        lbl_pw.setStyleSheet("font-weight: 600; font-size: 9pt; color: #334155;")
        self.txt_pw = QLineEdit()
        self.txt_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_pw.setPlaceholderText("Minimum 6 characters")
        layout.addWidget(lbl_pw)
        layout.addWidget(self.txt_pw)

        # Confirm Password
        lbl_cpw = QLabel("Confirm Password *")
        lbl_cpw.setStyleSheet("font-weight: 600; font-size: 9pt; color: #334155;")
        self.txt_cpw = QLineEdit()
        self.txt_cpw.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_cpw.setPlaceholderText("Re-enter password")
        layout.addWidget(lbl_cpw)
        layout.addWidget(self.txt_cpw)

        # Buttons
        layout.addSpacing(6)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.btn_cancel = QPushButton("Cancel")
        set_kind(self.btn_cancel, "secondary")
        self.btn_cancel.clicked.connect(self.reject)

        self.btn_save = QPushButton("Create Account")
        set_kind(self.btn_save, "navy")
        self.btn_save.setIcon(get_icon("check", color="#ffffff", size=16))
        self.btn_save.clicked.connect(self._on_submit)

        btn_row.addStretch()
        btn_row.addWidget(self.btn_cancel)
        btn_row.addWidget(self.btn_save)
        layout.addLayout(btn_row)

        # Clear errors on typing
        for field in (self.txt_name, self.txt_email, self.txt_phone, self.txt_pw, self.txt_cpw):
            field.textChanged.connect(self._clear_error)

    def _clear_error(self) -> None:
        self.banner.hide()
        set_state(self.txt_name, "")
        set_state(self.txt_email, "")
        set_state(self.txt_pw, "")
        set_state(self.txt_cpw, "")

    def _show_error(self, message: str) -> None:
        self.banner_text.setText(message)
        self.banner.show()

    def _on_submit(self) -> None:
        name = self.txt_name.text().strip()
        email = self.txt_email.text().strip()
        raw_phone = self.txt_phone.text().replace("_", "").strip()
        pw = self.txt_pw.text()
        cpw = self.txt_cpw.text()

        if not name:
            set_state(self.txt_name, "bad")
            self._show_error("Please enter your full name.")
            self.txt_name.setFocus()
            return

        if not email or "@" not in email:
            set_state(self.txt_email, "bad")
            self._show_error("Please enter a valid email address.")
            self.txt_email.setFocus()
            return

        if len(pw) < 6:
            set_state(self.txt_pw, "bad")
            self._show_error("Password must be at least 6 characters.")
            self.txt_pw.setFocus()
            return

        if pw != cpw:
            set_state(self.txt_cpw, "bad")
            self._show_error("Passwords do not match.")
            self.txt_cpw.setFocus()
            return

        # Optional phone validation
        phone_arg = raw_phone if raw_phone else None
        if phone_arg and len(phone_arg) != 10:
            set_state(self.txt_phone, "bad")
            self._show_error("Please enter a valid 10-digit mobile number, or leave blank.")
            self.txt_phone.setFocus()
            return

        try:
            user, member = self.auth.register_student(
                full_name=name,
                email=email,
                password=pw,
                confirm_password=cpw,
                phone=phone_arg,
                username=self.txt_user.text().strip() or None,
            )
            self.created_username = user.username
            self.created_email = user.email
            self.accept()
        except Exception as exc:
            self._show_error(str(exc))
