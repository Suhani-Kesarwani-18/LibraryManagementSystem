"""Student Dashboard: overview of patron loans, dues, holds, and alerts."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config import settings
from services.container import AppContext
from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind
from ui.windows.base_page import BasePage


class StudentDashboardWindow(BasePage):
    """Personalized patron dashboard with real-time KPI metrics."""

    navigate_requested = Signal(str)  # request main window to switch tab

    def __init__(self, ctx: AppContext, current_user: object = None):
        role_str = str(getattr(current_user, "role", "") or (current_user.get("role", "") if isinstance(current_user, dict) else "")).strip().lower()
        self.is_faculty = role_str == "faculty"
        self.is_staff_patron = role_str == "staff"
        self.is_guest = role_str == "guest"

        if self.is_faculty:
            self.patron_label = "Faculty"
            dash_title = "Faculty Dashboard"
            dash_sub = "Track your academic borrowings, upcoming due dates, reservation holds, and faculty notices."
        elif self.is_staff_patron:
            self.patron_label = "Staff"
            dash_title = "Staff Dashboard"
            dash_sub = "Track your institutional staff borrowings, due dates, reservation holds, and library notices."
        elif self.is_guest:
            self.patron_label = "Guest"
            dash_title = "Guest Visitor Dashboard"
            dash_sub = "Browse library catalog availability, track visitor borrowings, holds, and notices."
        else:
            self.patron_label = "Student"
            dash_title = "Student Dashboard"
            dash_sub = "Track your current borrowings, upcoming due dates, reservation holds, and library notices."

        super().__init__(
            dash_title,
            dash_sub,
            scrollable=True,
        )
        self.ctx = ctx
        self.current_user = current_user
        self.member_id: int | None = None
        self.member_data: dict | None = None

        self._resolve_member()
        self._build_ui()
        self.refresh()

    def _resolve_member(self) -> None:
        user_id = getattr(self.current_user, "id", None) if self.current_user else None
        if not user_id and isinstance(self.current_user, dict):
            user_id = self.current_user.get("id")

        if user_id:
            self.member_data = self.ctx.members.get_by_user_id(user_id)
            if self.member_data:
                self.member_id = self.member_data["id"]

    def _build_ui(self) -> None:
        # Welcome Card
        self.welcome_card = QFrame()
        self.welcome_card.setObjectName("studentWelcomeCard")
        self.welcome_card.setStyleSheet(
            "QFrame#studentWelcomeCard {"
            "  background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0f172a, stop:1 #1e293b);"
            "  border: 1px solid #334155;"
            "  border-radius: 12px;"
            "}"
        )
        w_layout = QHBoxLayout(self.welcome_card)
        w_layout.setContentsMargins(22, 18, 22, 18)
        w_layout.setSpacing(16)

        avatar_frame = QFrame()
        avatar_frame.setFixedSize(52, 52)
        avatar_frame.setStyleSheet(
            "background-color: rgba(20, 184, 166, 0.15);"
            "border: 1.5px solid rgba(20, 184, 166, 0.40);"
            "border-radius: 26px;"
        )
        av_layout = QHBoxLayout(avatar_frame)
        av_layout.setContentsMargins(0, 0, 0, 0)
        av_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        avatar = QLabel()
        avatar.setPixmap(get_pixmap("members", color="#14b8a6", size=30))
        avatar.setStyleSheet("border: none; background: transparent;")
        av_layout.addWidget(avatar)
        w_layout.addWidget(avatar_frame)

        name_col = QVBoxLayout()
        name_col.setSpacing(4)
        default_name = f"{self.patron_label} Member"
        acct_label = f"{self.patron_label} Account"
        student_name = self.member_data.get("full_name") if self.member_data else default_name
        mem_code = self.member_data.get("member_code") if self.member_data else "PATRON"
        self.lbl_welcome = QLabel(f"Welcome back, {student_name}!")
        self.lbl_welcome.setStyleSheet("color: #ffffff; font-size: 14pt; font-weight: 700; border: none; background: transparent;")
        self.lbl_sub = QLabel(f"Library Card: {mem_code} • {acct_label} • {date.today().strftime('%A, %d %B %Y')}")
        self.lbl_sub.setStyleSheet("color: #cbd5e1; font-size: 9pt; border: none; background: transparent;")
        name_col.addWidget(self.lbl_welcome)
        name_col.addWidget(self.lbl_sub)
        w_layout.addLayout(name_col, 1)

        btn_browse = QPushButton("Browse Catalog")
        btn_browse.setObjectName("btnBrowseCatalog")
        btn_browse.setStyleSheet(
            "QPushButton#btnBrowseCatalog {"
            "  background-color: #0d9488;"
            "  color: #ffffff;"
            "  font-weight: 700;"
            "  font-size: 9.5pt;"
            "  border: 1px solid #14b8a6;"
            "  border-radius: 6px;"
            "  padding: 10px 18px;"
            "}"
            "QPushButton#btnBrowseCatalog:hover {"
            "  background-color: #0f766e;"
            "  border-color: #2dd4bf;"
            "}"
            "QPushButton#btnBrowseCatalog:pressed {"
            "  background-color: #115e59;"
            "}"
        )
        btn_browse.setIcon(get_icon("search", color="#ffffff", size=15))
        btn_browse.setCursor(Qt.PointingHandCursor)
        btn_browse.clicked.connect(lambda: self.navigate_requested.emit("Browse Books"))
        w_layout.addWidget(btn_browse)

        self.root.addWidget(self.welcome_card)

        # Primary 6 KPI Stat Cards (2 rows of 3 for responsive clarity)
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(12)

        avail_label = "Academic Books Available" if self.is_faculty else "Available Books"
        self.card_available = self._create_kpi_card(avail_label, "0", "check", "#0284c7")
        self.card_loans = self._create_kpi_card("Active Borrowings", "0", "books", "#0d9488")
        self.card_due_soon = self._create_kpi_card("Books Due Soon", "0", "info", "#d97706")
        self.card_overdue = self._create_kpi_card("Overdue Books", "0", "alert", "#dc2626")
        self.card_holds = self._create_kpi_card("Active Holds", "0", "circulation", "#6366f1")
        self.card_fines = self._create_kpi_card("Outstanding Fine", "₹0.00", "reports", "#059669")

        kpi_grid.addWidget(self.card_available, 0, 0)
        kpi_grid.addWidget(self.card_loans, 0, 1)
        kpi_grid.addWidget(self.card_due_soon, 0, 2)
        kpi_grid.addWidget(self.card_overdue, 1, 0)
        kpi_grid.addWidget(self.card_holds, 1, 1)
        kpi_grid.addWidget(self.card_fines, 1, 2)
        self.root.addLayout(kpi_grid)

        # Active Loans Summary Frame
        self.loans_box = QFrame()
        self.loans_box.setObjectName("card")
        l_layout = QVBoxLayout(self.loans_box)
        l_layout.setContentsMargins(18, 16, 18, 16)
        l_layout.setSpacing(10)

        header_row = QHBoxLayout()
        h_title = QLabel("Currently Borrowed Books")
        h_title.setStyleSheet("font-size: 11pt; font-weight: 700; color: #0f172a;")
        header_row.addWidget(h_title)
        header_row.addStretch()

        btn_view_loans = QPushButton("View All Loans")
        set_kind(btn_view_loans, "secondary")
        btn_view_loans.clicked.connect(lambda: self.navigate_requested.emit("My Issued Books"))
        header_row.addWidget(btn_view_loans)
        l_layout.addLayout(header_row)

        self.loans_container = QVBoxLayout()
        self.loans_container.setSpacing(8)
        l_layout.addLayout(self.loans_container)

        self.root.addWidget(self.loans_box)

        # Recent Borrowing Activity Summary
        self.history_box = QFrame()
        self.history_box.setObjectName("card")
        hb_layout = QVBoxLayout(self.history_box)
        hb_layout.setContentsMargins(18, 14, 18, 14)
        hb_layout.setSpacing(8)

        hb_hdr = QHBoxLayout()
        hb_title = QLabel("Recent Borrowing Activity")
        hb_title.setStyleSheet("font-size: 10.5pt; font-weight: 700; color: #0f172a;")
        hb_hdr.addWidget(hb_title)
        hb_hdr.addStretch()
        btn_hist = QPushButton("Full History")
        set_kind(btn_hist, "secondary")
        btn_hist.clicked.connect(lambda: self.navigate_requested.emit("Borrowing History"))
        hb_hdr.addWidget(btn_hist)
        hb_layout.addLayout(hb_hdr)

        self.recent_container = QVBoxLayout()
        self.recent_container.setSpacing(6)
        hb_layout.addLayout(self.recent_container)
        self.root.addWidget(self.history_box)

        # Policy & Information Banner
        policy_box = QFrame()
        policy_box.setStyleSheet(
            "background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px 16px;"
        )
        p_layout = QVBoxLayout(policy_box)
        p_layout.setSpacing(4)
        p_title = QLabel("Library Rules & Borrowing Policy")
        p_title.setStyleSheet("font-size: 9.5pt; font-weight: 700; color: #0f172a;")
        p_text = QLabel(
            f"• Standard loan period is {settings.LOAN_PERIOD_DAYS} days per book.\n"
            f"• Overdue fine is ₹{settings.FINE_PER_DAY}/day per late book (maximum cap ₹{settings.FINE_MAX}).\n"
            f"• Maximum {settings.MAX_ACTIVE_LOANS_PER_MEMBER} active books may be borrowed simultaneously.\n"
            "• Please return or renew books prior to the due date to maintain good standing."
        )
        p_text.setStyleSheet("font-size: 8.5pt; color: #475569; line-height: 1.4;")
        p_layout.addWidget(p_title)
        p_layout.addWidget(p_text)
        self.root.addWidget(policy_box)

    def _create_kpi_card(self, title: str, value: str, icon_name: str, color: str) -> QFrame:
        card = QFrame()
        card.setObjectName("card")
        layout = QHBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        icon_frame = QFrame()
        icon_frame.setFixedSize(44, 44)
        icon_frame.setStyleSheet(
            f"background-color: {color}18; border: 1px solid {color}38; border-radius: 10px;"
        )
        ic_layout = QHBoxLayout(icon_frame)
        ic_layout.setContentsMargins(0, 0, 0, 0)
        ic_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_pixmap(icon_name, color=color, size=22))
        icon_lbl.setStyleSheet("border: none; background: transparent;")
        ic_layout.addWidget(icon_lbl)
        layout.addWidget(icon_frame)

        col = QVBoxLayout()
        col.setSpacing(2)
        lbl_val = QLabel(value)
        lbl_val.setObjectName(f"kpi_val_{title.lower().replace(' ', '_')}")
        lbl_val.setStyleSheet(f"font-size: 16pt; font-weight: 800; color: {color};")
        lbl_title = QLabel(title)
        lbl_title.setStyleSheet("font-size: 9pt; color: #475569; font-weight: 600;")
        col.addWidget(lbl_val)
        col.addWidget(lbl_title)
        layout.addLayout(col, 1)

        card._val_label = lbl_val
        return card

    def refresh(self) -> None:
        self._resolve_member()
        if not self.member_id:
            return

        summary = self.ctx.members.get_member_summary(self.member_id)
        cat_stats = self.ctx.dashboard.patron_catalog_stats()
        active_loans = summary.get("active_loans", 0)
        overdue_loans = summary.get("overdue_loans", 0)
        unpaid_fines = summary.get("unpaid_fines", 0.0)
        due_cutoff = cat_stats["due_soon_cutoff"]

        all_member_loans = summary.get("loans", [])
        due_soon_cnt = sum(
            1 for l in all_member_loans
            if l.get("returned_date") is None and l.get("due_date") is not None
            and date.today() <= l["due_date"] <= due_cutoff
        )

        holds_count = self.ctx.reservations.count_active_for_member(self.member_id)

        avail_val = cat_stats["academic_available"] if self.is_faculty else cat_stats["available_books"]
        self.card_available._val_label.setText(str(avail_val))
        self.card_loans._val_label.setText(str(active_loans))
        self.card_due_soon._val_label.setText(str(due_soon_cnt))
        self.card_overdue._val_label.setText(str(overdue_loans))
        self.card_holds._val_label.setText(str(holds_count))

        fine_color = "#dc2626" if unpaid_fines > 0 else "#059669"
        self.card_fines._val_label.setText(f"₹{unpaid_fines:.2f}")
        self.card_fines._val_label.setStyleSheet(f"font-size: 16pt; font-weight: 800; color: {fine_color};")

        # Refresh Recent Borrowing Activity
        while self.recent_container.count():
            item = self.recent_container.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        recent = all_member_loans[:4]
        if not recent:
            no_rec = QLabel("No borrowing history yet.")
            no_rec.setStyleSheet("color: #64748b; font-size: 9pt; font-style: italic;")
            self.recent_container.addWidget(no_rec)
        else:
            for r in recent:
                state = "Returned" if r.get("returned_date") else r.get("status", "Issued")
                lbl_rec = QLabel(
                    f"• {r.get('title', 'Untitled')} ({r.get('copy_code')}) — "
                    f"Issued {r.get('issue_date')} • Due {r.get('due_date')} [{state}]"
                )
                lbl_rec.setStyleSheet("color: #334155; font-size: 8.8pt;")
                self.recent_container.addWidget(lbl_rec)

        # Refresh loan cards in container
        while self.loans_container.count():
            item = self.loans_container.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        loans = [l for l in summary.get("loans", []) if l.get("returned_date") is None]
        if not loans:
            empty = QLabel("You have no active loans right now. Use 'Browse Catalog' to find books to read!")
            empty.setStyleSheet("color: #64748b; font-size: 9pt; font-style: italic; padding: 10px 0;")
            self.loans_container.addWidget(empty)
        else:
            for l in loans:
                item_card = QFrame()
                item_card.setStyleSheet("background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px 14px;")
                ic_layout = QHBoxLayout(item_card)
                ic_layout.setContentsMargins(0, 0, 0, 0)
                ic_layout.setSpacing(12)

                t_col = QVBoxLayout()
                t_col.setSpacing(2)
                t_lbl = QLabel(l.get("title", "Untitled"))
                t_lbl.setStyleSheet("font-weight: 600; font-size: 9.5pt; color: #0f172a;")
                s_lbl = QLabel(f"Copy: {l.get('copy_code')} • Issued: {l.get('issue_date')} • Due: {l.get('due_date')}")
                s_lbl.setStyleSheet("font-size: 8.5pt; color: #64748b;")
                t_col.addWidget(t_lbl)
                t_col.addWidget(s_lbl)
                ic_layout.addLayout(t_col, 1)

                is_overdue = l.get("status") == "Overdue"
                badge_bg = "#fee2e2" if is_overdue else "#e0f2fe"
                badge_fg = "#dc2626" if is_overdue else "#0369a1"
                badge_text = f"OVERDUE ({l.get('overdue_days')}d)" if is_overdue else "ON LOAN"

                badge = QLabel(badge_text)
                badge.setStyleSheet(
                    f"background-color: {badge_bg}; color: {badge_fg}; font-weight: 700; "
                    f"font-size: 8pt; padding: 4px 10px; border-radius: 4px;"
                )
                ic_layout.addWidget(badge)
                self.loans_container.addWidget(item_card)

