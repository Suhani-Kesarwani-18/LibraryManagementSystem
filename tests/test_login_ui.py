"""Unit tests for the LoginWindow UI component and its interaction signals."""
from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QLineEdit

from ui.windows.login_window import LoginWindow
from ui.windows.main_window import MainWindow


@pytest.fixture()
def app():
    return QApplication.instance() or QApplication([])


def test_login_window_initialization(app):
    win = LoginWindow()
    assert "Sign In" in win.windowTitle()
    assert win.txt_username is not None
    assert win.txt_password is not None
    assert win.btn_toggle_pw is not None
    assert win.chk_remember is not None
    assert win.btn_sign_in is not None
    assert win.txt_password.echoMode() == QLineEdit.EchoMode.Password
    assert win.banner.isHidden()


def test_login_password_show_hide_toggle(app):
    win = LoginWindow()
    assert win.txt_password.echoMode() == QLineEdit.EchoMode.Password

    # Click toggle to reveal password
    win.btn_toggle_pw.click()
    assert win.txt_password.echoMode() == QLineEdit.EchoMode.Normal

    # Click toggle again to mask password
    win.btn_toggle_pw.click()
    assert win.txt_password.echoMode() == QLineEdit.EchoMode.Password


def test_login_empty_fields_validation(app):
    win = LoginWindow()
    received_signals = []
    win.login_requested.connect(lambda u, p, r: received_signals.append((u, p, r)))

    # Empty username and password
    win.btn_sign_in.click()
    assert len(received_signals) == 0
    assert not win.banner.isHidden()
    assert "username or email" in win.banner_text.text().lower()

    # Empty password
    win.txt_username.setText("admin")
    win.btn_sign_in.click()
    assert len(received_signals) == 0
    assert not win.banner.isHidden()
    assert "password" in win.banner_text.text().lower()


def test_login_valid_submission_signal(app):
    win = LoginWindow()
    received = []
    win.login_requested.connect(lambda u, p, r: received.append((u, p, r)))

    win.txt_username.setText("librarian@example.com")
    win.txt_password.setText("SecretPass123!")
    win.chk_remember.setChecked(True)

    win.btn_sign_in.click()
    assert len(received) == 1
    assert received[0] == ("librarian@example.com", "SecretPass123!", True)


def test_login_banner_states(app):
    win = LoginWindow()
    win.show_error("Invalid credentials")
    assert not win.banner.isHidden()
    assert win.banner_text.text() == "Invalid credentials"
    assert win.banner.property("severity") == "error"

    win.show_info("Check your inbox")
    assert not win.banner.isHidden()
    assert win.banner_text.text() == "Check your inbox"
    assert win.banner.property("severity") == "info"

    win.clear_message()
    assert win.banner.isHidden()


def test_login_loading_state(app):
    win = LoginWindow()
    win.set_loading(True)
    assert not win.btn_sign_in.isEnabled()
    assert not win.txt_username.isEnabled()
    assert not win.txt_password.isEnabled()
    assert "Signing in..." in win.btn_sign_in.text()

    win.set_loading(False)
    assert win.btn_sign_in.isEnabled()
    assert win.txt_username.isEnabled()
    assert win.txt_password.isEnabled()
    assert "Sign In" in win.btn_sign_in.text()


def test_main_window_logout_signal(ctx, app):
    main_win = MainWindow(ctx, current_user="Alice Librarian")
    assert main_win.current_user == "Alice Librarian"

    logout_fired = []
    main_win.logout_requested.connect(lambda: logout_fired.append(True))
    main_win.logout_requested.emit()
    assert len(logout_fired) == 1
    main_win.close()


def test_login_window_no_layout_parent_warning(app):
    from PySide6.QtCore import qInstallMessageHandler
    captured_warnings = []

    def msg_handler(mode, context, message):
        if "already has a parent" in message or "QLayout" in message:
            captured_warnings.append(message)

    old_handler = qInstallMessageHandler(msg_handler)
    try:
        win = LoginWindow()
        assert len(captured_warnings) == 0, f"Unexpected QLayout warnings: {captured_warnings}"
    finally:
        qInstallMessageHandler(old_handler)


