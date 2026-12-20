"""Audit trail of important events (no passwords or unnecessary personal data)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from models.base import Base, now


class ActivityLog(Base):
    __tablename__ = "activity_logs"
    __table_args__ = (Index("ix_activity_time", "timestamp"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)    # e.g. BOOK_CREATED
    entity_type: Mapped[str | None] = mapped_column(String(30))            # Book, Member, ...
    entity_ref: Mapped[str | None] = mapped_column(String(40))             # BK-00001, MEM-00001
    user_id: Mapped[str | None] = mapped_column(String(50), nullable=True) # Operator/User ID
    result: Mapped[str] = mapped_column(String(20), default="SUCCESS", nullable=False) # SUCCESS, FAILED, etc.
    description: Mapped[str] = mapped_column(Text, nullable=False)
