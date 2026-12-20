"""Library member. Members are deactivated, never deleted, so history stays intact."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base, now


class Member(Base):
    __tablename__ = "members"
    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE','INACTIVE','SUSPENDED')", name="ck_member_status"),
        CheckConstraint("member_type IN ('Student','Faculty','Staff','Guest')", name="ck_member_type"),
        CheckConstraint("length(phone) = 10", name="ck_member_phone_len"),
        CheckConstraint("instr(email, '@') > 1", name="ck_member_email_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    member_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)  # MEM-00001
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    name_norm: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)        # stored lower-case
    phone: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)         # 10 digits
    member_type: Mapped[str] = mapped_column(String(20), nullable=False)
    course_branch: Mapped[str | None] = mapped_column(String(80), nullable=True)
    semester: Mapped[str | None] = mapped_column(String(30), nullable=True)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="ACTIVE")
    joined_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now, nullable=False)

    transactions: Mapped[list["IssueTransaction"]] = relationship(back_populates="member")  # noqa: F821
    user: Mapped["User | None"] = relationship(back_populates="member_profile")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Member {self.member_code} {self.full_name!r}>"
