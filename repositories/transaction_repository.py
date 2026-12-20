"""Database queries for issue/return transactions."""
from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models import Book, BookCopy, IssueTransaction, Member, User
from utils.fines import calculate_fine, calculate_overdue_days


class TransactionRepository:
    def __init__(self, session: Session):
        self.session = session

    def open_for_copy(self, copy_id: int) -> IssueTransaction | None:
        return self.session.scalar(select(IssueTransaction).where(
            IssueTransaction.copy_id == copy_id, IssueTransaction.returned_date.is_(None)))

    def count_open_for_member(self, member_id: int) -> int:
        return int(self.session.scalar(select(func.count(IssueTransaction.id)).where(
            IssueTransaction.member_id == member_id, IssueTransaction.returned_date.is_(None))) or 0)

    def count_for_book(self, book_id: int) -> int:
        """All transactions (open or closed) that involve any copy of the book."""
        return int(self.session.scalar(
            select(func.count(IssueTransaction.id)).join(BookCopy, IssueTransaction.copy_id == BookCopy.id)
            .where(BookCopy.book_id == book_id)) or 0)

    def count_for_member(self, member_id: int) -> int:
        return int(self.session.scalar(select(func.count(IssueTransaction.id)).where(
            IssueTransaction.member_id == member_id)) or 0)

    def rows(self, today: date, open_only: bool = False, overdue_only: bool = False,
             status_filter: str = "All", fine_filter: str = "All", member_id: int | None = None,
             limit: int = 1000) -> list[dict]:
        """Joined, display-ready transaction rows (newest first)."""
        stmt = (select(IssueTransaction, BookCopy, Book, Member)
                .join(BookCopy, IssueTransaction.copy_id == BookCopy.id)
                .join(Book, BookCopy.book_id == Book.id)
                .join(Member, IssueTransaction.member_id == Member.id)
                .order_by(IssueTransaction.issue_date.desc(), IssueTransaction.id.desc()))
        if member_id is not None:
            stmt = stmt.where(IssueTransaction.member_id == member_id)
        if open_only or overdue_only:
            stmt = stmt.where(IssueTransaction.returned_date.is_(None))
        if overdue_only:
            stmt = stmt.where(IssueTransaction.due_date < today)
        user_names = {
            uid: uname for uid, uname in self.session.execute(select(User.id, User.username)).all()
        }
        out: list[dict] = []
        for txn, copy, book, member in self.session.execute(stmt.limit(limit)).all():
            end = txn.returned_date or today
            overdue_days = calculate_overdue_days(txn.due_date, end)
            if txn.returned_date:
                status = "Returned"
                fine = txn.fine_amount
            else:
                status = "Overdue" if overdue_days > 0 else "Issued"
                fine = calculate_fine(overdue_days)       # running fine for an open loan

            # Apply dropdown filters
            if status_filter and status_filter != "All" and status.casefold() != status_filter.casefold():
                continue
            if fine_filter == "With Fine" and fine <= 0:
                continue
            if fine_filter == "No Fine" and fine > 0:
                continue

            ib_uid = txn.issued_by_user_id
            rb_uid = txn.returned_by_user_id
            issued_by_str = f"#{ib_uid} ({user_names.get(ib_uid, 'librarian')})" if ib_uid else "System/Legacy"
            returned_by_str = f"#{rb_uid} ({user_names.get(rb_uid, 'librarian')})" if rb_uid else ""

            out.append({
                "id": txn.id, "copy_code": copy.copy_code, "book_code": book.book_code, "title": book.title,
                "isbn": book.isbn or "", "shelf_location": getattr(book, "shelf_location", "") or "",
                "member_code": member.member_code, "member_name": member.full_name,
                "member_email": member.email, "member_phone": member.phone,
                "issue_date": txn.issue_date, "due_date": txn.due_date, "returned_date": txn.returned_date,
                "overdue_days": overdue_days, "fine": fine, "fine_status": txn.fine_status,
                "paid_date": txn.paid_date, "status": status,
                "return_condition": getattr(txn, "return_condition", "") or ("Good" if txn.returned_date else ""),
                "issued_by_user_id": ib_uid, "returned_by_user_id": rb_uid,
                "issued_by": issued_by_str, "returned_by": returned_by_str,
                "created_at": txn.created_at.strftime("%d-%b-%Y %H:%M") if txn.created_at else "",
            })
        return out

    def for_member(self, member_id: int, today: date | None = None) -> list[dict]:
        """Return all transactions for a specific member."""
        return self.rows(today or date.today(), member_id=member_id)
