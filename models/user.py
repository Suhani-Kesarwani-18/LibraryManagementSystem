"""System user model for library staff authentication and role-based access."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base, now


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_user_username_lower", "username"),
        Index("ix_user_email_lower", "email"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="Librarian")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now, nullable=False)
    last_login: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    member_profile: Mapped["Member | None"] = relationship(back_populates="user", uselist=False)  # noqa: F821
    notifications: Mapped[list["Notification"]] = relationship(  # noqa: F821
        back_populates="user", cascade="all, delete-orphan"
    )

    @property
    def member_id(self) -> int | None:
        """Linked Member primary key when provisioned/repaired/loaded in session."""
        cached = getattr(self, "_linked_member_id", None)
        if cached is not None:
            return cached
        try:
            prof = self.member_profile
            return prof.id if prof is not None else None
        except Exception:
            return None

    def __repr__(self) -> str:
        return f"<User {self.username!r} ({self.role})>"
