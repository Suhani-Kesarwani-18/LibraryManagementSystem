"""Notification service: manages user-facing in-app notifications and alerts."""
from __future__ import annotations

from sqlalchemy import func, select

from database.connection import Database
from models.notification import Notification
from services.audit_service import AuditService


class NotificationService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    def create_notification(
        self, user_id: int, title: str, message: str, notification_type: str = "INFO"
    ) -> dict:
        with self.db.session_scope() as session:
            notif = Notification(
                user_id=user_id,
                title=title,
                message=message,
                notification_type=notification_type,
            )
            session.add(notif)
            session.flush()
            return {
                "id": notif.id,
                "user_id": notif.user_id,
                "title": notif.title,
                "message": notif.message,
                "is_read": notif.is_read,
                "notification_type": notif.notification_type,
                "created_at": notif.created_at,
            }

    def list_for_user(self, user_id: int, unread_only: bool = False, limit: int = 100) -> list[dict]:
        with self.db.session_scope() as session:
            stmt = (
                select(Notification)
                .where(Notification.user_id == user_id)
                .order_by(Notification.created_at.desc(), Notification.id.desc())
            )
            if unread_only:
                stmt = stmt.where(Notification.is_read.is_(False))

            out = []
            for n in session.scalars(stmt.limit(limit)).all():
                out.append({
                    "id": n.id,
                    "user_id": n.user_id,
                    "title": n.title,
                    "message": n.message,
                    "is_read": n.is_read,
                    "status": "Read" if n.is_read else "Unread",
                    "notification_type": n.notification_type,
                    "created_at": n.created_at.strftime("%d-%b-%Y %H:%M") if n.created_at else "",
                })
            return out

    def mark_as_read(self, notification_id: int, user_id: int) -> bool:
        with self.db.session_scope() as session:
            notif = session.get(Notification, notification_id)
            if notif and notif.user_id == user_id:
                notif.is_read = True
                return True
            return False

    def mark_all_read(self, user_id: int) -> int:
        with self.db.session_scope() as session:
            stmt = select(Notification).where(Notification.user_id == user_id, Notification.is_read.is_(False))
            unread = session.scalars(stmt).all()
            for n in unread:
                n.is_read = True
            return len(unread)

    def count_unread(self, user_id: int) -> int:
        with self.db.session_scope() as session:
            stmt = select(func.count(Notification.id)).where(
                Notification.user_id == user_id, Notification.is_read.is_(False)
            )
            return int(session.scalar(stmt) or 0)

