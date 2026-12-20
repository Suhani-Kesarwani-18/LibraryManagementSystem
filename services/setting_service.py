"""Library Settings service: manages dynamic, configurable library policies."""
from __future__ import annotations

import logging

from sqlalchemy import select

from config import settings
from database.connection import Database
from models.setting import LibrarySetting
from services.audit_service import AuditService
from services.permissions import PERM_MANAGE_SETTINGS, enforce_permission
from validators.errors import ValidationError

logger = logging.getLogger(__name__)

DEFAULTS = {
    "LOAN_PERIOD_DAYS": ("14", "Standard borrowing duration in days"),
    "FINE_PER_DAY": ("2.00", "Overdue fine rate per day in Rupees (₹)"),
    "FINE_MAX": ("500.00", "Maximum overdue fine cap per book in Rupees (₹)"),
    "MAX_ACTIVE_LOANS_PER_MEMBER": ("3", "Maximum number of simultaneous active loans per patron"),
    "RESERVATION_HOLD_DAYS": ("3", "Number of days a reserved book remains held for patron collection"),
    "LIBRARY_TIMINGS": ("09:00 AM - 05:00 PM", "Library opening and closing timings"),
    "LIBRARY_NAME": ("LibriQ Central Library", "Institutional name displayed on headers and reports"),
}


class SettingService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit
        self.ensure_defaults()

    def ensure_defaults(self) -> None:
        """Seed default configuration values if they do not exist."""
        with self.db.session_scope() as session:
            existing = {
                s.setting_key: s
                for s in session.scalars(select(LibrarySetting)).all()
            }
            for key, (val, desc) in DEFAULTS.items():
                if key not in existing:
                    row = LibrarySetting(setting_key=key, setting_value=val, description=desc)
                    session.add(row)
                    existing[key] = row
            session.flush()
            self._sync_runtime_map(existing)

    def _sync_runtime_map(self, rows_by_key: dict[str, LibrarySetting]) -> None:
        from decimal import Decimal
        if "LOAN_PERIOD_DAYS" in rows_by_key:
            try:
                settings.LOAN_PERIOD_DAYS = int(rows_by_key["LOAN_PERIOD_DAYS"].setting_value)
            except ValueError:
                pass
        if "FINE_PER_DAY" in rows_by_key:
            try:
                settings.FINE_PER_DAY = Decimal(rows_by_key["FINE_PER_DAY"].setting_value)
            except Exception:
                pass
        if "FINE_MAX" in rows_by_key:
            try:
                settings.FINE_MAX = Decimal(rows_by_key["FINE_MAX"].setting_value)
            except Exception:
                pass
        if "MAX_ACTIVE_LOANS_PER_MEMBER" in rows_by_key:
            try:
                settings.MAX_ACTIVE_LOANS_PER_MEMBER = int(rows_by_key["MAX_ACTIVE_LOANS_PER_MEMBER"].setting_value)
            except ValueError:
                pass
        if "RESERVATION_HOLD_DAYS" in rows_by_key:
            try:
                settings.RESERVATION_HOLD_DAYS = int(rows_by_key["RESERVATION_HOLD_DAYS"].setting_value)
            except ValueError:
                pass
        if "LIBRARY_TIMINGS" in rows_by_key and rows_by_key["LIBRARY_TIMINGS"].setting_value.strip():
            settings.LIBRARY_TIMINGS = rows_by_key["LIBRARY_TIMINGS"].setting_value.strip()
        if "LIBRARY_NAME" in rows_by_key and rows_by_key["LIBRARY_NAME"].setting_value.strip():
            settings.APP_NAME = rows_by_key["LIBRARY_NAME"].setting_value.strip()

    def get(self, key: str, default: str | None = None) -> str:
        with self.db.session_scope() as session:
            stmt = select(LibrarySetting.setting_value).where(LibrarySetting.setting_key == key)
            val = session.scalar(stmt)
            if val is not None:
                return val
            return default if default is not None else DEFAULTS.get(key, ("", ""))[0]

    def get_int(self, key: str, default: int = 14) -> int:
        try:
            return int(self.get(key, str(default)))
        except (ValueError, TypeError):
            return default

    def get_float(self, key: str, default: float = 5.0) -> float:
        try:
            return float(self.get(key, str(default)))
        except (ValueError, TypeError):
            return default

    def set(self, key: str, value: str, description: str | None = None) -> None:
        """Update or create a setting and synchronize active runtime config."""
        enforce_permission(self.audit, PERM_MANAGE_SETTINGS, "update_setting")
        val_str = str(value if value is not None else "").strip()
        if key in ("LOAN_PERIOD_DAYS", "MAX_ACTIVE_LOANS_PER_MEMBER", "RESERVATION_HOLD_DAYS"):
            try:
                num = int(val_str)
            except ValueError as exc:
                raise ValidationError({key: f"{key} must be a positive integer."}) from exc
            if num <= 0:
                raise ValidationError({key: f"{key} must be greater than zero."})
            val_str = str(num)
        elif key in ("FINE_PER_DAY", "FINE_MAX"):
            try:
                fnum = float(val_str)
            except ValueError as exc:
                raise ValidationError({key: f"{key} must be a valid non-negative number."}) from exc
            if fnum < 0:
                raise ValidationError({key: f"{key} cannot be negative."})
        elif key in ("LIBRARY_TIMINGS", "LIBRARY_NAME"):
            if not val_str:
                raise ValidationError({key: f"{key} cannot be empty."})

        with self.db.session_scope() as session:
            stmt = select(LibrarySetting).where(LibrarySetting.setting_key == key)
            setting_row = session.scalar(stmt)
            if setting_row:
                setting_row.setting_value = val_str
                if description:
                    setting_row.description = description
            else:
                setting_row = LibrarySetting(setting_key=key, setting_value=val_str, description=description)
                session.add(setting_row)
            session.flush()

            AuditService.add_activity(
                session,
                "SETTING_CHANGED",
                f"Configuration '{key}' updated to '{val_str}'",
                "Settings",
                key,
            )

        # Synchronize runtime settings object
        if key == "LOAN_PERIOD_DAYS":
            settings.LOAN_PERIOD_DAYS = int(val_str)
        elif key == "FINE_PER_DAY":
            from decimal import Decimal
            settings.FINE_PER_DAY = Decimal(val_str)
        elif key == "FINE_MAX":
            from decimal import Decimal
            settings.FINE_MAX = Decimal(val_str)
        elif key == "MAX_ACTIVE_LOANS_PER_MEMBER":
            settings.MAX_ACTIVE_LOANS_PER_MEMBER = int(val_str)
        elif key == "RESERVATION_HOLD_DAYS":
            settings.RESERVATION_HOLD_DAYS = int(val_str)
        elif key == "LIBRARY_TIMINGS":
            settings.LIBRARY_TIMINGS = val_str
        elif key == "LIBRARY_NAME":
            settings.APP_NAME = val_str

    def get_all(self) -> list[dict]:
        with self.db.session_scope() as session:
            rows = session.scalars(select(LibrarySetting).order_by(LibrarySetting.setting_key)).all()
            return [
                {
                    "key": r.setting_key,
                    "value": r.setting_value,
                    "description": r.description or "",
                    "updated_at": r.updated_at.strftime("%d-%b-%Y %H:%M") if r.updated_at else "",
                }
                for r in rows
            ]
