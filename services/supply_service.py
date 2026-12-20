"""Business logic for External Book Suppliers and Verified Book Supply Receipts."""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from config import settings
from database.connection import Database
from models import Book, BookCopy, BookSupply, BookSupplyItem, Supplier, User
from models.base import now
from repositories.book_repository import BookRepository
from services.audit_service import AuditService
from services.permissions import (
    PERM_MANAGE_SUPPLIERS,
    PERM_MANAGE_SUPPLIES,
    PERM_VERIFY_SUPPLIES,
    enforce_permission,
)
from utils.text import normalize_for_match
from validators import rules
from validators.errors import BusinessRuleError, DuplicateError, FieldError, ValidationError
from validators.isbn import canonicalize_isbn


def _supplier_to_dict(s: Supplier, total_supplies: int = 0) -> dict:
    return {
        "id": s.id,
        "supplier_code": s.supplier_code,
        "name": s.name,
        "contact_number": s.contact_number,
        "email": s.email,
        "address": s.address or "",
        "is_active": bool(s.is_active),
        "status": "ACTIVE" if s.is_active else "INACTIVE",
        "total_supplies": total_supplies,
        "created_at": s.created_at.strftime("%d-%b-%Y") if s.created_at else "",
    }


def _supply_item_to_dict(item: BookSupplyItem) -> dict:
    return {
        "id": item.id,
        "supply_id": item.supply_id,
        "book_id": item.book_id,
        "book_title": item.book_title,
        "isbn": item.isbn or "",
        "author": item.author,
        "publisher": item.publisher or "",
        "category": item.category,
        "edition": item.edition or "",
        "publication_year": item.publication_year or "",
        "language": item.language or "English",
        "quantity_received": item.quantity_received,
        "cost_per_copy": float(item.cost_per_copy) if item.cost_per_copy is not None else None,
        "total_cost": float(item.total_cost) if item.total_cost is not None else None,
        "shelf_location": item.shelf_location or "",
        "rack_number": item.rack_number or "",
    }


