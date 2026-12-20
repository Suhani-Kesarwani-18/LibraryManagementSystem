"""Models for data-quality monitoring.

QualityEvent    - something that was PREVENTED or REJECTED (an attempt), e.g. a duplicate ISBN.
QualitySnapshot - a measured quality score of the data that EXISTS, saved for trend charts.
These two are deliberately separate: prevented attempts never reached the database.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, now

# QualityEvent.event_type values
DUPLICATE_PREVENTED = "DUPLICATE_PREVENTED"
VALIDATION_FAILURE = "VALIDATION_FAILURE"
INVALID_OPERATION = "INVALID_OPERATION"
INTEGRITY_VIOLATION = "INTEGRITY_VIOLATION"
EVENT_TYPES = [DUPLICATE_PREVENTED, VALIDATION_FAILURE, INVALID_OPERATION, INTEGRITY_VIOLATION]


class QualityEvent(Base):
    __tablename__ = "quality_events"
    __table_args__ = (Index("ix_quality_events_type_time", "event_type", "timestamp"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(30), nullable=False)    # Book / Member / Issue / Return
    field_name: Mapped[str | None] = mapped_column(String(40))
    rule_code: Mapped[str | None] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(Text, nullable=False)


class QualitySnapshot(Base):
    __tablename__ = "quality_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    taken_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    total_checked: Mapped[int] = mapped_column(Integer, nullable=False)
    records_passed: Mapped[int] = mapped_column(Integer, nullable=False)
    records_with_issues: Mapped[int] = mapped_column(Integer, nullable=False)
    pass_rate: Mapped[float | None] = mapped_column(Float)                  # NULL when nothing was checked
    breakdown_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)   # labelled demonstration data
