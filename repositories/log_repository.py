"""Database queries for activity logs and quality events."""
from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from models import ActivityLog, QualityEvent, QualitySnapshot


class LogRepository:
    def __init__(self, session: Session):
        self.session = session

    def recent_activities(self, limit: int = 50) -> list[ActivityLog]:
        return list(self.session.scalars(
            select(ActivityLog).order_by(ActivityLog.timestamp.desc(), ActivityLog.id.desc()).limit(limit)))

    def search_activities(
        self,
        keyword: str = "",
        event_type: str = "All",
        user_id: str = "All",
        limit: int = 200,
    ) -> list[ActivityLog]:
        stmt = select(ActivityLog).order_by(ActivityLog.timestamp.desc(), ActivityLog.id.desc())
        kw = (keyword or "").strip()
        if kw:
            stmt = stmt.where(
                or_(
                    ActivityLog.description.icontains(kw, autoescape=True),
                    ActivityLog.entity_ref.icontains(kw, autoescape=True),
                    ActivityLog.user_id.icontains(kw, autoescape=True),
                    ActivityLog.event_type.icontains(kw, autoescape=True),
                )
            )
        if event_type and event_type != "All":
            stmt = stmt.where(ActivityLog.event_type == event_type)
        if user_id and user_id != "All":
            stmt = stmt.where(ActivityLog.user_id == user_id)
        return list(self.session.scalars(stmt.limit(limit)))

    def distinct_activity_event_types(self) -> list[str]:
        return list(self.session.scalars(
            select(ActivityLog.event_type).distinct().order_by(ActivityLog.event_type)
        ))

    def distinct_activity_users(self) -> list[str]:
        rows = self.session.scalars(
            select(ActivityLog.user_id).distinct().where(ActivityLog.user_id.isnot(None))
        )
        return [r for r in rows if r]

    def recent_quality_events(self, limit: int = 200) -> list[QualityEvent]:
        return list(self.session.scalars(
            select(QualityEvent).order_by(QualityEvent.timestamp.desc(), QualityEvent.id.desc()).limit(limit)))

    def quality_event_counts(self) -> dict[str, int]:
        rows = self.session.execute(
            select(QualityEvent.event_type, func.count(QualityEvent.id)).group_by(QualityEvent.event_type)).all()
        return {event_type: int(count) for event_type, count in rows}

    def quality_event_counts_by_entity(self) -> dict[str, int]:
        rows = self.session.execute(
            select(QualityEvent.entity_type, func.count(QualityEvent.id)).group_by(QualityEvent.entity_type)).all()
        return {entity: int(count) for entity, count in rows}

    def snapshots(self) -> list[QualitySnapshot]:
        return list(self.session.scalars(select(QualitySnapshot).order_by(QualitySnapshot.taken_at, QualitySnapshot.id)))
