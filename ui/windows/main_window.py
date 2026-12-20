"""Main application window: sidebar navigation + stacked screens."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget)

import re

from config import settings
from services.container import AppContext
from services.permissions import PERM_CIRCULATE, has_session_permission
from ui.dialogs.about_dialog import show_about
from ui.dialogs.backup_restore_dialog import BackupRestoreDialog
from ui.dialogs.message import show_warning
from ui.dialogs.settings_dialog import SettingsDialog
from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind
from ui.windows.books_window import BooksWindow
from ui.windows.catalog_activity_window import CatalogActivityWindow
from ui.windows.catalog_catalogue_window import CatalogCatalogueWindow
from ui.windows.catalog_dashboard_window import CatalogDashboardWindow
from ui.windows.catalog_issue_return_window import CatalogIssueReturnWindow
from ui.windows.catalog_overdue_window import CatalogOverdueWindow
from ui.windows.catalog_supply_window import CatalogSupplyWindow
from ui.windows.circulation_window import CirculationWindow
from ui.windows.copies_window import PhysicalCopiesWindow
from ui.windows.dashboard_window import DashboardWindow
from ui.windows.dba_dashboard_window import DBADashboardWindow
from ui.windows.help_window import HelpWindow
from ui.windows.it_support_window import ITSupportDashboardWindow
from ui.windows.librarian_book_search_window import LibrarianBookSearchWindow
from ui.windows.librarian_dashboard_window import LibrarianDashboardWindow
from ui.windows.librarian_fines_window import LibrarianFinesWindow
from ui.windows.librarian_history_window import LibrarianHistoryWindow
from ui.windows.librarian_issue_window import LibrarianIssueWindow
from ui.windows.librarian_notifications_window import LibrarianNotificationsWindow
from ui.windows.librarian_reservations_window import LibrarianReservationsWindow
from ui.windows.librarian_return_window import LibrarianReturnWindow
from ui.windows.librarian_student_search_window import LibrarianStudentSearchWindow
from ui.windows.management_dashboard_window import ManagementDashboardWindow
from ui.windows.members_window import MembersWindow
from ui.windows.quality_window import QualityWindow
from ui.windows.reports_window import ReportsWindow
from ui.windows.search_window import SearchWindow
from ui.windows.student_browse_window import StudentBrowseWindow
from ui.windows.student_dashboard_window import StudentDashboardWindow
from ui.windows.student_fines_window import StudentFinesWindow
from ui.windows.student_history_window import StudentHistoryWindow
from ui.windows.student_loans_window import StudentLoansWindow
from ui.windows.student_notifications_window import StudentNotificationsWindow
from ui.windows.student_profile_window import StudentProfileWindow
from ui.windows.student_reservations_window import StudentReservationsWindow
from ui.windows.student_settings_window import StudentSettingsWindow
from ui.windows.users_window import UsersWindow

_PAGE_ICONS = {
    "Dashboard": "dashboard",
    "Executive Dashboard": "trend",
    "System Monitoring": "server",
    "Database Overview": "database",
    "Quality Dashboard": "quality",
    "Books": "books",
    "Physical Copies": "copies",
    "Members": "members",
    "Member Search": "members",
    "Issue / Return": "circulation",
    "Issue & Return Books": "circulation",
    "Issue Book": "book_issue",
    "Return Book": "book_return",
    "Book Supply": "package",
    "Book Supply Management": "package",
    "Book Catalogue": "books",
    "Manage Catalogue": "books",
    "Overdue Books": "alert",
    "Fine Management": "alert",
    "Circulation History": "reports",
    "Activity History": "reports",
    "Student Search": "members",
    "Book Search": "search",
    "Reservations": "circulation",
    "Fine Management": "alert",
    "Circulation History": "reports",
    "Search": "search",
    "Search Books": "search",
    "Search Catalog": "search",
    "Inspect Records": "search",
    "Data Quality": "quality",
    "Data Consistency": "quality",
    "Quality Performance": "quality",
    "Reports": "reports",
    "Daily Reports": "reports",
    "User & Role Management": "user_check",
    "Help": "help",
    "Browse Books": "books",
    "Academic Catalogue": "books",
    "My Issued Books": "book_issue",
    "My Reservations": "circulation",
    "Borrowing History": "reports",
    "My Fines": "alert",
    "Notifications": "badge_tqm",
    "My Profile": "members",
    "Settings": "reset",
    "Logout": "logout",
}


def _compute_initials(name: str) -> str:
    cleaned = re.sub(r"\([^)]*\)", "", name or "").strip()
    tokens = [t for t in re.split(r"\s+", cleaned) if t]
    if not tokens:
        return "U"
    if len(tokens) == 1:
        return tokens[0][:2].upper()
    return (tokens[0][0] + tokens[-1][0]).upper()


class ContentStack(QStackedWidget):
    """Stacked widget whose size hint dynamically reflects the currently active page."""
    def minimumSizeHint(self):
        w = self.currentWidget()
        return w.minimumSizeHint() if w else super().minimumSizeHint()

    def sizeHint(self):
        w = self.currentWidget()
        return w.sizeHint() if w else super().sizeHint()


class MainWindow(QMainWindow):
    logout_requested = Signal()

    def __init__(self, ctx: AppContext, current_user: object = None):
        super().__init__()
        self.ctx = ctx
        self.current_user = current_user

        # Extract authenticated session identity
        self.user_id: int | None = None
        self.username: str = ""
        self.full_name: str = ""
        self.role: str = "Admin"

        if hasattr(current_user, "role"):
            self.user_id = getattr(current_user, "id", None)
            self.username = getattr(current_user, "username", "")
            self.full_name = getattr(current_user, "full_name", "")
            self.role = getattr(current_user, "role", "Admin")
        elif isinstance(current_user, dict):
            self.user_id = current_user.get("id")
            self.username = current_user.get("username", "")
            self.full_name = current_user.get("full_name", "")
            self.role = current_user.get("role", "Admin")
        elif isinstance(current_user, str):
            raw = current_user.strip()
            if "(" in raw and raw.endswith(")"):
                parts = raw.rsplit("(", 1)
                self.full_name = parts[0].strip()
                self.role = parts[1].rstrip(")").strip()
            else:
                self.full_name = raw
                self.role = "Admin"
            self.username = self.full_name.lower().replace(" ", "_")
        else:
            self.full_name = "Library Staff"
            self.role = "Admin"
            self.username = "admin"

        self.initials = _compute_initials(self.full_name or self.username or "User")
        role_lower = self.role.strip().lower()
        self.is_student = role_lower == "student"
        self.is_faculty = role_lower in ("faculty", "researcher")
        self.is_staff_patron = role_lower == "staff"
        self.is_guest = role_lower == "guest"
        self.is_patron = self.is_student or self.is_faculty or self.is_staff_patron or self.is_guest
        self.is_librarian = role_lower == "librarian"
        self.is_management = role_lower in ("management", "college management", "dean")
        self.is_it_support = role_lower in ("it support", "it")
        self.is_dba = role_lower in ("database administrator", "dba")
        self.is_auditor = role_lower in ("quality auditor", "qa / auditor", "auditor", "qa")
        self.is_circulation = role_lower == "circulation staff"
        self.is_catalog = role_lower == "catalog manager"
        self.is_admin = not (
            self.is_patron
            or self.is_librarian
            or self.is_management
            or self.is_it_support
            or self.is_dba
            or self.is_auditor
            or self.is_circulation
            or self.is_catalog
        )
        explicit_uid = ctx.auth.get_explicit_circulation_user_id()
        self.can_circulate = (
            self.is_catalog
            or bool(getattr(ctx.audit, "explicit_circulate", False))
            or (self.user_id is not None and explicit_uid is not None and explicit_uid == self.user_id)
        )

        self.setWindowTitle(settings.APP_NAME)
        self.resize(1280, 800)
        self.setMinimumSize(1024, 650)

        # Role-based page access control (Poka-Yoke defense across all stakeholders)
        if self.is_faculty:
            faculty_dash = StudentDashboardWindow(ctx, current_user=current_user)
            faculty_dash.navigate_requested.connect(self.switch_to_page)
            self.pages = [
                ("Dashboard", faculty_dash),
                ("Academic Catalogue", StudentBrowseWindow(ctx, current_user=current_user)),
                ("My Issued Books", StudentLoansWindow(ctx, current_user=current_user)),
                ("My Reservations", StudentReservationsWindow(ctx, current_user=current_user)),
                ("Borrowing History", StudentHistoryWindow(ctx, current_user=current_user)),
                ("My Fines", StudentFinesWindow(ctx, current_user=current_user)),
                ("Notifications", StudentNotificationsWindow(ctx, current_user=current_user)),
                ("My Profile", StudentProfileWindow(ctx, current_user=current_user)),
                ("Settings", StudentSettingsWindow(ctx, current_user=current_user)),
                ("Help", HelpWindow()),
            ]
        elif self.is_patron:
            patron_dash = StudentDashboardWindow(ctx, current_user=current_user)
            patron_dash.navigate_requested.connect(self.switch_to_page)
            self.pages = [
                ("Dashboard", patron_dash),
                ("Browse Books", StudentBrowseWindow(ctx, current_user=current_user)),
                ("My Issued Books", StudentLoansWindow(ctx, current_user=current_user)),
                ("My Reservations", StudentReservationsWindow(ctx, current_user=current_user)),
                ("Borrowing History", StudentHistoryWindow(ctx, current_user=current_user)),
                ("My Fines", StudentFinesWindow(ctx, current_user=current_user)),
                ("Notifications", StudentNotificationsWindow(ctx, current_user=current_user)),
                ("My Profile", StudentProfileWindow(ctx, current_user=current_user)),
                ("Settings", StudentSettingsWindow(ctx, current_user=current_user)),
                ("Help", HelpWindow()),
            ]
        elif self.is_management:
            self.pages = [
                ("Executive Dashboard", ManagementDashboardWindow(ctx)),
                ("Reports", ReportsWindow(ctx)),
                ("Quality Performance", QualityWindow(ctx, read_only=True)),
                ("Search Catalog", SearchWindow(ctx)),
                ("Help", HelpWindow()),
            ]
        elif self.is_it_support:
            self.pages = [
                ("System Monitoring", ITSupportDashboardWindow(ctx)),
                ("Help", HelpWindow()),
            ]
        elif self.is_dba:
            self.pages = [
                ("Database Overview", DBADashboardWindow(ctx)),
                ("Data Consistency", QualityWindow(ctx, read_only=True)),
                ("Help", HelpWindow()),
            ]
        elif self.is_circulation:
            self.pages = [
                ("Dashboard", DashboardWindow(ctx, current_user=self.role)),
                *( [("Issue / Return", CirculationWindow(ctx))] if self.can_circulate else [] ),
                ("Members", MembersWindow(ctx)),
                ("Search", SearchWindow(ctx)),
                ("Help", HelpWindow()),
            ]
        elif self.is_catalog:
            self.pages = [
                ("Dashboard", CatalogDashboardWindow(ctx, current_user=current_user)),
                ("Book Supply Management", CatalogSupplyWindow(ctx)),
                ("Manage Catalogue", CatalogCatalogueWindow(ctx)),
                ("Issue & Return Books", CatalogIssueReturnWindow(ctx)),
                ("Circulation History", LibrarianHistoryWindow(ctx)),
                ("Overdue Books", CatalogOverdueWindow(ctx)),
                ("Fine Management", LibrarianFinesWindow(ctx)),
                ("Data Quality", QualityWindow(ctx)),
                ("Reports", ReportsWindow(ctx)),
                ("Activity History", CatalogActivityWindow(ctx)),
                ("Help", HelpWindow()),
            ]
        elif self.is_auditor:
            self.pages = [
                ("Quality Dashboard", QualityWindow(ctx, read_only=False)),
                ("Reports", ReportsWindow(ctx)),
                ("Inspect Records", SearchWindow(ctx)),
                ("Help", HelpWindow()),
            ]
        elif self.is_librarian:
            self.pages = [
                ("Dashboard", LibrarianDashboardWindow(ctx, current_user=current_user)),
                *( [("Issue & Return Books", CatalogIssueReturnWindow(ctx))] if self.can_circulate else [] ),
                ("Student Search", LibrarianStudentSearchWindow(ctx)),
                ("Book Search", LibrarianBookSearchWindow(ctx)),
                ("Reservations", LibrarianReservationsWindow(ctx)),
                ("Fine Management", LibrarianFinesWindow(ctx)),
                ("Circulation History", LibrarianHistoryWindow(ctx)),
                ("Notifications", LibrarianNotificationsWindow(ctx)),
                ("Reports", ReportsWindow(ctx, role=self.role)),
                ("Help", HelpWindow()),
            ]
        else:
            self.pages = [
                ("Dashboard", DashboardWindow(ctx, current_user=self.role)),
                ("Books", BooksWindow(ctx)),
                ("Physical Copies", PhysicalCopiesWindow(ctx)),
                ("Members", MembersWindow(ctx)),
                *( [("Issue / Return", CirculationWindow(ctx))] if self.can_circulate else [] ),
                ("Search", SearchWindow(ctx)),
                ("Data Quality", QualityWindow(ctx)),
                ("Reports", ReportsWindow(ctx)),
                ("User & Role Management", UsersWindow(ctx)),
                ("Help", HelpWindow()),
            ]

        # Construct Sidebar Container
        sidebar_panel = QWidget()
        sidebar_panel.setObjectName("sidebarPanel")
        sidebar_panel.setFixedWidth(240)
        sidebar_panel.setStyleSheet("background-color: #0f172a;")
        sidebar_layout = QVBoxLayout(sidebar_panel)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)

        # Brand Header
        brand_widget = QWidget()
        brand_widget.setStyleSheet("background-color: #0f172a; border-bottom: 1px solid #1e293b;")
        brand_layout = QHBoxLayout(brand_widget)
        brand_layout.setContentsMargins(18, 14, 18, 12)
        brand_layout.setSpacing(12)

        logo_label = QLabel()
        logo_label.setFixedSize(32, 32)
        logo_label.setPixmap(get_pixmap("logo", color="#14b8a6", size=30, stroke_width=2.4))
        brand_layout.addWidget(logo_label)

        if self.is_student:
            portal_subtitle = "Student Portal"
            avatar_bg = "#16a34a"
            role_color = "#4ade80"
        elif self.is_faculty:
            portal_subtitle = "Faculty Portal"
            avatar_bg = "#7c3aed"
            role_color = "#c084fc"
        elif self.is_staff_patron:
            portal_subtitle = "Staff Portal"
            avatar_bg = "#0891b2"
            role_color = "#22d3ee"
        elif self.is_guest:
            portal_subtitle = "Guest Portal"
            avatar_bg = "#475569"
            role_color = "#cbd5e1"
        elif self.is_librarian:
            portal_subtitle = "Librarian Operations"
            avatar_bg = "#0f766e"
            role_color = "#2dd4bf"
        elif self.is_management:
            portal_subtitle = "Executive Management"
            avatar_bg = "#1d4ed8"
            role_color = "#93c5fd"
        elif self.is_it_support:
            portal_subtitle = "IT Support Console"
            avatar_bg = "#0891b2"
            role_color = "#67e8f9"
        elif self.is_dba:
            portal_subtitle = "Database Admin (DBA)"
            avatar_bg = "#c2410c"
            role_color = "#fdba74"
        elif self.is_auditor:
            portal_subtitle = "TQM Quality Audit"
            avatar_bg = "#be123c"
            role_color = "#fda4af"
        elif self.is_circulation:
            portal_subtitle = "Circulation Desk"
            avatar_bg = "#0284c7"
            role_color = "#38bdf8"
        elif self.is_catalog:
            portal_subtitle = "Catalog & TQM"
            avatar_bg = "#ea580c"
            role_color = "#fb923c"
        else:
            portal_subtitle = "Library System • TQM"
            avatar_bg = "#0d9488"
            role_color = "#2dd4bf"

        titles_layout = QVBoxLayout()
        titles_layout.setSpacing(2)
        app_title = QLabel("LibriQ")
        app_title.setStyleSheet("color: #ffffff; font-size: 14pt; font-weight: 700; letter-spacing: -0.3px;")
        app_sub = QLabel(portal_subtitle)
        app_sub.setStyleSheet("color: #14b8a6; font-size: 8pt; font-weight: 600; text-transform: uppercase;")
        titles_layout.addWidget(app_title)
        titles_layout.addWidget(app_sub)
        brand_layout.addLayout(titles_layout)

        sidebar_layout.addWidget(brand_widget)

        # User Profile Header Card with Initials Avatar & Role Badge
        profile_card = QFrame()
        profile_card.setObjectName("sidebarProfileCard")
        profile_card.setStyleSheet(
            "QFrame#sidebarProfileCard {"
            "  background-color: #1e293b;"
            "  border: 1px solid #334155;"
            "  border-radius: 10px;"
            "}"
        )
        p_layout = QHBoxLayout(profile_card)
        p_layout.setContentsMargins(10, 8, 10, 8)
        p_layout.setSpacing(10)

        avatar_lbl = QLabel(self.initials)
        avatar_lbl.setFixedSize(38, 38)
        avatar_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        avatar_lbl.setStyleSheet(
            f"background-color: {avatar_bg}; color: #ffffff; border-radius: 19px; "
            f"font-weight: 700; font-size: 11pt; border: 1.5px solid rgba(255, 255, 255, 0.25);"
        )
        p_layout.addWidget(avatar_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        u_col = QVBoxLayout()
        u_col.setContentsMargins(0, 0, 0, 0)
        u_col.setSpacing(2)
        display_name = (self.full_name or self.username or "Patron").strip()
        u_name = QLabel(display_name)
        u_name.setStyleSheet("color: #ffffff; font-weight: 700; font-size: 9.5pt;")
        u_name.setToolTip(f"{display_name} (@{self.username})")

        badge_text = "DATABASE ADMIN" if self.is_dba else self.role.upper()
        u_role = QLabel(badge_text)
        u_role.setStyleSheet(
            f"color: {role_color}; font-weight: 700; font-size: 7.5pt; letter-spacing: 0.4px;"
        )
        u_col.addWidget(u_name)
        u_col.addWidget(u_role)
        p_layout.addLayout(u_col, 1)

        profile_container = QWidget()
        pc_layout = QVBoxLayout(profile_container)
        pc_layout.setContentsMargins(12, 6, 12, 6)
        pc_layout.addWidget(profile_card)
        sidebar_layout.addWidget(profile_container)

        # Sidebar Navigation List
        self.sidebar = QListWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setIconSize(QSize(18, 18))
        self.sidebar.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.stack = ContentStack()
        for name, page in self.pages:
            icon_name = _PAGE_ICONS.get(name, "help")
            icon = get_icon(icon_name, color="#cbd5e1", size=18)
            item = QListWidgetItem(icon, f"  {name}")
            self.sidebar.addItem(item)
            self.stack.addWidget(page)
            if hasattr(page, "data_changed"):
                page.data_changed.connect(self.refresh_all)

        sidebar_layout.addWidget(self.sidebar, 1)

        # Bottom System Info in Sidebar
        footer_widget = QWidget()
        footer_widget.setObjectName("sidebarFooter")
        footer_widget.setStyleSheet(
            "QWidget#sidebarFooter {"
            "  background-color: #0f172a;"
            "  border-top: 1px solid #1e293b;"
            "}"
        )
        footer_layout = QVBoxLayout(footer_widget)
        footer_layout.setContentsMargins(14, 10, 14, 10)
        footer_layout.setSpacing(5)

        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        dot = QLabel("●")
        dot.setStyleSheet("color: #10b981; font-size: 8.5pt;")
        status_txt = QLabel("Database Connected")
        status_txt.setStyleSheet("color: #cbd5e1; font-size: 8pt; font-weight: 500;")
        status_row.addWidget(dot)
        status_row.addWidget(status_txt)
        status_row.addStretch()
        footer_layout.addLayout(status_row)

        ver_txt = QLabel(f"v{settings.APP_VERSION} (TQM Edition)")
        ver_txt.setStyleSheet("color: #94a3b8; font-size: 7.5pt;")
        footer_layout.addWidget(ver_txt)

        self.btn_logout = QPushButton("Log Out")
        self.btn_logout.setObjectName("sidebarLogoutBtn")
        self.btn_logout.setFixedHeight(34)
        self.btn_logout.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_logout.setIcon(get_icon("logout", color="#f87171", size=14))
        self.btn_logout.setStyleSheet(
            "QPushButton#sidebarLogoutBtn {"
            "  background-color: #1e293b;"
            "  color: #f1f5f9;"
            "  border: 1px solid #334155;"
            "  border-radius: 6px;"
            "  font-weight: 600;"
            "  font-size: 8.5pt;"
            "  padding: 4px 10px;"
            "}"
            "QPushButton#sidebarLogoutBtn:hover {"
            "  background-color: #2e1065;"
            "  border-color: #ef4444;"
            "  color: #fca5a5;"
            "}"
            "QPushButton#sidebarLogoutBtn:pressed {"
            "  background-color: #7f1d1d;"
            "}"
        )
        self.btn_logout.setToolTip("Sign out of the current session and return to login screen")
        self.btn_logout.clicked.connect(self._trigger_logout)
        footer_layout.addWidget(self.btn_logout)

        sidebar_layout.addWidget(footer_widget)

        # Main Central Layout
        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(sidebar_panel)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self.sidebar.currentRowChanged.connect(self._show_page)
        self.sidebar.setCurrentRow(0)

        # Menu Bar
        file_menu = self.menuBar().addMenu("&File")
        refresh_action = QAction("&Refresh All Data", self)
        refresh_action.setShortcut("F5")
        refresh_action.triggered.connect(self.refresh_all)
        file_menu.addAction(refresh_action)
        file_menu.addSeparator()
        logout_action = QAction("&Log Out", self)
        logout_action.triggered.connect(self._trigger_logout)
        file_menu.addAction(logout_action)
        file_menu.addSeparator()
        exit_action = QAction("E&xit", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        if self.is_admin:
            tools_menu = self.menuBar().addMenu("&Tools")
            backup_action = QAction("Database &Backup and Recovery...", self)
            backup_action.triggered.connect(self.open_backup_dialog)
            tools_menu.addAction(backup_action)

            settings_action = QAction("Library &Policy Settings...", self)
            settings_action.triggered.connect(self.open_settings_dialog)
            tools_menu.addAction(settings_action)
        elif self.is_dba:
            tools_menu = self.menuBar().addMenu("&Tools")
            backup_action = QAction("Database &Backup and Recovery...", self)
            backup_action.triggered.connect(self.open_backup_dialog)
            tools_menu.addAction(backup_action)

        help_menu = self.menuBar().addMenu("&Help")
        about = QAction("About LibriQ", self)
        about.triggered.connect(lambda: show_about(self))
        help_menu.addAction(about)

        # Status Bar
        self.statusBar().showMessage(f"Active Database: {settings.DB_PATH}")

    def open_backup_dialog(self) -> None:
        dlg = BackupRestoreDialog(self, self.ctx)
        dlg.exec()
        self.refresh_all()

    def open_settings_dialog(self) -> None:
        dlg = SettingsDialog(self, self.ctx)
        dlg.settings_updated.connect(self.refresh_all)
        dlg.exec()

    def _trigger_logout(self) -> None:
        """Clear session context immediately and emit logout signal."""
        self.ctx.set_current_session(None)
        self.logout_requested.emit()

    def switch_to_page(self, page_name: str) -> None:
        """Switch navigation to a named page (e.g. from shortcut buttons)."""
        normalized = (page_name or "").strip().lower()
        if normalized in ("issue / return", "issue & return books", "issue book", "return book", "circulation") and not self.can_circulate:
            msg = "Access denied. Only the authorized Catalog Manager can perform routine Book Issue and Return operations."
            self.ctx.audit.log_activity(
                "UNAUTHORIZED_ACCESS",
                f"{msg} (Blocked direct navigation to '{page_name}' by '{self.role}')",
                entity_type="Security",
                entity_ref=PERM_CIRCULATE,
                result="DENIED",
            )
            show_warning(self, "Access Denied", msg)
            return
        if normalized in ("issue book", "return book", "issue / return", "issue & return books"):
            for i, (name, page) in enumerate(self.pages):
                if name.lower() == "issue & return books":
                    self.sidebar.setCurrentRow(i)
                    if hasattr(page, "select_tab") and normalized in ("issue book", "return book"):
                        page.select_tab(normalized)
                    return
        for i, (name, _) in enumerate(self.pages):
            if name.lower() == normalized:
                self.sidebar.setCurrentRow(i)
                break

    def _show_page(self, index: int) -> None:
        if index < 0 or index >= len(self.pages):
            return
        name = self.pages[index][0]
        if name == "Logout":
            self._trigger_logout()
            return
        self.stack.setCurrentIndex(index)
        page = self.pages[index][1]
        if hasattr(page, "refresh"):
            page.refresh()

    def refresh_all(self) -> None:
        """Called after any change so every screen shows consistent data."""
        for _, page in self.pages:
            if hasattr(page, "refresh"):
                page.refresh()
