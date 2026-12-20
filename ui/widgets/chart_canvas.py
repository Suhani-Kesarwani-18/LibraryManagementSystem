"""Embeds a Matplotlib Figure inside a Qt widget and lets us swap the figure later."""
from __future__ import annotations

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtWidgets import QScrollArea, QVBoxLayout, QWidget


class ChartCanvas(QWidget):
    def __init__(self, parent=None, min_height: int = 240):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._canvas: FigureCanvasQTAgg | None = None
        self.setMinimumHeight(min_height)

    def wheelEvent(self, event):
        curr = self.parent()
        while curr:
            if isinstance(curr, QScrollArea):
                curr.wheelEvent(event)
                return
            curr = curr.parent()
        event.ignore()

    def show_figure(self, figure: Figure) -> None:
        if self._canvas is not None:
            self._layout.removeWidget(self._canvas)
            self._canvas.setParent(None)
            self._canvas.deleteLater()
        self._canvas = FigureCanvasQTAgg(figure)
        self._canvas.wheelEvent = self.wheelEvent
        self._layout.addWidget(self._canvas)
        self._canvas.draw_idle()
