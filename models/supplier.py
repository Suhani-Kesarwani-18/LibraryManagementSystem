"""External book supplier and traceable book supply / stock verification models."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from models.base import Base, now


class Supplier(Base):
    __tablename__ = "suppliers"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_supplier_name_not_blank"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    supplier_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)  # SUP-00001
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    name_norm: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    contact_number: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    address: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now, nullable=False)

    supplies: Mapped[list["BookSupply"]] = relationship(back_populates="supplier")

    def __repr__(self) -> str:
        return f"<Supplier {self.supplier_code} {self.name!r}>"


class BookSupply(Base):
    __tablename__ = "book_supplies"
    __table_args__ = (
        CheckConstraint("status IN ('DRAFT','VERIFIED')", name="ck_supply_status"),
        CheckConstraint("length(trim(invoice_number)) > 0", name="ck_supply_invoice_not_blank"),
        Index("uq_supply_supplier_invoice", "supplier_id", "invoice_number_norm", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    supply_code: Mapped[str] = mapped_column(String(25), unique=True, nullable=False)  # SUPP-00001
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True)
    invoice_number: Mapped[str] = mapped_column(String(60), nullable=False)
    invoice_number_norm: Mapped[str] = mapped_column(String(60), nullable=False)
    po_number: Mapped[str | None] = mapped_column(String(60), nullable=True)
    date_received: Mapped[date] = mapped_column(Date, nullable=False)
    date_recorded: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    received_by_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="DRAFT")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now, nullable=False)

    supplier: Mapped["Supplier"] = relationship(back_populates="supplies")
    items: Mapped[list["BookSupplyItem"]] = relationship(back_populates="supply", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<BookSupply {self.supply_code} {self.status}>"


class BookSupplyItem(Base):
    __tablename__ = "book_supply_items"
    __table_args__ = (
        CheckConstraint("quantity_received >= 1", name="ck_supply_qty_pos"),
        CheckConstraint("cost_per_copy IS NULL OR cost_per_copy >= 0", name="ck_supply_cost_nonneg"),
        CheckConstraint("total_cost IS NULL OR total_cost >= 0", name="ck_supply_total_nonneg"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    supply_id: Mapped[int] = mapped_column(ForeignKey("book_supplies.id", ondelete="CASCADE"), nullable=False, index=True)
    book_id: Mapped[int | None] = mapped_column(ForeignKey("books.id", ondelete="SET NULL"), nullable=True, index=True)
    book_title: Mapped[str] = mapped_column(String(300), nullable=False)
    isbn: Mapped[str | None] = mapped_column(String(13), nullable=True)
    author: Mapped[str] = mapped_column(String(200), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(200), nullable=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    edition: Mapped[str | None] = mapped_column(String(50), nullable=True)
    publication_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    language: Mapped[str] = mapped_column(String(40), nullable=False, default="English")
    quantity_received: Mapped[int] = mapped_column(Integer, nullable=False)
    cost_per_copy: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    total_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    shelf_location: Mapped[str | None] = mapped_column(String(50), nullable=True)
    rack_number: Mapped[str | None] = mapped_column(String(50), nullable=True)

    supply: Mapped["BookSupply"] = relationship(back_populates="items")
