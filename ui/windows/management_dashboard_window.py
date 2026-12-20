"""College Management Executive Dashboard: read-only performance analytics & trends."""
from __future__ import annotations

from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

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

POPULARITY_COLUMNS = [
    ("book_code", "Book ID"),
    ("title", "Title"),
    ("author", "Author"),
    ("category", "Category"),
    ("borrow_count", "Times Borrowed"),
]


class ManagementDashboardWindow(BasePage):
    """Read-only executive library performance dashboard for College Management."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Executive Management Dashboard",
            "Read-only institutional analytics: collection utilization, monthly circulation trends, fines, and popularity.",
            scrollable=True,
        )
        self.ctx = ctx

        # Read-only mode notice banner
        notice = QFrame()
        notice.setObjectName("mgmtNoticeBanner")
        notice.setStyleSheet(
            "QFrame#mgmtNoticeBanner {"
            "  background-color: #eff6ff; border: 1px solid #bfdbfe; border-radius: 8px; padding: 8px 14px;"
            "}"
        )
        n_layout = QHBoxLayout(notice)
        n_layout.setContentsMargins(0, 0, 0, 0)
        n_icon = QLabel()
        n_icon.setPixmap(get_pixmap("info", color="#1d4ed8", size=18))
        n_layout.addWidget(n_icon)
        n_lbl = QLabel(
            "Executive Read-Only View: Live statistics compiled from SQLite records. Operational edits are disabled."
        )
        n_lbl.setStyleSheet("color: #1e40af; font-size: 9pt; font-weight: 600;")
        n_layout.addWidget(n_lbl, 1)

        btn_reports = QPushButton("Open Management Reports")
        set_kind(btn_reports, "primary")
        btn_reports.setIcon(get_icon("reports", color="#ffffff", size=14))
        btn_reports.clicked.connect(lambda: self._navigate_to("Reports"))
        n_layout.addWidget(btn_reports)
        self.root.addWidget(notice)

        # 8 Executive KPI Cards
        names = [
            "Total collection",
            "Active members",
            "Monthly issues",
            "Monthly returns",
            "Utilization rate",
            "Overdue rate",
            "Collected fines",
            "Data quality pass rate",
        ]
        self.cards = {n: StatCard(n) for n in names}
        grid = QGridLayout()
        grid.setSpacing(12)
        for i, card in enumerate(self.cards.values()):
            grid.addWidget(card, i // 4, i % 4)
        self.root.addLayout(grid)

        # Top Highlight Strip
        self.highlight_lbl = QLabel("")
        self.highlight_lbl.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; "
            "padding: 10px 14px; color: #0f172a; font-size: 9.5pt; font-weight: 600;"
        )
        self.root.addWidget(self.highlight_lbl)

        # Charts Row
        charts_row = QHBoxLayout()
        charts_row.setSpacing(14)

        c1 = QFrame()
        c1.setObjectName("card")
        c1_l = QVBoxLayout(c1)
        c1_l.setContentsMargins(12, 12, 12, 12)
        self.trend_chart = ChartCanvas()
        c1_l.addWidget(self.trend_chart)

        c2 = QFrame()
        c2.setObjectName("card")
        c2_l = QVBoxLayout(c2)
        c2_l.setContentsMargins(12, 12, 12, 12)
        self.category_chart = ChartCanvas()
        c2_l.addWidget(self.category_chart)

        charts_row.addWidget(c1, 1)
        charts_row.addWidget(c2, 1)
        self.root.addLayout(charts_row)

        # Most & Least Borrowed Books + Inventory Availability Chart
        sec = QLabel("Collection Utilization & Inventory Availability")
        sec.setObjectName("sectionTitle")
        self.root.addWidget(sec)

        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(14)

        self.popularity_table = DataTable(POPULARITY_COLUMNS, "No books in catalog yet.")
        self.popularity_table.setMinimumHeight(280)

        c3 = QFrame()
        c3.setObjectName("card")
        c3_l = QVBoxLayout(c3)
        c3_l.setContentsMargins(12, 12, 12, 12)
        self.availability_chart = ChartCanvas()
        c3_l.addWidget(self.availability_chart)

        bottom_row.addWidget(self.popularity_table, 3)
        bottom_row.addWidget(c3, 2)
        self.root.addLayout(bottom_row, 1)

        self.refresh()

    def _navigate_to(self, page_name: str) -> None:
        win = self.window()
        if hasattr(win, "switch_to_page"):
            win.switch_to_page(page_name)

    def refresh(self) -> None:
        try:
            s = self.ctx.dashboard.management_stats()
        except Exception as exc:
            handle_exception(self, exc)
            return

        self.cards["Total collection"].set_value(f"{s['total_titles']} / {s['total_copies']}")
        self.cards["Active members"].set_value(f"{s['active_members']} / {s['total_members']}")
        self.cards["Monthly issues"].set_value(s["monthly_issues"])
        self.cards["Monthly returns"].set_value(s["monthly_returns"])
        self.cards["Utilization rate"].set_value(f"{s['utilization_rate']}%")
        self.cards["Overdue rate"].set_value(f"{s['overdue_rate']}%")
        self.cards["Collected fines"].set_value(f"₹{s['collected_fines']:.2f}")
        self.cards["Data quality pass rate"].set_value(format_pass_rate(s["quality_pass_rate"]))

        self.highlight_lbl.setText(
            f"Registered Users: {s['total_users']}   •   "
            f"Available / Issued Copies: {s['available_copies']} / {s['issued_copies']}   •   "
            f"Most Borrowed: {s['top_book']} ({s['top_book_count']})   •   "
            f"Unpaid Fines: ₹{s['unpaid_fines']:.2f}   •   Overdue Loans: {s['overdue_count']}"
        )

        self.trend_chart.show_figure(charts.monthly_trend_bar(s["monthly_trend"]))
        self.category_chart.show_figure(charts.category_bar(s["categories"]))
        self.availability_chart.show_figure(
            charts.availability_pie(s["available_copies"], s["issued_copies"], s.get("other_copies", 0))
        )
        self.popularity_table.set_rows(s["book_popularity"])
