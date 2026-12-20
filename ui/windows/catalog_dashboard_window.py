"""Catalog Manager Dashboard Home: live supply, inventory, circulation, and TQM verification overview."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from analytics import charts
from services.container import AppContext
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
        return "CM"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


class CatalogDashboardWindow(BasePage):
    """Dedicated Catalog Manager home screen with 8 live KPIs, TQM verification strip, charts, and activity."""

    def __init__(self, ctx: AppContext, current_user: object = None):
        super().__init__(
            "Catalog Manager Dashboard",
            "Book supply intake, catalogue quality governance, physical inventory, and student issue/return desk.",
            scrollable=True,
        )
        self.ctx = ctx
        self.current_user = current_user
        self.cm_name = (
            current_user.get("full_name")
            if isinstance(current_user, dict)
            else getattr(current_user, "full_name", None)
        ) or ctx.audit.current_user or "Catalog Manager"
        self.cm_username = (
            current_user.get("username")
            if isinstance(current_user, dict)
            else getattr(current_user, "username", None)
        ) or ctx.audit.current_user or "rahul_catalog"
        self.cm_initials = _initials(self.cm_name)

        # ---- Welcome Header Card ---------------------------------------------
        hero = QFrame()
        hero.setStyleSheet(
            "QFrame { background-color: #0f172a; border-radius: 10px; border: 1px solid #1e293b; }"
        )
        h_lay = QHBoxLayout(hero)
        h_lay.setContentsMargins(18, 14, 18, 14)
        h_lay.setSpacing(14)

        avatar = QLabel(self.cm_initials)
        avatar.setFixedSize(48, 48)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar.setStyleSheet(
            "background-color: #ea580c; color: #ffffff; border-radius: 24px; font-size: 13pt; font-weight: 700;"
        )
        h_lay.addWidget(avatar)

        info_col = QVBoxLayout()
        info_col.setSpacing(4)
        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        lbl_name = QLabel(self.cm_name)
        lbl_name.setStyleSheet("color: #ffffff; font-size: 13pt; font-weight: 700; border: none;")
        badge = QLabel("CATALOG MANAGER")
        badge.setStyleSheet(
            "background-color: #9a3412; color: #ffedd5; border: 1px solid #fb923c; "
            "border-radius: 10px; padding: 2px 10px; font-size: 8pt; font-weight: 700;"
        )
        top_row.addWidget(lbl_name)
        top_row.addWidget(badge)
        top_row.addStretch()
        info_col.addLayout(top_row)

        lbl_meta = QLabel(f"Authorized Operator: @{self.cm_username}  •  {date.today():%A, %d %B %Y}")
        lbl_meta.setStyleSheet("color: #94a3b8; font-size: 9pt; border: none;")
        info_col.addWidget(lbl_meta)
        h_lay.addLayout(info_col, 1)
        self.root.addWidget(hero)

        # ---- 8 Live Summary Cards --------------------------------------------
        card_names = [
            "Total Book Titles",
            "Total Book Copies",
            "Available Books",
            "Issued Books",
            "Books Received",
            "Overdue Books",
            "Pending Returns",
            "Records Requiring Verification",
        ]
        self.cards = {n: StatCard(n) for n in card_names}
        grid = QGridLayout()
        grid.setSpacing(12)
        for idx, card in enumerate(self.cards.values()):
            grid.addWidget(card, idx // 4, idx % 4)
        self.root.addLayout(grid)

        # ---- 6 Quick Action Buttons ------------------------------------------
        quick_frame = QFrame()
        quick_frame.setObjectName("card")
        q_outer = QVBoxLayout(quick_frame)
        q_outer.setContentsMargins(14, 10, 14, 10)
        q_outer.setSpacing(6)
        q_lbl = QLabel("Quick Actions:")
        q_lbl.setStyleSheet("color: #475569; font-weight: 600; font-size: 9pt;")
        q_outer.addWidget(q_lbl)
        q_grid = QGridLayout()
        q_grid.setSpacing(8)
        actions = (
            ("Receive New Books", "package", "Book Supply Management", "primary"),
            ("Add New Book", "add", "Manage Catalogue", "secondary"),
            ("Manage Catalogue", "books", "Manage Catalogue", "secondary"),
            ("Issue Book", "book_issue", "Issue Book", "primary"),
            ("Return Book", "book_return", "Return Book", "navy"),
            ("View Overdue Books", "alert", "Overdue Books", "danger"),
        )
        for idx, (label, icon_name, target, kind) in enumerate(actions):
            btn = QPushButton(label)
            if kind != "primary":
                set_kind(btn, kind)
            fg = "#ffffff" if kind in ("primary", "navy", "danger") else "#1e293b"
            btn.setIcon(get_icon(icon_name, color=fg, size=14))
            btn.clicked.connect(lambda _c=False, p=target: self._navigate_to(p))
            q_grid.addWidget(btn, idx // 3, idx % 3)
        q_outer.addLayout(q_grid)
        self.root.addWidget(quick_frame)

        # ---- TQM Data Quality Verification Strip -----------------------------
        self.quality_strip = QLabel("")
        self.quality_strip.setWordWrap(True)
        self.quality_strip.setStyleSheet(
            "background-color: #fffbeb; border: 1px solid #fde68a; color: #92400e; "
            "border-radius: 8px; padding: 10px 14px; font-weight: 600; font-size: 9pt;"
        )
        self.root.addWidget(self.quality_strip)

        # ---- Inventory Charts ------------------------------------------------
        charts_row = QHBoxLayout()
        charts_row.setSpacing(12)
        f1 = QFrame()
        f1.setObjectName("card")
        l1 = QVBoxLayout(f1)
        l1.setContentsMargins(10, 10, 10, 10)
        self.cat_chart = ChartCanvas(min_height=230)
        l1.addWidget(self.cat_chart)

        f2 = QFrame()
        f2.setObjectName("card")
        l2 = QVBoxLayout(f2)
        l2.setContentsMargins(10, 10, 10, 10)
        self.avail_chart = ChartCanvas(min_height=230)
        l2.addWidget(self.avail_chart)

        charts_row.addWidget(f1, 3)
        charts_row.addWidget(f2, 2)
        self.root.addLayout(charts_row)

        # ---- Recent Activity -------------------------------------------------
        act_lbl = QLabel("Recent Supply, Catalogue & Circulation Activity")
        act_lbl.setObjectName("sectionTitle")
        self.root.addWidget(act_lbl)

        self.activity = DataTable(
            [
                ("timestamp", "Time"),
                ("event_type", "Action"),
                ("entity_ref", "Reference"),
                ("user_id", "Operator"),
                ("description", "Details"),
            ],
            "No activity recorded yet.",
        )
        self.activity.setMinimumHeight(260)
        self.root.addWidget(self.activity, 1)

        self.refresh()

    def _navigate_to(self, page_name: str) -> None:
        win = self.window()
        if hasattr(win, "switch_to_page"):
            win.switch_to_page(page_name)

    def refresh(self) -> None:
        try:
            s = self.ctx.dashboard.catalog_manager_stats()
        except Exception as exc:
            handle_exception(self, exc)
            return

        c = self.cards
        c["Total Book Titles"].set_value(s["total_titles"])
        c["Total Book Copies"].set_value(s["total_copies"])
        c["Available Books"].set_value(s["available_books"])
        c["Issued Books"].set_value(s["issued_books"])
        c["Books Received"].set_value(s["books_received"])
        c["Overdue Books"].set_value(s["overdue_books"])
        c["Pending Returns"].set_value(s["pending_returns"])
        c["Records Requiring Verification"].set_value(s["records_requiring_verification"])

        qa = s["quality_audit"]
        self.quality_strip.setText(
            f"TQM Verification Summary — Duplicates: {qa['duplicate_count']} | "
            f"Incomplete Metadata: {qa['incomplete_count']} | Invalid ISBNs: {qa['invalid_isbn_count']} | "
            f"Inventory Mismatches: {qa['mismatch_count']} | Pending Supply Verifications: {qa['pending_supply_count']}"
        )

        self.cat_chart.show_figure(charts.category_bar(s["categories"]))
        self.avail_chart.show_figure(
            charts.availability_pie(s["available_books"], s["issued_books"], s["other_copies"])
        )
        self.activity.set_rows(s["recent_activities"])
