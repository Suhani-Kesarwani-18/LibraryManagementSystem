"""Login window: professional desktop authentication screen for LibriQ."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config import settings
from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind, set_state


class LoginWindow(QWidget):
    """Modern, high-fidelity login window for LibriQ.

    Emits signals for authentication attempts and navigation so backend
    controllers can wire secure auth logic without coupling UI to DB models.
    """

    login_requested = Signal(str, str, bool)  # (username_or_email, password, remember_me)
    forgot_password_requested = Signal()
    register_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("loginWindow")
        self.setWindowTitle(f"Sign In • {settings.APP_NAME}")
        self.resize(580, 780)
        self.setMinimumSize(460, 620)
        self.preset_buttons: dict[str, QPushButton] = {}

        self._build_ui()

    def _build_ui(self) -> None:
        self.setStyleSheet("QWidget#loginWindow { background-color: #f1f5f9; }")
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        scroll_area = QScrollArea(self)
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        scroll_content = QWidget()
        scroll_content.setObjectName("loginScrollContent")
        scroll_content.setStyleSheet("QWidget#loginScrollContent { background-color: transparent; }")
        outer_layout = QVBoxLayout(scroll_content)
        outer_layout.setContentsMargins(24, 24, 24, 24)
        outer_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Single-Page Centered Login Card (matches clean reference card)
        card = QFrame()
        card.setObjectName("loginCard")
        card.setMaximumWidth(530)
        card.setMinimumWidth(440)
        card.setStyleSheet(
            "QFrame#loginCard {"
            "  background-color: #ffffff;"
            "  border: 1px solid #e2e8f0;"
            "  border-radius: 14px;"
            "}"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        # --- Single Unified White Body ---
        body = QWidget()
        body.setObjectName("loginBody")
        body.setStyleSheet(
            "QWidget#loginBody {"
            "  background-color: #ffffff;"
            "  border-radius: 14px;"
            "}"
        )
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(32, 30, 32, 26)
        body_layout.setSpacing(14)

        # Header Branding
        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_icon = QLabel()
        logo_icon.setPixmap(get_pixmap("logo", color="#1665d8", size=26, stroke_width=2.3))
        heading = QLabel("LibriQ")
        heading.setObjectName("loginTitle")
        heading.setStyleSheet(
            "color: #0f172a; font-size: 20pt; font-weight: 800; letter-spacing: -0.4px;"
        )
        title_row.addWidget(logo_icon)
        title_row.addWidget(heading)
        body_layout.addLayout(title_row)

        subheading = QLabel("TQM Edition • Library Management System")
        subheading.setObjectName("loginSubtitle")
        subheading.setStyleSheet("color: #64748b; font-size: 9.5pt; font-weight: 500;")
        subheading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body_layout.addWidget(subheading)
        body_layout.addSpacing(4)

        # Status / Feedback Banner (Hidden by default)
        self.banner = QFrame()
        self.banner.setObjectName("loginBanner")
        self.banner.hide()
        banner_layout = QHBoxLayout(self.banner)
        banner_layout.setContentsMargins(10, 8, 10, 8)
        banner_layout.setSpacing(8)

        self.banner_icon = QLabel()
        self.banner_text = QLabel()
        self.banner_text.setWordWrap(True)
        self.banner_text.setStyleSheet("font-size: 9pt; font-weight: 500;")
        banner_layout.addWidget(self.banner_icon)
        banner_layout.addWidget(self.banner_text, 1)
        body_layout.addWidget(self.banner)

        # Username / Email Input Field
        user_group = QVBoxLayout()
        user_group.setSpacing(6)
        lbl_username = QLabel("USERNAME")
        lbl_username.setStyleSheet(
            "font-weight: 700; color: #475569; font-size: 8.5pt; letter-spacing: 0.4px;"
        )
        self.txt_username = QLineEdit()
        self.txt_username.setFixedHeight(40)
        self.txt_username.setPlaceholderText("e.g. admin or rahul_catalog")
        self.txt_username.setClearButtonEnabled(True)
        self.txt_username.textChanged.connect(self._on_input_changed)
        self.txt_username.returnPressed.connect(self._on_sign_in_clicked)
        user_group.addWidget(lbl_username)
        user_group.addWidget(self.txt_username)
        body_layout.addLayout(user_group)

        # Password Input Field with Show/Hide toggle
        pass_group = QVBoxLayout()
        pass_group.setSpacing(6)
        lbl_password = QLabel("PASSWORD")
        lbl_password.setStyleSheet(
            "font-weight: 700; color: #475569; font-size: 8.5pt; letter-spacing: 0.4px;"
        )

        pass_row = QHBoxLayout()
        pass_row.setSpacing(6)
        self.txt_password = QLineEdit()
        self.txt_password.setFixedHeight(40)
        self.txt_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_password.setPlaceholderText("Enter your password")
        self.txt_password.textChanged.connect(self._on_input_changed)
        self.txt_password.returnPressed.connect(self._on_sign_in_clicked)

        self.btn_toggle_pw = QPushButton()
        set_kind(self.btn_toggle_pw, "ghost")
        self.btn_toggle_pw.setToolTip("Show / Hide password")
        self.btn_toggle_pw.setFixedSize(38, 38)
        self.btn_toggle_pw.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pw_visible = False
        self._update_password_toggle_icon()
        self.btn_toggle_pw.clicked.connect(self._toggle_password_visibility)

        pass_row.addWidget(self.txt_password, 1)
        pass_row.addWidget(self.btn_toggle_pw)

        pass_group.addWidget(lbl_password)
        pass_group.addLayout(pass_row)
        body_layout.addLayout(pass_group)

        # Options Row: Remember Me & Forgot Password
        options_row = QHBoxLayout()
        self.chk_remember = QCheckBox("Remember username")
        self.chk_remember.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk_remember.setToolTip("Saves your username on this device for faster sign in")
        options_row.addWidget(self.chk_remember)
        options_row.addStretch()

        self.btn_forgot_pw = QPushButton("Forgot password?")
        set_kind(self.btn_forgot_pw, "link")
        self.btn_forgot_pw.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_forgot_pw.clicked.connect(self.forgot_password_requested.emit)
        options_row.addWidget(self.btn_forgot_pw)
        body_layout.addLayout(options_row)

        # Prominent Sign In Button (Blue button matching reference)
        body_layout.addSpacing(2)
        self.btn_sign_in = QPushButton("Sign In to Portal")
        self.btn_sign_in.setObjectName("btnSignIn")
        self.btn_sign_in.setFixedHeight(44)
        self.btn_sign_in.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_sign_in.setStyleSheet(
            "QPushButton#btnSignIn {"
            "  background-color: #1665d8;"
            "  color: #ffffff;"
            "  border: none;"
            "  border-radius: 8px;"
            "  font-size: 10.5pt;"
            "  font-weight: 700;"
            "  padding: 10px 16px;"
            "}"
            "QPushButton#btnSignIn:hover {"
            "  background-color: #1558c0;"
            "}"
            "QPushButton#btnSignIn:pressed {"
            "  background-color: #1048a1;"
            "}"
            "QPushButton#btnSignIn:disabled {"
            "  background-color: #cbd5e1;"
            "  color: #64748b;"
            "}"
        )
        self.btn_sign_in.clicked.connect(self._on_sign_in_clicked)
        body_layout.addWidget(self.btn_sign_in)

        # Register / Student Sign Up Note
        footer_row = QHBoxLayout()
        footer_row.setSpacing(4)
        footer_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_notice = QLabel("Need an account?")
        lbl_notice.setStyleSheet("color: #64748b; font-size: 9pt;")
        self.btn_register = QPushButton("Create Account")
        set_kind(self.btn_register, "link")
        self.btn_register.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_register.clicked.connect(self.register_requested.emit)
        footer_row.addWidget(lbl_notice)
        footer_row.addWidget(self.btn_register)
        body_layout.addLayout(footer_row)

        # --- Divider & 9 SRS Stakeholder Presets (1-Click Login) ---
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setFixedHeight(1)
        divider.setStyleSheet("background-color: #e2e8f0; border: none;")
        body_layout.addWidget(divider)

        preset_count = len(settings.STAKEHOLDER_PRESETS)
        self.preset_hdr = QLabel(f"ALL {preset_count} SRS STAKEHOLDER PRESETS (1-CLICK LOGIN):")
        self.preset_hdr.setStyleSheet(
            "color: #64748b; font-size: 8pt; font-weight: 700; letter-spacing: 0.4px;"
        )
        body_layout.addWidget(self.preset_hdr)

        self.preset_grid = QGridLayout()
        self.preset_grid.setHorizontalSpacing(8)
        self.preset_grid.setVerticalSpacing(8)

        for idx, preset in enumerate(settings.STAKEHOLDER_PRESETS):
            btn = QPushButton(preset["label"])
            btn.setObjectName(f"presetBtn_{preset['key']}")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(34)
            btn.setIcon(get_icon(preset["icon"], color=preset["fg"], size=14, stroke_width=2.1))
            btn.setToolTip(
                f"Role: {preset['role']}\n"
                f"Username: {preset['username']}\n"
                f"Click for instant 1-click sign in"
            )
            btn.setStyleSheet(
                f"QPushButton#presetBtn_{preset['key']} {{"
                f"  background-color: {preset['bg']};"
                f"  color: {preset['fg']};"
                f"  border: 1px solid {preset['border']};"
                f"  border-radius: 7px;"
                f"  font-size: 8.2pt;"
                f"  font-weight: 700;"
                f"  padding: 5px 8px;"
                f"}}"
                f"QPushButton#presetBtn_{preset['key']}:hover {{"
                f"  background-color: {preset['hover_bg']};"
                f"  border-color: {preset['fg']};"
                f"}}"
                f"QPushButton#presetBtn_{preset['key']}:pressed {{"
                f"  background-color: {preset['border']};"
                f"}}"
            )
            btn.clicked.connect(lambda _checked=False, p=preset: self._apply_stakeholder_preset(p))
            self.preset_buttons[preset["key"]] = btn
            if idx == preset_count - 1 and preset_count % 2 == 1:
                self.preset_grid.addWidget(btn, idx // 2, 0, 1, 2)
            else:
                self.preset_grid.addWidget(btn, idx // 2, idx % 2)

        body_layout.addLayout(self.preset_grid)

        card_layout.addWidget(body)
        outer_layout.addWidget(card)
        scroll_area.setWidget(scroll_content)
        root_layout.addWidget(scroll_area)

    def _update_password_toggle_icon(self) -> None:
        icon_name = "eye_off" if self._pw_visible else "eye"
        self.btn_toggle_pw.setIcon(get_icon(icon_name, color="#64748b", size=18))

    def _toggle_password_visibility(self) -> None:
        self._pw_visible = not self._pw_visible
        if self._pw_visible:
            self.txt_password.setEchoMode(QLineEdit.EchoMode.Normal)
        else:
            self.txt_password.setEchoMode(QLineEdit.EchoMode.Password)
        self._update_password_toggle_icon()
        self.txt_password.setFocus()

    def _on_input_changed(self) -> None:
        # Clear inline error styling and error banner when user starts typing again
        set_state(self.txt_username, "")
        set_state(self.txt_password, "")
        self.clear_message()

    def _on_sign_in_clicked(self) -> None:
        username = self.txt_username.text().strip()
        password = self.txt_password.text()

        # Immediate poka-yoke validation for empty fields
        if not username:
            set_state(self.txt_username, "bad")
            self.show_error("Please enter your username or email address.")
            self.txt_username.setFocus()
            return

        if not password:
            set_state(self.txt_password, "bad")
            self.show_error("Please enter your password.")
            self.txt_password.setFocus()
            return

        remember = self.chk_remember.isChecked()
        self.login_requested.emit(username, password, remember)

    def show_error(self, message: str) -> None:
        """Display an inline error alert banner."""
        self.banner.setProperty("severity", "error")
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        self.banner_icon.setPixmap(get_pixmap("alert", color="#dc2626", size=18))
        self.banner_text.setStyleSheet("color: #b91c1c; font-size: 9pt; font-weight: 500;")
        self.banner_text.setText(message)
        self.banner.show()

    def show_info(self, message: str) -> None:
        """Display an inline informational alert banner."""
        self.banner.setProperty("severity", "info")
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        self.banner_icon.setPixmap(get_pixmap("check", color="#0d9488", size=18))
        self.banner_text.setStyleSheet("color: #0f766e; font-size: 9pt; font-weight: 500;")
        self.banner_text.setText(message)
        self.banner.show()

    def clear_message(self) -> None:
        self.banner.hide()

    def _apply_stakeholder_preset(self, preset: dict) -> None:
        """Populate stakeholder preset credentials and trigger 1-click sign-in."""
        self.clear_message()
        set_state(self.txt_username, "")
        set_state(self.txt_password, "")
        self.txt_username.setText(preset["username"])
        self.txt_password.setText(preset["default_password"])
        self._on_sign_in_clicked()

    def set_loading(self, is_loading: bool) -> None:
        """Toggle UI controls during async or database authentication checks."""
        self.btn_sign_in.setEnabled(not is_loading)
        self.txt_username.setEnabled(not is_loading)
        self.txt_password.setEnabled(not is_loading)
        self.btn_toggle_pw.setEnabled(not is_loading)
        self.chk_remember.setEnabled(not is_loading)
        for btn in self.preset_buttons.values():
            btn.setEnabled(not is_loading)
        if is_loading:
            self.btn_sign_in.setText("Signing in...")
        else:
            self.btn_sign_in.setText("Sign In to Portal")

    def get_username(self) -> str:
        return self.txt_username.text().strip()

    def set_username(self, username: str) -> None:
        self.txt_username.setText(username)
        if username:
            self.chk_remember.setChecked(True)
            self.txt_password.setFocus()
