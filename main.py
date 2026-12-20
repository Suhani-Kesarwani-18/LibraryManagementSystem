"""Entry point:  python main.py"""
from __future__ import annotations

import logging
import sys

from config.logging_config import setup_logging


def main() -> int:
    setup_logging()
    log = logging.getLogger("main")
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
    except ImportError:
        print("PySide6 is not installed. Activate the virtual environment and run: pip install -r requirements.txt")
        return 1

    from PySide6.QtCore import QSettings
    from config import settings
    from services.container import AppContext
    from ui.dialogs.register_dialog import RegisterDialog
    from ui.dialogs.reset_password_dialog import ResetPasswordDialog
    from ui.styles import APP_STYLESHEET, set_state
    from ui.windows.login_window import LoginWindow
    from ui.windows.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setStyleSheet(APP_STYLESHEET)
    try:
        ctx = AppContext()                      # opens (or creates) data/library.db
        ctx.auth.ensure_stakeholder_presets()   # ensures all SRS stakeholder presets exist
        ctx.auth.ensure_catalog_manager()       # ensures Catalog Manager account exists
    except Exception as exc:
        log.exception("Database could not be opened")
        QMessageBox.critical(None, settings.APP_NAME, f"The database could not be opened:\n{exc}")
        return 1

    settings_store = QSettings("LibriQ", "LibriQ-LMS")
    login_window = LoginWindow()
    saved_user = settings_store.value("remembered_username", "", type=str)
    if saved_user:
        login_window.set_username(saved_user)

    main_window: MainWindow | None = None
    authenticated_user: object | None = None

    def on_login_attempt(username: str, password: str, remember: bool) -> None:
        nonlocal main_window, authenticated_user
        login_window.set_loading(True)
        login_window.clear_message()
        app.processEvents()

        try:
            user = ctx.auth.authenticate(username, password)
        except Exception as exc:
            log.exception("Authentication error")
            login_window.set_loading(False)
            login_window.show_error("An error occurred during authentication. Please try again.")
            return

        login_window.set_loading(False)

        if user is None:
            login_window.txt_password.clear()
            reason = ctx.auth.last_failure_reason
            if reason == "USER_NOT_FOUND":
                set_state(login_window.txt_username, "bad")
                login_window.txt_username.setFocus()
                login_window.show_error(
                    f"Account '{username}' not found. Please check spelling or click 'Create Account' to sign up."
                )
            elif reason == "USER_INACTIVE":
                set_state(login_window.txt_username, "bad")
                login_window.show_error("This account has been deactivated. Please contact your administrator.")
            else:
                set_state(login_window.txt_password, "bad")
                login_window.txt_password.setFocus()
                login_window.show_error("Incorrect password. Please try again or use 'Forgot password?'.")
            return

        if remember:
            settings_store.setValue("remembered_username", user.username)
        else:
            settings_store.remove("remembered_username")

        authenticated_user = user
        ctx.set_current_session(authenticated_user)
        login_window.hide()
        main_window = MainWindow(ctx, current_user=authenticated_user)
        main_window.logout_requested.connect(on_logout)
        main_window.show()

    def on_back_to_login() -> None:
        nonlocal main_window, authenticated_user
        authenticated_user = None
        ctx.set_current_session(None)
        if main_window:
            main_window.close()
            main_window = None
        login_window.txt_password.clear()
        login_window.clear_message()
        saved = settings_store.value("remembered_username", "", type=str)
        if saved:
            login_window.set_username(saved)
        login_window.show()

    def on_logout() -> None:
        on_back_to_login()

    def on_forgot_password() -> None:
        current_input = login_window.get_username()
        dialog = ResetPasswordDialog(login_window, ctx.auth, prefill_identifier=current_input)
        if dialog.exec():
            login_window.set_username(dialog.reset_identifier)
            login_window.txt_password.clear()
            login_window.txt_password.setFocus()
            login_window.show_info("Password updated successfully! Please sign in with your new password.")

    def on_register_requested() -> None:
        current_input = login_window.get_username()
        dialog = RegisterDialog(login_window, ctx.auth, prefill_identifier=current_input)
        if dialog.exec():
            login_window.set_username(dialog.created_username)
            login_window.txt_password.clear()
            login_window.txt_password.setFocus()
            login_window.show_info(
                f"Student account '{dialog.created_username}' created successfully! Please sign in with your password."
            )

    login_window.login_requested.connect(on_login_attempt)
    login_window.forgot_password_requested.connect(on_forgot_password)
    login_window.register_requested.connect(on_register_requested)

    login_window.show()
    code = app.exec()
    ctx.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
