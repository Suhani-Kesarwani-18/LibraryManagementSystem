"""Help screen: FAQ, TQM principles, accuracy features and quick guide."""
from __future__ import annotations

from PySide6.QtWidgets import QPushButton, QTabWidget, QTextBrowser

from ui.dialogs.about_dialog import show_about
from ui.help_content import FAQ_HTML, FEATURES_HTML, GUIDE_HTML, TQM_HTML
from ui.icons import get_icon
from ui.styles import set_kind
from ui.windows.base_page import BasePage


class HelpWindow(BasePage):
    def __init__(self):
        super().__init__(
            "Help & System Guidance",
            "Operating manual, Total Quality Management principles, and data-accuracy architecture details.",
            scrollable=False
        )
        tabs = QTabWidget()

        sections = [
            ("Quick Start", GUIDE_HTML, "badge_tqm"),
            ("FAQ", FAQ_HTML, "help"),
            ("TQM Principles", TQM_HTML, "quality"),
            ("Accuracy Features", FEATURES_HTML, "check"),
        ]

        for title, html, icon_key in sections:
            browser = QTextBrowser()
            browser.setHtml(html)
            browser.setOpenExternalLinks(True)
            tabs.addTab(browser, get_icon(icon_key, color="#0d9488", size=15), title)

        self.root.addWidget(tabs, 1)

        about = QPushButton("About LibriQ Management System")
        set_kind(about, "secondary")
        about.setIcon(get_icon("info", color="#1e293b", size=16))
        about.clicked.connect(lambda: show_about(self))
        self.root.addWidget(about)
