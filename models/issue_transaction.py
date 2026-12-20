"""A loan of one physical copy to one member (history is never deleted)."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base, now


class IssueTransaction(Base):
    __tablename__ = "issue_transactions"
    __table_args__ = (
        CheckConstraint("due_date >= issue_date", name="ck_txn_due_after_issue"),
        CheckConstraint("returned_date IS NULL OR returned_date >= issue_date", name="ck_txn_return_after_issue"),
        CheckConstraint("fine_amount >= 0", name="ck_txn_fine_nonneg"),
        CheckConstraint("fine_status IN ('UNPAID', 'PAID', 'WAIVED')", name="ck_txn_fine_status"),
        # A copy can have only ONE open (not yet returned) transaction at any time.
        Index("uq_txn_one_open_per_copy", "copy_id", unique=True, sqlite_where=text("returned_date IS NULL")),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # RESTRICT: the database refuses to delete a copy or member that has history.
    copy_id: Mapped[int] = mapped_column(ForeignKey("book_copies.id", ondelete="RESTRICT"), nullable=False, index=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id", ondelete="RESTRICT"), nullable=False, index=True)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    returned_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    fine_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    fine_status: Mapped[str] = mapped_column(String(20), default="UNPAID", nullable=False)
    paid_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    issued_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    returned_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    return_condition: Mapped[str | None] = mapped_column(String(20), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)

    copy: Mapped["BookCopy"] = relationship(back_populates="transactions")  # noqa: F821
    member: Mapped["Member"] = relationship(back_populates="transactions")  # noqa: F821

    @property
    def is_open(self) -> bool:
        return self.returned_date is None
