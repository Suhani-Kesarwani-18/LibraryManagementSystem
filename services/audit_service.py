"""Activity logging and quality-event recording.

Two kinds of records are written here:

* ActivityLog   - what the system DID (book created, book issued, report exported ...).
                  Written inside the same database transaction as the change itself, so
                  a log entry exists if and only if the change was saved.
* QualityEvent  - what the system PREVENTED (duplicate attempt, invalid input ...).
                  Written in its OWN transaction, because the main operation was rolled back.
"""
from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from database.connection import Database
from models import ActivityLog, QualityEvent
from repositories.log_repository import LogRepository

logger = logging.getLogger(__name__)


class AuditService:
    _current_user: str | None = None
    _current_role: str | None = None
    _current_user_id: int | None = None
    _explicit_circulate: bool = False

    def __init__(self, db: Database):
        self.db = db

    @classmethod
    def set_current_user(
        cls,
        username: str | None,
        role: str | None = None,
        user_id: int | None = None,
        explicit_circulate: bool = False,
    ) -> None:
        cls._current_user = username
        cls._current_role = role
        cls._current_user_id = user_id
        cls._explicit_circulate = bool(explicit_circulate)

    @classmethod
    def set_current_session(cls, user: object | None, explicit_circulate: bool = False) -> None:
        if user is None:
            cls.set_current_user(None, None, None, explicit_circulate=False)
            return
        if isinstance(user, dict):
            cls.set_current_user(
                user.get("username"),
                user.get("role"),
                user.get("id"),
                explicit_circulate=explicit_circulate,
            )
        else:
            cls.set_current_user(
                getattr(user, "username", None),
                getattr(user, "role", None),
                getattr(user, "id", None),
                explicit_circulate=explicit_circulate,
            )

    @property
    def current_user(self) -> str | None:
        return self._current_user

    @property
    def current_role(self) -> str | None:
        return self._current_role

    @property
    def current_user_id(self) -> int | None:
        return self._current_user_id

    @property
    def explicit_circulate(self) -> bool:
        return self._explicit_circulate

    # ---- activity log (same transaction as the change) ------------------------
    @staticmethod
    def add_activity(session: Session, event_type: str, description: str,
                     entity_type: str | None = None, entity_ref: str | None = None,
                     user_id: str | None = None, result: str = "SUCCESS") -> None:
        operator = user_id or AuditService._current_user
        session.add(ActivityLog(
            event_type=event_type,
            description=description,
            entity_type=entity_type,
            entity_ref=entity_ref,
            user_id=operator,
            result=result,
        ))
        logger.info("%s | %s | %s | %s | %s", event_type, operator or "-", entity_ref or "-", result, description)

    def log_activity(self, event_type: str, description: str,
                     entity_type: str | None = None, entity_ref: str | None = None,
                     user_id: str | None = None, result: str = "SUCCESS") -> None:
        """Write an activity entry in its own transaction (e.g. report exports)."""
        operator = user_id or self.current_user
        try:
            with self.db.session_scope() as session:
                self.add_activity(session, event_type, description, entity_type, entity_ref, operator, result)
        except Exception:  # logging must never crash the application
            logger.exception("Could not write activity log")

    # ---- quality events (own transaction) --------------------------------------
    def record_quality_event(self, event_type: str, entity_type: str, message: str,
                             field_name: str | None = None, rule_code: str | None = None) -> None:
        try:
            with self.db.session_scope() as session:
                session.add(QualityEvent(event_type=event_type, entity_type=entity_type, message=message,
                                         field_name=field_name, rule_code=rule_code))
            logger.warning("QUALITY %s | %s | %s", event_type, entity_type, message)
        except Exception:
            logger.exception("Could not write quality event")

    def record_validation_failure(self, entity_type: str, errors: dict[str, str]) -> None:
        """One quality event per invalid field."""
        for field, message in errors.items():
            self.record_quality_event("VALIDATION_FAILURE", entity_type, message,
                                      field_name=field, rule_code=f"INVALID_{field.upper()}")

    # ---- reading ---------------------------------------------------------------
    def recent_activities(self, limit: int = 50) -> list[dict]:
        with self.db.session_scope() as session:
            return [{
                "id": a.id,
                "timestamp": a.timestamp,
                "event_type": a.event_type,
                "entity_type": a.entity_type or "",
                "entity_ref": a.entity_ref or "",
                "user_id": a.user_id or "System",
                "result": a.result or "SUCCESS",
                "description": a.description,
            } for a in LogRepository(session).recent_activities(limit)]

    def search_activities(
        self,
        keyword: str = "",
        event_type: str = "All",
        user_id: str = "All",
        limit: int = 200,
    ) -> list[dict]:
        with self.db.session_scope() as session:
            return [{
                "id": a.id,
                "timestamp": a.timestamp,
                "event_type": a.event_type,
                "entity_type": a.entity_type or "",
                "entity_ref": a.entity_ref or "",
                "user_id": a.user_id or "System",
                "result": a.result or "SUCCESS",
                "description": a.description,
            } for a in LogRepository(session).search_activities(keyword, event_type, user_id, limit)]

    def activity_filter_options(self) -> tuple[list[str], list[str]]:
        with self.db.session_scope() as session:
            repo = LogRepository(session)
            events = repo.distinct_activity_event_types()
            users = repo.distinct_activity_users()
            return events, users

    def recent_quality_events(self, limit: int = 200) -> list[dict]:
        with self.db.session_scope() as session:
            return [{"timestamp": e.timestamp, "event_type": e.event_type, "entity_type": e.entity_type,
                     "field_name": e.field_name or "", "rule_code": e.rule_code or "", "message": e.message}
                    for e in LogRepository(session).recent_quality_events(limit)]