class SupplyService:
    """Manages external book suppliers, supply receipts, verification, and atomic stock ingestion."""

    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    # ---- suppliers -----------------------------------------------------------
    def _validate_supplier(self, name: str, contact_number: str, email: str, address: str) -> tuple[str, str, str, str]:
        errors: dict[str, str] = {}
        clean_name = clean_phone = clean_email = clean_addr = ""
        try:
            clean_name = rules.required_text(name, "Supplier name", 150)
        except FieldError as exc:
            errors["name"] = str(exc)
        try:
            digits = re.sub(r"\D", "", str(contact_number or ""))
            if len(digits) < 7 or len(digits) > 15:
                raise FieldError("Contact number must contain 7 to 15 digits.")
            clean_phone = digits
        except FieldError as exc:
            errors["contact_number"] = str(exc)
        try:
            clean_email = rules.email_address(email)
        except FieldError as exc:
            errors["email"] = str(exc)
        try:
            clean_addr = rules.optional_text(address, "Address", 500) or ""
        except FieldError as exc:
            errors["address"] = str(exc)
        if errors:
            self.audit.record_validation_failure("Supplier", errors)
            raise ValidationError(errors)
        return clean_name, clean_phone, clean_email, clean_addr

    def list_suppliers(self, query: str = "", active_only: bool = False) -> list[dict]:
        q = (query or "").strip().lower()
        with self.db.session_scope() as session:
            counts = dict(
                session.execute(select(BookSupply.supplier_id, func.count(BookSupply.id)).group_by(BookSupply.supplier_id)).all()
            )
            stmt = select(Supplier).order_by(Supplier.name)
            if active_only:
                stmt = stmt.where(Supplier.is_active == True)
            out = []
            for s in session.scalars(stmt).all():
                if q and not (
                    q in s.supplier_code.lower()
                    or q in s.name.lower()
                    or q in s.email.lower()
                    or q in s.contact_number.lower()
                ):
                    continue
                out.append(_supplier_to_dict(s, int(counts.get(s.id, 0))))
            return out

    def create_supplier(self, name: str, contact_number: str, email: str, address: str = "") -> dict:
        enforce_permission(self.audit, PERM_MANAGE_SUPPLIERS, "create_supplier")
        clean_name, clean_phone, clean_email, clean_addr = self._validate_supplier(name, contact_number, email, address)
        with self.db.session_scope() as session:
            norm = normalize_for_match(clean_name)
            dup = session.scalar(
                select(Supplier).where((Supplier.name_norm == norm) | (func.lower(Supplier.email) == clean_email.lower()))
            )
            if dup is not None:
                msg = f"Supplier '{dup.name}' ({dup.email}) already exists as {dup.supplier_code}."
                self.audit.record_quality_event("DUPLICATE_PREVENTED", "Supplier", msg, "name", "DUPLICATE_SUPPLIER")
                raise DuplicateError(msg, "name", [_supplier_to_dict(dup)])
            last = session.scalar(select(func.max(Supplier.supplier_code)))
            num = int(last.split("-")[1]) + 1 if last else 1
            code = f"SUP-{num:05d}"
            sup = Supplier(
                supplier_code=code,
                name=clean_name,
                name_norm=norm,
                contact_number=clean_phone,
                email=clean_email,
                address=clean_addr,
                is_active=True,
            )
            session.add(sup)
            session.flush()
            AuditService.add_activity(
                session, "SUPPLIER_CREATED", f"Supplier '{clean_name}' ({code}) registered", "Supplier", code
            )
            return _supplier_to_dict(sup, 0)

    def update_supplier(
        self, supplier_id: int, name: str, contact_number: str, email: str, address: str = "", is_active: bool = True
    ) -> dict:
        enforce_permission(self.audit, PERM_MANAGE_SUPPLIERS, "update_supplier")
        clean_name, clean_phone, clean_email, clean_addr = self._validate_supplier(name, contact_number, email, address)
        with self.db.session_scope() as session:
            sup = session.get(Supplier, supplier_id)
            if sup is None:
                raise BusinessRuleError("Supplier record not found.", "SUPPLIER_NOT_FOUND")
            norm = normalize_for_match(clean_name)
            other = session.scalar(
                select(Supplier).where(
                    Supplier.id != supplier_id,
                    (Supplier.name_norm == norm) | (func.lower(Supplier.email) == clean_email.lower()),
                )
            )
            if other is not None:
                raise DuplicateError(f"Another supplier ({other.supplier_code}) already uses this name or email.", "name")
            sup.name = clean_name
            sup.name_norm = norm
            sup.contact_number = clean_phone
            sup.email = clean_email
            sup.address = clean_addr
            sup.is_active = bool(is_active)
            session.flush()
            AuditService.add_activity(
                session, "SUPPLIER_UPDATED", f"Supplier '{sup.name}' ({sup.supplier_code}) updated", "Supplier", sup.supplier_code
            )
            return _supplier_to_dict(sup)

    # ---- supplies & verified stock ingestion ---------------------------------
    def _clean_decimal(self, value: object) -> Decimal | None:
        if value is None or str(value).strip() == "":
            return None
        try:
            d = Decimal(str(value).strip())
        except (InvalidOperation, ValueError) as exc:
            raise ValidationError({"cost": "Cost must be a valid non-negative number."}) from exc
        if d < 0:
            raise ValidationError({"cost": "Cost cannot be negative."})
        return d

    def record_supply(
        self,
        supplier_id: int,
        invoice_number: str,
        date_received: date,
        items: list[dict],
        po_number: str | None = None,
        remarks: str | None = None,
        verify_now: bool = False,
        today: date | None = None,
    ) -> dict:
        """Record an incoming book supply (DRAFT by default: stock does NOT increase until verified)."""
        enforce_permission(self.audit, PERM_MANAGE_SUPPLIES, "record_supply")
        today = today or date.today()
        inv = (invoice_number or "").strip()
        errors: dict[str, str] = {}
        if not inv:
            errors["invoice_number"] = "Invoice number is required."
        if date_received is None or date_received > today:
            errors["date_received"] = "Date received cannot be in the future."
        if not items:
            errors["items"] = "At least one supplied book item is required."
        if errors:
            self.audit.record_validation_failure("BookSupply", errors)
            raise ValidationError(errors)

        cleaned_items: list[dict] = []
        for idx, raw in enumerate(items, start=1):
            item_errs: dict[str, str] = {}
            title = (raw.get("book_title") or "").strip()
            author = (raw.get("author") or "").strip()
            cat = (raw.get("category") or "").strip()
            if not title:
                item_errs[f"item_{idx}_title"] = "Book title is required."
            if not author:
                item_errs[f"item_{idx}_author"] = "Author is required."
            if cat not in settings.BOOK_CATEGORIES:
                item_errs[f"item_{idx}_category"] = f"Category '{cat}' must be a valid library category."
            try:
                qty = int(raw.get("quantity_received") or 0)
                if qty < 1 or qty > settings.MAX_COPIES_PER_ADD:
                    item_errs[f"item_{idx}_qty"] = f"Quantity must be between 1 and {settings.MAX_COPIES_PER_ADD}."
            except (TypeError, ValueError):
                qty = 0
                item_errs[f"item_{idx}_qty"] = "Quantity must be a whole number."
            isbn_raw = (raw.get("isbn") or "").strip()
            isbn_canon: str | None = None
            if isbn_raw:
                try:
                    isbn_canon = canonicalize_isbn(isbn_raw)
                except FieldError as exc:
                    item_errs[f"item_{idx}_isbn"] = str(exc)
            pub_year_raw = raw.get("publication_year")
            pub_year: int | None = None
            if pub_year_raw not in (None, ""):
                try:
                    pub_year = rules.publication_year(pub_year_raw, today)
                except FieldError as exc:
                    item_errs[f"item_{idx}_year"] = str(exc)
            cost_copy = self._clean_decimal(raw.get("cost_per_copy"))
            total_cost = self._clean_decimal(raw.get("total_cost"))
            if cost_copy is not None and total_cost is None:
                total_cost = cost_copy * qty
            if item_errs:
                self.audit.record_validation_failure("BookSupplyItem", item_errs)
                raise ValidationError(item_errs)
            cleaned_items.append({
                "book_title": title,
                "isbn": isbn_canon,
                "author": author,
                "publisher": (raw.get("publisher") or "").strip() or None,
                "category": cat,
                "edition": (raw.get("edition") or "").strip() or None,
                "publication_year": pub_year,
                "language": (raw.get("language") or "English").strip() or "English",
                "quantity_received": qty,
                "cost_per_copy": cost_copy,
                "total_cost": total_cost,
                "shelf_location": (raw.get("shelf_location") or "").strip() or None,
                "rack_number": (raw.get("rack_number") or "").strip() or None,
            })

        try:
            with self.db.session_scope() as session:
                sup = session.get(Supplier, supplier_id)
                if sup is None:
                    raise BusinessRuleError("Selected supplier does not exist.", "SUPPLIER_NOT_FOUND")
                inv_norm = inv.upper()
                dup = session.scalar(
                    select(BookSupply).where(
                        BookSupply.supplier_id == supplier_id,
                        BookSupply.invoice_number_norm == inv_norm,
                    )
                )
                if dup is not None:
                    msg = f"Duplicate supply blocked: invoice '{inv}' was already recorded for '{sup.name}' ({dup.supply_code})."
                    self.audit.record_quality_event("DUPLICATE_PREVENTED", "BookSupply", msg, "invoice_number", "DUPLICATE_SUPPLY")
                    raise DuplicateError(msg, "invoice_number")

                last = session.scalar(select(func.max(BookSupply.supply_code)))
                num = int(last.split("-")[1]) + 1 if last else 1
                code = f"SUPP-{num:05d}"
                supply = BookSupply(
                    supply_code=code,
                    supplier_id=supplier_id,
                    invoice_number=inv,
                    invoice_number_norm=inv_norm,
                    po_number=(po_number or "").strip() or None,
                    date_received=date_received,
                    date_recorded=today,
                    received_by_user_id=self.audit.current_user_id,
                    status="DRAFT",
                    remarks=(remarks or "").strip() or None,
                )
                session.add(supply)
                session.flush()
                for ci in cleaned_items:
                    session.add(BookSupplyItem(supply_id=supply.id, **ci))
                session.flush()
                AuditService.add_activity(
                    session,
                    "SUPPLY_RECORDED",
                    f"Supply {code} (Invoice {inv}) from '{sup.name}' saved as DRAFT ({sum(i['quantity_received'] for i in cleaned_items)} copies awaiting verification)",
                    "BookSupply",
                    code,
                )
                supply_id = supply.id
        except IntegrityError as exc:
            self.audit.record_quality_event("INTEGRITY_VIOLATION", "BookSupply", str(exc.orig), None, "DB_CONSTRAINT")
            raise DuplicateError("Duplicate supply invoice detected by database constraint.") from exc

        if verify_now:
            return self.verify_supply(supply_id)
        return self.get_supply(supply_id)  # type: ignore[return-value]

    def verify_supply(self, supply_id: int) -> dict:
        """Verify received supply and atomically add physical copies to library inventory & catalogue."""
        enforce_permission(self.audit, PERM_VERIFY_SUPPLIES, "verify_supply")
        with self.db.session_scope() as session:
            supply = session.get(BookSupply, supply_id)
            if supply is None:
                raise BusinessRuleError("Supply record not found.", "SUPPLY_NOT_FOUND")
            if supply.status == "VERIFIED":
                raise BusinessRuleError(
                    f"Supply '{supply.supply_code}' is already verified and stocked.", "SUPPLY_ALREADY_VERIFIED"
                )
            repo = BookRepository(session)
            total_added = 0
            book_codes_touched: list[str] = []
            for item in supply.items:
                book: Book | None = None
                if item.book_id:
                    book = repo.get(item.book_id)
                if book is None and item.isbn:
                    book = repo.get_by_isbn(item.isbn)
                if book is None:
                    same = repo.find_same_title_author(item.book_title, item.author)
                    if same:
                        book = same[0]
                if book is None:
                    book = Book(
                        book_code=repo.next_code(),
                        isbn=item.isbn,
                        title=item.book_title,
                        author=item.author,
                        title_norm=normalize_for_match(item.book_title),
                        author_norm=normalize_for_match(item.author),
                        publisher=item.publisher,
                        category=item.category,
                        publication_year=item.publication_year,
                        edition=item.edition,
                        language=item.language or "English",
                        shelf_location=item.shelf_location,
                        rack_number=item.rack_number,
                        book_status="ACTIVE",
                    )
                    session.add(book)
                    session.flush()
                else:
                    if not book.shelf_location and item.shelf_location:
                        book.shelf_location = item.shelf_location
                    if not book.rack_number and item.rack_number:
                        book.rack_number = item.rack_number
                    if book.book_status == "ARCHIVED":
                        book.book_status = "ACTIVE"

                item.book_id = book.id
                book_codes_touched.append(book.book_code)
                for _ in range(item.quantity_received):
                    session.add(BookCopy(book_id=book.id, copy_code=repo.next_copy_code(book), status="AVAILABLE", condition="New"))
                    session.flush()
                    total_added += 1

            supply.status = "VERIFIED"
            supply.verified_at = now()
            AuditService.add_activity(
                session,
                "SUPPLY_VERIFIED",
                f"Supply {supply.supply_code} (Invoice {supply.invoice_number}) verified: {total_added} physical copies stocked across {', '.join(dict.fromkeys(book_codes_touched))}",
                "BookSupply",
                supply.supply_code,
            )
            return self._serialize_supply(session, supply)

    def _serialize_supply(self, session, supply: BookSupply) -> dict:
        sup = session.get(Supplier, supply.supplier_id)
        recv_user = session.get(User, supply.received_by_user_id) if supply.received_by_user_id else None
        items = [_supply_item_to_dict(it) for it in supply.items]
        total_qty = sum(it["quantity_received"] for it in items)
        total_cost = sum(float(it["total_cost"] or 0) for it in items)
        return {
            "id": supply.id,
            "supply_code": supply.supply_code,
            "supplier_id": supply.supplier_id,
            "supplier_code": sup.supplier_code if sup else "",
            "supplier_name": sup.name if sup else "",
            "invoice_number": supply.invoice_number,
            "po_number": supply.po_number or "",
            "date_received": supply.date_received,
            "date_recorded": supply.date_recorded,
            "received_by_user_id": supply.received_by_user_id,
            "received_by": f"#{recv_user.id} ({recv_user.username})" if recv_user else "System",
            "status": supply.status,
            "verified_at": supply.verified_at.strftime("%d-%b-%Y %H:%M") if supply.verified_at else "",
            "remarks": supply.remarks or "",
            "total_quantity": total_qty,
            "total_cost": round(total_cost, 2),
            "book_titles": ", ".join(it["book_title"] for it in items),
            "items": items,
        }

    def get_supply(self, supply_id: int) -> dict | None:
        with self.db.session_scope() as session:
            s = session.get(BookSupply, supply_id)
            return self._serialize_supply(session, s) if s else None

    def list_supplies(
        self,
        query: str = "",
        status: str = "All",
        supplier_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[dict]:
        q = (query or "").strip().lower()
        st = (status or "All").strip().upper()
        with self.db.session_scope() as session:
            stmt = select(BookSupply).order_by(BookSupply.date_received.desc(), BookSupply.id.desc())
            if supplier_id is not None:
                stmt = stmt.where(BookSupply.supplier_id == supplier_id)
            if st != "ALL":
                stmt = stmt.where(BookSupply.status == st)
            if date_from is not None:
                stmt = stmt.where(BookSupply.date_received >= date_from)
            if date_to is not None:
                stmt = stmt.where(BookSupply.date_received <= date_to)
            out = []
            for s in session.scalars(stmt).all():
                d = self._serialize_supply(session, s)
                if q and not (
                    q in d["supply_code"].lower()
                    or q in d["supplier_name"].lower()
                    or q in d["invoice_number"].lower()
                    or q in d["book_titles"].lower()
                ):
                    continue
                out.append(d)
            return out

    def recent_received_items(self, limit: int = 50) -> list[dict]:
        with self.db.session_scope() as session:
            stmt = (
                select(BookSupplyItem, BookSupply, Supplier)
                .join(BookSupply, BookSupplyItem.supply_id == BookSupply.id)
                .join(Supplier, BookSupply.supplier_id == Supplier.id)
                .where(BookSupply.status == "VERIFIED")
                .order_by(BookSupply.date_received.desc(), BookSupplyItem.id.desc())
                .limit(limit)
            )
            out = []
            for item, sup_doc, sup in session.execute(stmt).all():
                out.append({
                    "supply_code": sup_doc.supply_code,
                    "invoice_number": sup_doc.invoice_number,
                    "supplier_name": sup.name,
                    "date_received": sup_doc.date_received,
                    "book_title": item.book_title,
                    "isbn": item.isbn or "",
                    "author": item.author,
                    "category": item.category,
                    "quantity_received": item.quantity_received,
                    "shelf_location": item.shelf_location or "",
                    "rack_number": item.rack_number or "",
                })
            return out
