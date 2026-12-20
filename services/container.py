"""Creates the database and wires every service together (a simple dependency container)."""
from __future__ import annotations

from pathlib import Path

from database.connection import Database
from reports.report_data import ReportData
from services.audit_service import AuditService
from services.auth_service import AuthService
from services.backup_service import BackupService
from services.book_service import BookService
from services.circulation_service import CirculationService
from services.dashboard_service import DashboardService
from services.export_service import ExportService
from services.member_service import MemberService
from services.notification_service import NotificationService
from services.quality_service import QualityService
from services.reservation_service import ReservationService
from services.search_service import SearchService
from services.setting_service import SettingService
from services.supply_service import SupplyService
from services.support_service import SupportService


class AppContext:
    """Holds one instance of each service. The GUI, scripts and tests all use this."""

    def __init__(self, db_path: str | Path | None = None):
        self.db = Database(db_path)
        self.db.create_schema()
        self.audit = AuditService(self.db)
        self.auth = AuthService(self.db, self.audit)
        self.auth.ensure_initial_admin()
        self.books = BookService(self.db, self.audit)
        self.members = MemberService(self.db, self.audit)
        self.circulation = CirculationService(self.db, self.audit)
        self.reservations = ReservationService(self.db, self.audit)
        self.notifications = NotificationService(self.db, self.audit)
        self.search = SearchService(self.db)
        self.quality = QualityService(self.db, self.audit)
        self.backup = BackupService(self.db, self.audit)
        self.supplies = SupplyService(self.db, self.audit)
        self.support = SupportService(self.db, self.audit)
        self.settings_svc = SettingService(self.db, self.audit)
        self.dashboard = DashboardService(self.db, self.audit, self.circulation, self.quality)
        self.report_data = ReportData(self.db, self.search, self.circulation, self.quality, self.audit)
        self.exports = ExportService(self.report_data, self.audit)

    def set_current_user(
        self,
        username: str | None,
        role: str | None = None,
        user_id: int | None = None,
    ) -> None:
        explicit = False
        if user_id is not None:
            raw_explicit = self.settings_svc.get("EXPLICIT_CIRCULATION_USER_ID", "")
            explicit = bool(raw_explicit and str(raw_explicit).strip() == str(user_id))
        self.audit.set_current_user(username, role=role, user_id=user_id, explicit_circulate=explicit)

    def set_current_session(self, user: object | None) -> None:
        explicit = False
        if user is not None:
            uid = user.get("id") if isinstance(user, dict) else getattr(user, "id", None)
            if uid is not None:
                raw_explicit = self.settings_svc.get("EXPLICIT_CIRCULATION_USER_ID", "")
                explicit = bool(raw_explicit and str(raw_explicit).strip() == str(uid))
        self.audit.set_current_session(user, explicit_circulate=explicit)

    def close(self) -> None:
        self.audit.set_current_session(None)
        self.db.dispose()
