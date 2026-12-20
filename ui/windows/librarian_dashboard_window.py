"""Librarian Dashboard Home: live operational KPIs, 5 circulation charts, and recent activity."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from analytics import charts
from services.container import AppContext
from services.permissions import PERM_CIRCULATE, has_session_permission
from ui.dialogs.message import handle_exception
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.chart_canvas import ChartCanvas
from ui.widgets.data_table import DataTable
from ui.widgets.stat_card import StatCard
from ui.windows.base_page import BasePage


def _initials(name: str) -> str:
    parts = [p for p in (name or "").split() if p]
    if not parts:
        return "LB"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


class LibrarianDashboardWindow(BasePage):
    """Dedicated Librarian Dashboard Home with summary cards, 5 Matplotlib charts, and live audit trail."""

    def __init__(self, ctx: AppContext, current_user: object = None):
        super().__init__(
            "Welcome to LibriQ Librarian Dashboard",
            "Single designated circulation control center with live inventory, daily issues/returns, and audit tracking.",
            scrollable=True,
        )
        self.ctx = ctx
        self.current_user = current_user
        self.lib_name = (
            current_user.get("full_name")
            if isinstance(current_user, dict)
            else getattr(current_user, "full_name", None)
        ) or ctx.audit.current_user or "Head Librarian"
        self.lib_username = (
            current_user.get("username")
            if isinstance(current_user, dict)
            else getattr(current_user, "username", None)
        ) or ctx.audit.current_user or "head_librarian"
        self.lib_initials = _initials(self.lib_name)

        # ---- Top Welcome / Identity Strip ------------------------------------
        hero = QFrame()
        hero.setStyleSheet(
            "QFrame { background-color: #0f172a; border-radius: 10px; border: 1px solid #1e293b; }"
        )
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(18, 14, 18, 14)
        hero_layout.setSpacing(14)

        avatar = QLabel(self.lib_initials)
        avatar.setFixedSize(48, 48)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setStyleSheet(
            "background-color: #0d9488; color: #ffffff; border-radius: 24px; "
            "font-size: 13pt; font-weight: 700;"
        )
        hero_layout.addWidget(avatar)

        info_col = QVBoxLayout()
        info_col.setSpacing(4)
        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        lbl_name = QLabel(self.lib_name)
        lbl_name.setStyleSheet("color: #ffffff; font-size: 13pt; font-weight: 700; border: none;")
        badge = QLabel("LIBRARIAN")
        badge.setStyleSheet(
            "background-color: #0f766e; color: #ccfbf1; border: 1px solid #14b8a6; "
            "border-radius: 10px; padding: 2px 10px; font-size: 8pt; font-weight: 700;"
        )
        top_row.addWidget(lbl_name)
        top_row.addWidget(badge)
        top_row.addStretch()
        info_col.addLayout(top_row)

        lbl_meta = QLabel(
            f"Authorized Account: @{self.lib_username}  •  {date.today():%A, %d %B %Y}"
        )
        lbl_meta.setStyleSheet("color: #94a3b8; font-size: 9pt; border: none;")
        info_col.addWidget(lbl_meta)
        hero_layout.addLayout(info_col, 1)

        if has_session_permission(self.ctx.audit, PERM_CIRCULATE):
            btn_issue = QPushButton("Issue Book")
            btn_issue.setIcon(get_icon("book_issue", color="#ffffff", size=15))
            btn_issue.clicked.connect(lambda: self._navigate_to("Issue Book"))
            hero_layout.addWidget(btn_issue)

            btn_return = QPushButton("Return Book")
            set_kind(btn_return, "secondary")
            btn_return.setIcon(get_icon("book_return", color="#1e293b", size=15))
            btn_return.clicked.connect(lambda: self._navigate_to("Return Book"))
            hero_layout.addWidget(btn_return)

        self.root.addWidget(hero)

        # ---- 8 Real-Time Summary Cards --------------------------------------
        card_names = [
            "Total Books",
            "Available Books",
            "Currently Issued Books",
            "Today's Issued Books",
            "Today's Returned Books",
            "Overdue Books",
            "Pending Reservations",
            "Pending Fine Records",
        ]
        self.cards = {n: StatCard(n) for n in card_names}
        grid = QGridLayout()
        grid.setSpacing(12)
        for idx, card in enumerate(self.cards.values()):
            grid.addWidget(card, idx // 4, idx % 4)
        self.root.addLayout(grid)

        # ---- Quick Shortcuts Bar (compact 2-row grid so width stays <= 980px) --
        quick_frame = QFrame()
        quick_frame.setObjectName("card")
        q_outer = QVBoxLayout(quick_frame)
        q_outer.setContentsMargins(14, 10, 14, 10)
        q_outer.setSpacing(6)
        q_lbl = QLabel("Quick Operations:")
        q_lbl.setStyleSheet("color: #475569; font-weight: 600; font-size: 9pt;")
        q_outer.addWidget(q_lbl)
        q_grid = QGridLayout()
        q_grid.setSpacing(8)
        shortcuts = (
            ("Student Search", "members", "Student Search"),
            ("Book Search", "search", "Book Search"),
            ("Reservations", "circulation", "Reservations"),
            ("Fine Management", "alert", "Fine Management"),
            ("Circulation History", "reports", "Circulation History"),
            ("Notifications", "badge_tqm", "Notifications"),
        )
        for i, (label, icon_name, target) in enumerate(shortcuts):
            btn = QPushButton(label)
            set_kind(btn, "secondary")
            btn.setIcon(get_icon(icon_name, color="#1e293b", size=14))
            btn.clicked.connect(lambda _c=False, p=target: self._navigate_to(p))
            q_grid.addWidget(btn, i // 3, i % 3)
        q_outer.addLayout(q_grid)
        self.root.addWidget(quick_frame)

        # ---- 5 Matplotlib Charts --------------------------------------------
        row1 = QHBoxLayout()
        row1.setSpacing(12)
        self.daily_issues_chart = self._wrap_chart(row1, 1)
        self.daily_returns_chart = self._wrap_chart(row1, 1)
        self.root.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(12)
        self.monthly_chart = self._wrap_chart(row2, 2)
        self.most_borrowed_chart = self._wrap_chart(row2, 2)
        self.availability_chart = self._wrap_chart(row2, 2)
        self.root.addLayout(row2)

        # ---- Recent Circulation & Audit Activity ----------------------------
        act_lbl = QLabel("Recent Circulation & Audit Logs")
        act_lbl.setObjectName("sectionTitle")
        self.root.addWidget(act_lbl)

        self.activity = DataTable(
            [
                ("timestamp", "Time"),
                ("event_type", "Event"),
                ("user_id", "Librarian / User"),
                ("entity_ref", "Reference"),
                ("result", "Result"),
                ("description", "Details"),
            ],
            "No activity recorded yet.",
        )
        self.activity.setMinimumHeight(280)
        self.root.addWidget(self.activity, 1)

        self.refresh()

    @staticmethod
    def _wrap_chart(parent_layout: QHBoxLayout, stretch: int) -> ChartCanvas:
        frame = QFrame()
        frame.setObjectName("card")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(10, 10, 10, 10)
        canvas = ChartCanvas(min_height=230)
        lay.addWidget(canvas)
        parent_layout.addWidget(frame, stretch)
        return canvas

    def _navigate_to(self, page_name: str) -> None:
        win = self.window()
        if hasattr(win, "switch_to_page"):
            win.switch_to_page(page_name)

    def refresh(self) -> None:
        try:
            s = self.ctx.dashboard.librarian_stats()
        except Exception as exc:
            handle_exception(self, exc)
            return

        c = self.cards
        c["Total Books"].set_value(s["total_books"])
        c["Available Books"].set_value(s["available_books"])
        c["Currently Issued Books"].set_value(s["currently_issued"])
        c["Today's Issued Books"].set_value(s["today_issues"])
        c["Today's Returned Books"].set_value(s["today_returns"])
        c["Overdue Books"].set_value(s["overdue_books"])
        c["Pending Reservations"].set_value(s["pending_reservations"])
        c["Pending Fine Records"].set_value(s["pending_fine_records"])

        self.daily_issues_chart.show_figure(charts.daily_issues_bar(s["daily_series"]))
        self.daily_returns_chart.show_figure(charts.daily_returns_bar(s["daily_series"]))
        self.monthly_chart.show_figure(charts.monthly_trend_bar(s["monthly_trend"]))
        self.most_borrowed_chart.show_figure(charts.most_borrowed_bar(s["most_borrowed"]))
        self.availability_chart.show_figure(
            charts.availability_pie(s["available_books"], s["currently_issued"], s["other_copies"])
        )
        self.activity.set_rows(s["recent_activities"])
