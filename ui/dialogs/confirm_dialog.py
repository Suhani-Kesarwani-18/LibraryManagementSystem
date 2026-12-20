"""Confirmation dialog used before every important operation."""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QWidget

from ui.styles import set_kind


def confirm(parent: QWidget, title: str, message: str, detail: str | None = None,
            yes_text: str = "Yes, continue", no_text: str = "Cancel", dangerous: bool = False) -> bool:
    """Return True only if the user explicitly agrees. 'Cancel' is the default button,
    so pressing Enter by accident never performs the action (Poka-Yoke)."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning if dangerous else QMessageBox.Icon.Question)
    box.setWindowTitle(title)
    box.setText(message)
    if detail:
        box.setInformativeText(detail)

    yes = box.addButton(yes_text, QMessageBox.ButtonRole.AcceptRole)
    no = box.addButton(no_text, QMessageBox.ButtonRole.RejectRole)

    if dangerous:
        set_kind(yes, "danger")
    else:
        set_kind(yes, "navy")
    set_kind(no, "secondary")

    box.setDefaultButton(no)
    box.setEscapeButton(no)
    box.exec()
    return box.clickedButton() is yes
