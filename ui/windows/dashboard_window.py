"""Dashboard: real statistics, charts, quick shortcuts, recent activity and quality indicators."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout, QWidget)

from analytics import charts
from analytics.quality_metrics import format_pass_rate
from services.container import AppContext
from ui.dialogs.message import handle_exception
from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind
from ui.widgets.chart_canvas import ChartCanvas
from ui.widgets.data_table import DataTable
from ui.widgets.stat_card import StatCard
from ui.windows.base_page import BasePage


class DashboardWindow(BasePage):
    def __init__(self, ctx: AppContext, current_user: str | None = None):
        self.ctx = ctx
        explicit_circulate = bool(getattr(ctx.audit, "explicit_circulate", False))
        role_lower = str(current_user or "").strip().lower()
        is_student = "student" in role_lower
        is_circulation = "circulation" in role_lower
        is_catalog = "catalog" in role_lower
        is_auditor = "auditor" in role_lower
        is_librarian = role_lower == "librarian"

        if is_student:
            title = "Student Dashboard"
            sub = "Welcome to LibriQ Student Portal. Explore library resources, book availability, and catalog records."
        elif is_circulation:
            title = "Circulation Desk Dashboard"
            sub = "Front-desk circulation operations: active borrowings, overdue tracking, fine collection, and patron holds."
        elif is_catalog:
            title = "Catalog & Quality Dashboard"
            sub = "Bibliographic cataloging, physical inventory tracking, and Total Quality Management (TQM) audits."
        elif is_auditor:
            title = "TQM Quality Audit Dashboard"
            sub = "Monitor Deming PDCA quality metrics, Poka-Yoke defect prevention events, and historical audit baselines."
        elif is_librarian:
            title = "Librarian Operations Dashboard"
            sub = "Oversee daily book circulation, member records, catalog inventory, and institutional reports."
        else:
            title = "Dashboard"
            sub = "Welcome to LibriQ. System operating normally with real-time library metrics and quality tracking."

        super().__init__(title, sub, scrollable=True)
        self.ctx = ctx
        self.is_student = is_student
        self.is_librarian = is_librarian
        self.role_lower = role_lower

        # Summary Cards (Role-specific live metrics calculated from SQLite)
        if is_librarian:
            names = [
                "Today's issues", "Today's returns", "Active borrowings", "Overdue loans",
                "Pending reservations", "Active members", "Books available", "Outstanding fines",
            ]
        else:
            names = [
                "Book titles", "Physical copies", "Available copies", "Issued copies",
                "Members", "Total users", "Overdue loans", "Pending reservations",
                "Outstanding fines", "Collected fines", "Records checked", "Data quality pass rate",
                "Active members",
            ]
        self.cards = {n: StatCard(n) for n in names}
        grid = QGridLayout()
        grid.setSpacing(12)
        for i, card in enumerate(self.cards.values()):
            grid.addWidget(card, i // 4, i % 4)
        self.root.addLayout(grid)

        # Quick Action Shortcuts (Role-adaptive)
        shortcuts_frame = QFrame()
        shortcuts_frame.setObjectName("card")
        shortcuts_layout = QHBoxLayout(shortcuts_frame)
        shortcuts_layout.setContentsMargins(14, 10, 14, 10)
        shortcuts_layout.setSpacing(10)

        lbl = QLabel("Quick Shortcuts:")
        lbl.setStyleSheet("font-weight: 600; color: #475569; font-size: 9.5pt;")
        shortcuts_layout.addWidget(lbl)

        if is_student:
            btn_search = QPushButton("Search Catalog")
            btn_search.setIcon(get_icon("search", color="#ffffff", size=16))
            btn_search.clicked.connect(lambda: self._navigate_to("Search"))
            shortcuts_layout.addWidget(btn_search)

            btn_help = QPushButton("Library Guide & Rules")
            set_kind(btn_help, "secondary")
            btn_help.setIcon(get_icon("help", color="#1e293b", size=16))
            btn_help.clicked.connect(lambda: self._navigate_to("Help"))
            shortcuts_layout.addWidget(btn_help)
        elif is_circulation:
            if explicit_circulate:
                btn_issue = QPushButton("Issue / Return Book")
                btn_issue.setIcon(get_icon("circulation", color="#ffffff", size=16))
                btn_issue.clicked.connect(lambda: self._navigate_to("Issue / Return"))
                shortcuts_layout.addWidget(btn_issue)

            btn_reg_member = QPushButton("Register Member")
            set_kind(btn_reg_member, "secondary")
            btn_reg_member.setIcon(get_icon("members", color="#1e293b", size=16))
            btn_reg_member.clicked.connect(lambda: self._navigate_to("Members"))
            shortcuts_layout.addWidget(btn_reg_member)

            btn_search = QPushButton("Search Catalog")
            set_kind(btn_search, "secondary")
            btn_search.setIcon(get_icon("search", color="#1e293b", size=16))
            btn_search.clicked.connect(lambda: self._navigate_to("Search"))
            shortcuts_layout.addWidget(btn_search)
        elif is_catalog:
            btn_add_book = QPushButton("Manage Books")
            btn_add_book.setIcon(get_icon("books", color="#ffffff", size=16))
            btn_add_book.clicked.connect(lambda: self._navigate_to("Books"))
            shortcuts_layout.addWidget(btn_add_book)

            btn_quality = QPushButton("Quality Audit")
            set_kind(btn_quality, "secondary")
            btn_quality.setIcon(get_icon("quality", color="#1e293b", size=16))
            btn_quality.clicked.connect(lambda: self._navigate_to("Data Quality"))
            shortcuts_layout.addWidget(btn_quality)

            btn_settings = QPushButton("System Settings")
            set_kind(btn_settings, "secondary")
            btn_settings.setIcon(get_icon("settings", color="#1e293b", size=16))
            btn_settings.clicked.connect(lambda: getattr(self.window(), "open_settings_dialog", lambda: None)())
            shortcuts_layout.addWidget(btn_settings)

            btn_backup = QPushButton("Backup & Restore")
            set_kind(btn_backup, "secondary")
            btn_backup.setIcon(get_icon("database", color="#1e293b", size=16))
            btn_backup.clicked.connect(lambda: getattr(self.window(), "open_backup_dialog", lambda: None)())
            shortcuts_layout.addWidget(btn_backup)

            btn_reports = QPushButton("View Reports")
            set_kind(btn_reports, "secondary")
            btn_reports.setIcon(get_icon("reports", color="#1e293b", size=16))
            btn_reports.clicked.connect(lambda: self._navigate_to("Reports"))
            shortcuts_layout.addWidget(btn_reports)
        elif is_auditor:
            btn_quality = QPushButton("Run Quality Audit")
            btn_quality.setIcon(get_icon("quality", color="#ffffff", size=16))
            btn_quality.clicked.connect(lambda: self._navigate_to("Data Quality"))
            shortcuts_layout.addWidget(btn_quality)

            btn_reports = QPushButton("Quality Reports")
            set_kind(btn_reports, "secondary")
            btn_reports.setIcon(get_icon("reports", color="#1e293b", size=16))
            btn_reports.clicked.connect(lambda: self._navigate_to("Reports"))
            shortcuts_layout.addWidget(btn_reports)

            btn_search = QPushButton("Inspect Records")
            set_kind(btn_search, "secondary")
            btn_search.setIcon(get_icon("search", color="#1e293b", size=16))
            btn_search.clicked.connect(lambda: self._navigate_to("Search"))
            shortcuts_layout.addWidget(btn_search)
        elif is_librarian:
            btn_issue = QPushButton("Issue Book")
            btn_issue.setIcon(get_icon("book_issue", color="#ffffff", size=16))
            btn_issue.clicked.connect(lambda: self._navigate_to("Issue / Return"))
            shortcuts_layout.addWidget(btn_issue)

            btn_return = QPushButton("Return Book")
            set_kind(btn_return, "secondary")
            btn_return.setIcon(get_icon("book_return", color="#1e293b", size=16))
            btn_return.clicked.connect(lambda: self._navigate_to("Issue / Return"))
            shortcuts_layout.addWidget(btn_return)

            btn_search_book = QPushButton("Search Book")
            set_kind(btn_search_book, "secondary")
            btn_search_book.setIcon(get_icon("search", color="#1e293b", size=16))
            btn_search_book.clicked.connect(lambda: self._navigate_to("Search Books"))
            shortcuts_layout.addWidget(btn_search_book)

            btn_search_member = QPushButton("Search Member")
            set_kind(btn_search_member, "secondary")
            btn_search_member.setIcon(get_icon("members", color="#1e293b", size=16))
            btn_search_member.clicked.connect(lambda: self._navigate_to("Member Search"))
            shortcuts_layout.addWidget(btn_search_member)
        else:
            if explicit_circulate:
                btn_issue = QPushButton("Issue Book")
                btn_issue.setIcon(get_icon("circulation", color="#ffffff", size=16))
                btn_issue.clicked.connect(lambda: self._navigate_to("Issue / Return"))
                shortcuts_layout.addWidget(btn_issue)

            btn_add_book = QPushButton("Add Book")
            set_kind(btn_add_book, "secondary")
            btn_add_book.setIcon(get_icon("add", color="#1e293b", size=16))
            btn_add_book.clicked.connect(lambda: self._navigate_to("Books"))
            shortcuts_layout.addWidget(btn_add_book)

            btn_reg_member = QPushButton("Register Member")
            set_kind(btn_reg_member, "secondary")
            btn_reg_member.setIcon(get_icon("members", color="#1e293b", size=16))
            btn_reg_member.clicked.connect(lambda: self._navigate_to("Members"))
            shortcuts_layout.addWidget(btn_reg_member)

            btn_quality = QPushButton("Quality Audit")
            set_kind(btn_quality, "secondary")
            btn_quality.setIcon(get_icon("quality", color="#1e293b", size=16))
            btn_quality.clicked.connect(lambda: self._navigate_to("Data Quality"))
            shortcuts_layout.addWidget(btn_quality)

            btn_settings = QPushButton("System Settings")
            set_kind(btn_settings, "secondary")
            btn_settings.setIcon(get_icon("settings", color="#1e293b", size=16))
            btn_settings.clicked.connect(lambda: getattr(self.window(), "open_settings_dialog", lambda: None)())
            shortcuts_layout.addWidget(btn_settings)

            btn_backup = QPushButton("Backup & Restore")
            set_kind(btn_backup, "secondary")
            btn_backup.setIcon(get_icon("database", color="#1e293b", size=16))
            btn_backup.clicked.connect(lambda: getattr(self.window(), "open_backup_dialog", lambda: None)())
            shortcuts_layout.addWidget(btn_backup)

        shortcuts_layout.addStretch()
        self.root.addWidget(shortcuts_frame)

        # Charts Section in Card Containers
        charts_row = QHBoxLayout()
        charts_row.setSpacing(14)

        cat_frame = QFrame()
        cat_frame.setObjectName("card")
        cat_layout = QVBoxLayout(cat_frame)
        cat_layout.setContentsMargins(12, 12, 12, 12)
        self.category_chart = ChartCanvas()
        cat_layout.addWidget(self.category_chart)

        avail_frame = QFrame()
        avail_frame.setObjectName("card")
        avail_layout = QVBoxLayout(avail_frame)
        avail_layout.setContentsMargins(12, 12, 12, 12)
        self.availability_chart = ChartCanvas()
        avail_layout.addWidget(self.availability_chart)

        charts_row.addWidget(cat_frame, 3)
        charts_row.addWidget(avail_frame, 2)
        self.root.addLayout(charts_row)

        # Quality Indicator Banner
        quality_banner = QFrame()
        quality_banner.setStyleSheet(
            "background-color: #f0fdfa; border: 1px solid #99f6e4; border-radius: 8px; padding: 4px 8px;"
        )
        banner_layout = QHBoxLayout(quality_banner)
        banner_layout.setContentsMargins(10, 8, 10, 8)
        banner_layout.setSpacing(10)

        badge_icon = QLabel()
        badge_icon.setPixmap(get_pixmap("quality", color="#0d9488", size=20))
        banner_layout.addWidget(badge_icon)

        self.quality_label = QLabel("")
        self.quality_label.setStyleSheet("color: #0f766e; font-weight: 500; font-size: 9.5pt;")
        self.quality_label.setWordWrap(True)
        banner_layout.addWidget(self.quality_label, 1)

        self.root.addWidget(quality_banner)

        # Recent Activity Table
        activity_header = QWidget()
        act_layout = QHBoxLayout(activity_header)
        act_layout.setContentsMargins(0, 8, 0, 0)
        act_title = QLabel("Recent Activity")
        act_title.setObjectName("sectionTitle")
        act_layout.addWidget(act_title)
        act_layout.addStretch()
        self.root.addWidget(activity_header)

        self.activity = DataTable([
            ("timestamp", "Time"),
            ("event_type", "Event"),
            ("entity_ref", "Reference"),
            ("description", "Details")
        ], "No activity recorded yet.")
        self.activity.setMinimumHeight(320)
        self.root.addWidget(self.activity, 1)

    def _navigate_to(self, page_name: str) -> None:
        win = self.window()
        if hasattr(win, "switch_to_page"):
            win.switch_to_page(page_name)

    def refresh(self) -> None:
        try:
            s = self.ctx.dashboard.stats()
        except Exception as exc:
            handle_exception(self, exc)
            return
        c = self.cards
        if self.is_librarian:
            c["Today's issues"].set_value(s["today_issues"])
            c["Today's returns"].set_value(s["today_returns"])
            c["Active borrowings"].set_value(s["issued"])
            c["Overdue loans"].set_value(s["overdue"])
            c["Pending reservations"].set_value(s["pending_reservations"])
            c["Active members"].set_value(s["active_members"])
            c["Books available"].set_value(s["available"])
            c["Outstanding fines"].set_value(f"₹{s['unpaid_fines']:.2f}")
        else:
            c["Book titles"].set_value(s["titles"])
            c["Physical copies"].set_value(s["copies"])
            c["Available copies"].set_value(s["available"])
            c["Issued copies"].set_value(s["issued"])
            c["Members"].set_value(s["members"])
            c["Total users"].set_value(s["total_users"])
            c["Overdue loans"].set_value(s["overdue"])
            c["Pending reservations"].set_value(s["pending_reservations"])
            c["Outstanding fines"].set_value(f"₹{s['unpaid_fines']:.2f}")
            c["Collected fines"].set_value(f"₹{s['collected_fines']:.2f}")
            c["Records checked"].set_value(s["quality_checked"])
            c["Data quality pass rate"].set_value(format_pass_rate(s["quality_pass_rate"]))
            c["Active members"].set_value(s["active_members"])
        self.category_chart.show_figure(charts.category_bar(s["categories"]))
        self.availability_chart.show_figure(charts.availability_pie(s["available"], s["issued"], s["other"]))
        self.quality_label.setText(
            f"TQM Quality Health: {s['quality_issues']} record(s) with issues out of {s['quality_checked']} checked "
            f"({format_pass_rate(s['quality_pass_rate'])} pass rate). Defect prevention rules active."
        )
        self.activity.set_rows(s["recent_activities"])
