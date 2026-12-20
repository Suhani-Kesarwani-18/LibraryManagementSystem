"""Professional stat card widget with icon, metric value and caption."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from ui.icons import get_pixmap

_THEMES = {
    "Book titles": {"icon": "books", "accent": "#0f172a", "bg": "#f8fafc"},
    "Physical copies": {"icon": "copies", "accent": "#1e293b", "bg": "#f8fafc"},
    "Available copies": {"icon": "check", "accent": "#059669", "bg": "#f0fdf4"},
    "Issued copies": {"icon": "book_issue", "accent": "#d97706", "bg": "#fffbeb"},
    "Members": {"icon": "members", "accent": "#0284c7", "bg": "#f0f9ff"},
    "Overdue loans": {"icon": "alert", "accent": "#dc2626", "bg": "#fef2f2"},
    "Records checked": {"icon": "quality", "accent": "#0f172a", "bg": "#f8fafc"},
    "Data quality pass rate": {"icon": "badge_tqm", "accent": "#0d9488", "bg": "#f0fdfa"},
    "Records passed": {"icon": "check", "accent": "#059669", "bg": "#f0fdf4"},
    "Existing issues": {"icon": "alert", "accent": "#dc2626", "bg": "#fef2f2"},
    "Pass rate": {"icon": "badge_tqm", "accent": "#0d9488", "bg": "#f0fdfa"},
    "Duplicates prevented": {"icon": "quality", "accent": "#0d9488", "bg": "#f0fdfa"},
    "Validation failures": {"icon": "clear", "accent": "#d97706", "bg": "#fffbeb"},
    "Invalid operations": {"icon": "alert", "accent": "#d97706", "bg": "#fffbeb"},
    "Integrity violations": {"icon": "alert", "accent": "#dc2626", "bg": "#fef2f2"},
    "Pending reservations": {"icon": "circulation", "accent": "#6366f1", "bg": "#eef2ff"},
    "Outstanding fines": {"icon": "alert", "accent": "#dc2626", "bg": "#fef2f2"},
    "Collected fines": {"icon": "check", "accent": "#059669", "bg": "#f0fdf4"},
    "Today's issues": {"icon": "book_issue", "accent": "#0d9488", "bg": "#f0fdfa"},
    "Today's returns": {"icon": "book_return", "accent": "#0284c7", "bg": "#f0f9ff"},
    "Active borrowings": {"icon": "books", "accent": "#d97706", "bg": "#fffbeb"},
    "Active members": {"icon": "members", "accent": "#0284c7", "bg": "#f0f9ff"},
    "Books available": {"icon": "check", "accent": "#059669", "bg": "#f0fdf4"},
    "Total collection": {"icon": "books", "accent": "#0f172a", "bg": "#f8fafc"},
    "Total Books": {"icon": "books", "accent": "#0f172a", "bg": "#f8fafc"},
    "Total Book Titles": {"icon": "books", "accent": "#0f172a", "bg": "#f8fafc"},
    "Total Book Copies": {"icon": "copies", "accent": "#1e293b", "bg": "#f8fafc"},
    "Issued Books": {"icon": "book_issue", "accent": "#d97706", "bg": "#fffbeb"},
    "Books Received": {"icon": "package", "accent": "#0d9488", "bg": "#f0fdfa"},
    "Pending Returns": {"icon": "book_return", "accent": "#0284c7", "bg": "#f0f9ff"},
    "Records Requiring Verification": {"icon": "quality", "accent": "#dc2626", "bg": "#fef2f2"},
    "Available Books": {"icon": "check", "accent": "#059669", "bg": "#f0fdf4"},
    "Currently Issued Books": {"icon": "book_issue", "accent": "#d97706", "bg": "#fffbeb"},
    "Today's Issued Books": {"icon": "book_issue", "accent": "#0d9488", "bg": "#f0fdfa"},
    "Today's Returned Books": {"icon": "book_return", "accent": "#0284c7", "bg": "#f0f9ff"},
    "Overdue Books": {"icon": "alert", "accent": "#dc2626", "bg": "#fef2f2"},
    "Pending Fine Records": {"icon": "alert", "accent": "#e11d48", "bg": "#fff1f2"},
    "Monthly issues": {"icon": "book_issue", "accent": "#0d9488", "bg": "#f0fdfa"},
    "Monthly returns": {"icon": "book_return", "accent": "#0284c7", "bg": "#f0f9ff"},
    "Overdue rate": {"icon": "alert", "accent": "#dc2626", "bg": "#fef2f2"},
    "Utilization rate": {"icon": "trend", "accent": "#7c3aed", "bg": "#f5f3ff"},
    "Application status": {"icon": "server", "accent": "#059669", "bg": "#f0fdf4"},
    "Database status": {"icon": "database", "accent": "#0d9488", "bg": "#f0fdfa"},
    "Last backup": {"icon": "snapshot", "accent": "#0284c7", "bg": "#f0f9ff"},
    "Application errors": {"icon": "alert", "accent": "#dc2626", "bg": "#fef2f2"},
    "System activity": {"icon": "reports", "accent": "#0f172a", "bg": "#f8fafc"},
    "Security alerts": {"icon": "shield", "accent": "#d97706", "bg": "#fffbeb"},
    "App version": {"icon": "info", "accent": "#475569", "bg": "#f8fafc"},
    "Database health": {"icon": "database", "accent": "#059669", "bg": "#f0fdf4"},
    "Total records": {"icon": "copies", "accent": "#0f172a", "bg": "#f8fafc"},
    "Database file size": {"icon": "package", "accent": "#0284c7", "bg": "#f0f9ff"},
    "Foreign key violations": {"icon": "alert", "accent": "#059669", "bg": "#f0fdf4"},
    "Backup archives": {"icon": "snapshot", "accent": "#0d9488", "bg": "#f0fdfa"},
}


class StatCard(QFrame):
    def __init__(self, title: str, value: str = "-", parent=None, icon_name: str | None = None,
                 accent: str | None = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setFrameShape(QFrame.Shape.StyledPanel)

        theme = _THEMES.get(title, {"icon": "info", "accent": "#0d9488", "bg": "#f8fafc"})
        icon_key = icon_name or theme["icon"]
        accent_color = accent or theme["accent"]

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)

        self._title = QLabel(title)
        self._title.setObjectName("cardTitle")
        self._title.setWordWrap(True)

        self._icon_label = QLabel()
        self._icon_label.setFixedSize(28, 28)
        self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_label.setStyleSheet(
            f"background-color: {theme['bg']}; border: 1px solid {accent_color}33; border-radius: 6px;"
        )
        pix = get_pixmap(icon_key, color=accent_color, size=16, stroke_width=2.2)
        self._icon_label.setPixmap(pix)

        top_row.addWidget(self._title, 1)
        top_row.addWidget(self._icon_label, 0)
        layout.addLayout(top_row)

        self._value = QLabel(value)
        self._value.setObjectName("cardValue")
        self._value.setStyleSheet(f"color: {accent_color};")
        layout.addWidget(self._value)

    def set_value(self, value: object) -> None:
        self._value.setText(str(value))
