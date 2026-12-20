"""One physical copy of a book that can be issued to a member."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base, now


class BookCopy(Base):
    __tablename__ = "book_copies"
    __table_args__ = (
        CheckConstraint("status IN ('AVAILABLE','ISSUED','LOST','WITHDRAWN')", name="ck_copy_status"),
        CheckConstraint("condition IN ('New','Good','Fair','Poor')", name="ck_copy_condition"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), nullable=False, index=True)
    copy_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)   # BK-00001-C01
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="AVAILABLE")
    condition: Mapped[str] = mapped_column(String(10), nullable=False, default="New")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)

    book: Mapped["Book"] = relationship(back_populates="copies")  # noqa: F821
    transactions: Mapped[list["IssueTransaction"]] = relationship(back_populates="copy")  # noqa: F821

    def __repr__(self) -> str:
        return f"<BookCopy {self.copy_code} {self.status}>"
