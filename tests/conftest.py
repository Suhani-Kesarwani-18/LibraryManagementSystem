"""Shared fixtures: every test gets a brand-new SQLite database in a temporary folder."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from services.container import AppContext


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def no_modal_dialogs(monkeypatch):
    """Auto-answer all QMessageBox and QInputDialog calls so tests never block in headless mode."""
    from PySide6.QtWidgets import QInputDialog, QMessageBox
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **kw: QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **kw: QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **kw: QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **kw: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **kw: ("Automated Test Reason", True))


@pytest.fixture()
def ctx(tmp_path):
    context = AppContext(tmp_path / "test_library.db")
    yield context
    context.close()


@pytest.fixture()
def book(ctx):
    """BK-00001 'Clean Code' with two copies: BK-00001-C01 and BK-00001-C02."""
    return ctx.books.add_book("Clean Code", "Robert C. Martin", "Computer Science", copies=2, isbn="9780132350884")


@pytest.fixture()
def member(ctx):
    return ctx.members.register_member("MEM-00001", "Asha Rawat", "asha@example.com", "9876543210", "Student")
