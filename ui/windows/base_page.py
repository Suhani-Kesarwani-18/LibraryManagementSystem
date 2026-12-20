"""Common parent of every screen: modern title header, responsive scrolling and refresh hook."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QScrollArea, QVBoxLayout, QWidget


class BasePage(QWidget):
    data_changed = Signal()      # emitted after a change so other screens can refresh

    def __init__(self, title: str, hint: str = "", scrollable: bool = True):
        super().__init__()
        self.setObjectName("page")
        self.scrollable = scrollable

        if scrollable:
            outer_layout = QVBoxLayout(self)
            outer_layout.setContentsMargins(0, 0, 0, 0)
            outer_layout.setSpacing(0)

            self.scroll_area = QScrollArea()
            self.scroll_area.setObjectName("pageScroll")
            self.scroll_area.setWidgetResizable(True)
            self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
            self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

            self.scroll_content = QWidget()
            self.scroll_content.setObjectName("page")
            self.root = QVBoxLayout(self.scroll_content)
            self.root.setContentsMargins(24, 20, 24, 20)
            self.root.setSpacing(14)

            self.scroll_area.setWidget(self.scroll_content)
            outer_layout.addWidget(self.scroll_area)
        else:
            self.root = QVBoxLayout(self)
            self.root.setContentsMargins(24, 20, 24, 20)
            self.root.setSpacing(14)

        # Header section
        header_widget = QWidget()
        header_layout = QVBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 4)
        header_layout.setSpacing(4)

        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        header_layout.addWidget(heading)

        if hint:
            label = QLabel(hint)
            label.setObjectName("pageSubtitle")
            label.setWordWrap(True)
            header_layout.addWidget(label)

        self.root.addWidget(header_widget)

    def refresh(self) -> None:
        """Reload data from the database (overridden by each screen)."""
        pass
