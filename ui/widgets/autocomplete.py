"""A line edit that suggests values taken from the database while the user types.

The ``provider`` is any function that takes the typed text and returns a list of
strings (for example ``SearchService.suggest_titles``). Choosing a suggestion helps the
user pick an EXISTING record instead of typing a slightly different (duplicate) one.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QStringListModel, Qt
from PySide6.QtWidgets import QCompleter, QLineEdit


class AutoCompleteLineEdit(QLineEdit):
    def __init__(self, provider: Callable[[str], list[str]], min_chars: int = 2, placeholder: str = "", parent=None):
        super().__init__(parent)
        self._provider = provider
        self._min_chars = min_chars
        self._model = QStringListModel(self)
        self._completer = QCompleter(self._model, self)
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self._completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.setCompleter(self._completer)
        if placeholder:
            self.setPlaceholderText(placeholder)
        self.textEdited.connect(self._refresh)

    def _refresh(self, text: str) -> None:
        if len(text.strip()) < self._min_chars:
            self._model.setStringList([])
            return
        try:
            self._model.setStringList(self._provider(text))
        except Exception:      # suggestions are a convenience and must never crash the form
            self._model.setStringList([])

    def on_suggestion_chosen(self, callback: Callable[[str], None]) -> None:
        """Call ``callback(text)`` when the user picks an item from the suggestion list."""
        self._completer.activated[str].connect(callback)
