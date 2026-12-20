"""Consistent message boxes and central exception handler for friendly error presentation."""
from __future__ import annotations

import logging

from PySide6.QtWidgets import QMessageBox, QWidget

from services.export_service import ExportError
from validators.errors import BusinessRuleError, DuplicateError, ValidationError

logger = logging.getLogger(__name__)


def show_info(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.information(parent, title, text)


def show_warning(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.warning(parent, title, text)


def show_error(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.critical(parent, title, text)


def show_validation_errors(parent: QWidget, error: ValidationError) -> None:
    lines = "\n".join(f"• {message}" for message in error.errors.values())
    QMessageBox.warning(
        parent,
        "Input Validation Notice (Poka-Yoke)",
        f"Please correct the following fields before saving:\n\n{lines}"
    )


def handle_exception(parent: QWidget, exc: Exception) -> None:
    """Show the right kind of message for any exception raised by a service."""
    if isinstance(exc, ValidationError):
        show_validation_errors(parent, exc)
    elif isinstance(exc, DuplicateError):
        show_warning(parent, "Duplicate Entry Prevented (Poka-Yoke)", str(exc))
    elif isinstance(exc, (BusinessRuleError, ExportError)):
        show_warning(parent, "Operation Not Allowed", str(exc))
    else:
        logger.exception("Unexpected error", exc_info=exc)
        show_error(
            parent,
            "Operation Notice",
            "Something went wrong while processing your request and no database records were changed.\n\n"
            f"Details: {exc}\n\nTechnical details have been recorded to logs/library.log."
        )
