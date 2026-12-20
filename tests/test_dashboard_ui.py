"""Tests for Dashboard vertical scrolling and layout responsiveness."""
from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication

from ui.windows.main_window import MainWindow


def test_dashboard_vertical_scrolling(ctx):
    app = QApplication.instance() or QApplication([])
    win = MainWindow(ctx)
    win.resize(1000, 600)
    win.show()
    app.processEvents()

    dash = win.pages[0][1]
    scroll = dash.scroll_area
    vbar = scroll.verticalScrollBar()

    # The scroll area must be resizable and have a scrollable range
    assert scroll.widgetResizable() is True
    assert vbar.maximum() > 0

    # Test wheel event forwarding on chart
    init_val = vbar.value()
    ev = QWheelEvent(QPointF(50, 50), QPointF(50, 50), QPoint(0, 0), QPoint(0, -120),
                     Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    dash.category_chart.wheelEvent(ev)
    assert vbar.value() > init_val

    # Test full scroll to bottom
    vbar.setValue(vbar.maximum())
    app.processEvents()
    assert vbar.value() == vbar.maximum()
    win.close()
