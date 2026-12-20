"""Input-masked and live-validated input controls.

Masks only STOP obvious typing mistakes. The real validation still happens in the
validators package before anything is saved.
"""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, QRegularExpression
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import QDateEdit, QLineEdit

from ui.styles import set_state
from validators.errors import FieldError
from validators.isbn import canonicalize_isbn


class IsbnLineEdit(QLineEdit):
    """Accepts only digits, 'X', spaces and hyphens, and shows green/red as you type."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setValidator(QRegularExpressionValidator(QRegularExpression(r"[0-9Xx\- ]{0,17}"), self))
        self.setPlaceholderText("ISBN-10 or ISBN-13 (optional)")
        self.setMaxLength(17)
        self.textChanged.connect(self._check)

    def _check(self, text: str) -> None:
        if not text.strip():
            set_state(self, "")
            self.setToolTip("")
            return
        try:
            canonical = canonicalize_isbn(text)
            set_state(self, "good")
            self.setToolTip(f"Valid ISBN. Stored as ISBN-13: {canonical}")
        except FieldError as exc:
            set_state(self, "bad")
            self.setToolTip(str(exc))


class PhoneLineEdit(QLineEdit):
    """Masked input for Indian 10-digit mobile number with live prefix validation."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setInputMask("0000000000;_")
        self.setPlaceholderText("10-digit mobile")
        self.setToolTip("10-digit mobile number (must start with 6, 7, 8 or 9)")
        self.textChanged.connect(self._check)

    def _check(self, text: str) -> None:
        clean = text.replace("_", "").strip()
        if not clean:
            set_state(self, "")
            self.setToolTip("10-digit mobile number (must start with 6, 7, 8 or 9)")
            return
        if len(clean) > 0 and clean[0] not in "6789":
            set_state(self, "bad")
            self.setToolTip("Invalid mobile number: must start with 6, 7, 8, or 9.")
        elif len(clean) == 10:
            set_state(self, "good")
            self.setToolTip("Valid 10-digit Indian mobile number.")
        else:
            set_state(self, "bad")
            self.setToolTip(f"Incomplete mobile number: {len(clean)}/10 digits entered.")


class EmailLineEdit(QLineEdit):
    """Email input with live format validation according to standard email regex."""

    def __init__(self, placeholder: str = "name@example.com", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setMaxLength(254)
        self.textChanged.connect(self._check)

    def _check(self, text: str) -> None:
        clean = text.strip()
        if not clean:
            set_state(self, "")
            self.setToolTip("")
            return
        from validators.rules import _EMAIL_RE
        if ".." in clean or not _EMAIL_RE.match(clean.lower()):
            set_state(self, "bad")
            self.setToolTip("Invalid email format. Expected: username@domain.com")
        else:
            set_state(self, "good")
            self.setToolTip("Valid email format.")


def make_phone_edit() -> PhoneLineEdit:
    """Mask: exactly 10 digits starting with 6, 7, 8 or 9 with live validation."""
    return PhoneLineEdit()


def make_email_edit(placeholder: str = "name@example.com") -> EmailLineEdit:
    """Email line edit with live syntax validation."""
    return EmailLineEdit(placeholder=placeholder)



def make_member_code_edit() -> QLineEdit:
    """Mask: MEM- followed by 5 digits."""
    edit = QLineEdit()
    edit.setInputMask("MEM-00000;_")
    edit.setToolTip("Member ID format: MEM-00001")
    return edit


def make_year_edit() -> QLineEdit:
    """Mask: 4 digits (optional field)."""
    edit = QLineEdit()
    edit.setInputMask("0000;_")
    edit.setToolTip("Four-digit publication year, e.g. 2019 (optional)")
    return edit


def make_date_edit(initial: date | None = None, maximum_today: bool = False) -> QDateEdit:
    """Calendar-popup date control: dates always have the same dd-MMM-yyyy format."""
    edit = QDateEdit()
    edit.setCalendarPopup(True)
    edit.setDisplayFormat("dd-MMM-yyyy")
    day = initial or date.today()
    edit.setDate(QDate(day.year, day.month, day.day))
    if maximum_today:
        today = date.today()
        edit.setMaximumDate(QDate(today.year, today.month, today.day))
    return edit


def qdate_to_date(value: QDate) -> date:
    return date(value.year(), value.month(), value.day())