def test_login_input_change_clears_error_banner_and_styling(app):
    win = LoginWindow()
    # Trigger an error
    win.show_error("Test error message")
    from ui.styles import set_state
    set_state(win.txt_username, "bad")
    set_state(win.txt_password, "bad")

    assert not win.banner.isHidden()
    assert win.txt_username.property("state") == "bad"
    assert win.txt_password.property("state") == "bad"

    # Typing into username clears error
    win.txt_username.setText("a")
    assert win.banner.isHidden()
    assert win.txt_username.property("state") == ""

    # Set error again, typing into password clears error
    win.show_error("Another error")
    set_state(win.txt_password, "bad")
    assert not win.banner.isHidden()

    win.txt_password.setText("p")
    assert win.banner.isHidden()
    assert win.txt_password.property("state") == ""


def test_complete_login_workflow(ctx, app):
    """End-to-end authentication workflow matching main.py logic."""
    from ui.styles import set_state
    win = LoginWindow()
    dashboard_opened = []

    def attempt_login(username: str, password: str, remember: bool = False):
        user = ctx.auth.authenticate(username, password)
        if user is None:
            win.txt_password.clear()
            set_state(win.txt_username, "bad")
            set_state(win.txt_password, "bad")
            win.show_error("Invalid username/email or password. Please try again.")
            return None
        # Success opens main window / dashboard
        main_win = MainWindow(ctx, current_user=f"{user.full_name} ({user.role})")
        dashboard_opened.append(main_win)
        return main_win

    # 1. Empty credentials rejected at UI level
    win.txt_username.setText("")
    win.txt_password.setText("")
    win.btn_sign_in.click()
    assert len(dashboard_opened) == 0
    assert not win.banner.isHidden()

    # 2. Unknown username rejected
    win.txt_username.setText("unknown_user@libriq.local")
    win.txt_password.setText("SomePassword123!")
    res = attempt_login("unknown_user@libriq.local", "SomePassword123!")
    assert res is None
    assert len(dashboard_opened) == 0
    assert not win.banner.isHidden()
    assert "Invalid username/email or password" in win.banner_text.text()

    # 3. Incorrect password rejected
    res = attempt_login("admin", "WrongPassword!")
    assert res is None
    assert len(dashboard_opened) == 0
    assert not win.banner.isHidden()

    # 4. Correct registered credentials accepted and opens dashboard
    res = attempt_login("admin", "Admin@123")
    assert res is not None
    assert len(dashboard_opened) == 1
    assert "Library Administrator (Admin)" == res.current_user
    dashboard_opened[0].close()


def test_register_dialog_validation_and_creation(ctx, app):
    from ui.dialogs.register_dialog import RegisterDialog

    dlg = RegisterDialog(None, ctx.auth, prefill_identifier="patron@libriq.local")
    assert dlg.txt_email.text() == "patron@libriq.local"
    assert dlg.txt_user.text() == "patron"

    # Empty validation
    dlg.btn_save.click()
    assert not dlg.banner.isHidden()

    # Fill valid data
    dlg.txt_name.setText("Patron User")
    dlg.txt_pw.setText("SecurePass123!")
    dlg.txt_cpw.setText("SecurePass123!")
    dlg._on_submit()

    assert dlg.created_username == "patron"

    # Verify new user can authenticate
    user = ctx.auth.authenticate("patron", "SecurePass123!")
    assert user is not None
    assert user.full_name == "Patron User"


def test_reset_password_dialog(ctx, app):
    from ui.dialogs.reset_password_dialog import ResetPasswordDialog

    dlg = ResetPasswordDialog(None, ctx.auth, prefill_identifier="admin")
    assert dlg.txt_id.text() == "admin"

    # Password mismatch
    dlg.txt_pw.setText("NewPassword123!")
    dlg.txt_cpw.setText("MismatchedPass!")
    dlg._on_submit()
    assert not dlg.banner.isHidden()

    # Valid reset
    dlg.txt_cpw.setText("NewPassword123!")
    dlg._on_submit()

    # Verify authentication with updated password
    assert ctx.auth.authenticate("admin", "NewPassword123!") is not None


