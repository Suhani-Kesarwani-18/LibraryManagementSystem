"""Database queries for members."""
from __future__ import annotations

import re

from sqlalchemy import or_, select
from sqlalchemy.orm import Session
from sqlalchemy import func

from config import settings
from models import Member
from utils.text import normalize_for_match


class MemberRepository:
    def __init__(self, session: Session):
        self.session = session

    def get(self, member_id: int) -> Member | None:
        return self.session.get(Member, member_id)

    def get_by_code(self, code: str) -> Member | None:
        return self.session.scalar(select(Member).where(Member.member_code == (code or "").strip().upper()))

    def get_by_email(self, email: str) -> Member | None:
        return self.session.scalar(select(Member).where(Member.email == (email or "").strip().lower()))

    def get_by_phone(self, phone: str) -> Member | None:
        return self.session.scalar(select(Member).where(Member.phone == phone))

    def get_by_user_id(self, user_id: int) -> Member | None:
        return self.session.scalar(select(Member).where(Member.user_id == user_id))

    def find_same_name(self, full_name: str, exclude_id: int | None = None) -> list[Member]:
        stmt = select(Member).where(Member.name_norm == normalize_for_match(full_name))
        if exclude_id is not None:
            stmt = stmt.where(Member.id != exclude_id)
        return list(self.session.scalars(stmt))

    def next_code(self) -> str:
        last = self.session.scalar(select(func.max(Member.member_code)))
        number = int(last.split("-")[1]) + 1 if last else 1
        return f"{settings.MEMBER_CODE_PREFIX}{number:05d}"

    def search(self, text: str = "", member_type: str | None = None, status: str | None = None,
               limit: int = 500) -> list[Member]:
        stmt = select(Member).order_by(Member.full_name)
        text = (text or "").strip()
        if text:
            conds = [
                Member.member_code.icontains(text, autoescape=True),
                Member.full_name.icontains(text, autoescape=True),
                Member.email.icontains(text, autoescape=True),
            ]
            digits = re.sub(r"\D", "", text)
            if len(digits) >= 3:
                conds.append(Member.phone.contains(digits[-10:], autoescape=True))
            stmt = stmt.where(or_(*conds))
        if member_type and member_type != "All":
            stmt = stmt.where(Member.member_type == member_type)
        if status and status != "All":
            stmt = stmt.where(Member.status == status)
        return list(self.session.scalars(stmt.limit(limit)))

    def suggest_search_terms(self, prefix: str, limit: int = 10) -> list[str]:
        p = (prefix or "").strip()
        rows = self.session.execute(
            select(Member.full_name, Member.member_code, Member.email, Member.phone)
            .where(
                or_(
                    Member.full_name.icontains(p, autoescape=True),
                    Member.member_code.icontains(p, autoescape=True),
                    Member.email.icontains(p, autoescape=True),
                    Member.phone.icontains(p, autoescape=True),
                )
            )
            .order_by(Member.full_name).limit(limit)
        ).all()
        out: list[str] = []
        for name, code, email, phone in rows:
            for item in (name, code, email, phone):
                if item and p.lower() in item.lower():
                    out.append(item)
        return list(dict.fromkeys(out))[:limit]

    def suggest_labels(self, prefix: str, limit: int = 10, active_only: bool = False) -> list[str]:
        """'MEM-00001 - Name' labels (used on the Issue screen)."""
        p = (prefix or "").strip()
        stmt = (select(Member.member_code, Member.full_name)
                .where(or_(Member.full_name.icontains(p, autoescape=True), Member.member_code.icontains(p, autoescape=True)))
                .order_by(Member.full_name).limit(limit))
        if active_only:
            stmt = stmt.where(Member.status == "ACTIVE")
        return [f"{code} - {name}" for code, name in self.session.execute(stmt).all()]
