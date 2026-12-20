"""Issue/return rules, fines, history preservation and all-or-nothing behaviour."""
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from models import IssueTransaction
from services.audit_service import AuditService
from validators.errors import BusinessRuleError, ValidationError


def test_issue_marks_copy_issued_and_sets_due_date(ctx, book, member):
    result = ctx.circulation.issue_book("BK-00001-C01", "MEM-00001", date(2026, 10, 1), today=date(2026, 10, 14))
    assert result["due_date"] == date(2026, 10, 15)
    assert [c["copy_code"] for c in ctx.books.available_copies("BK-00001")] == ["BK-00001-C02"]
    assert ctx.books.get_book(book["id"])["available_copies"] == 1


def test_cannot_issue_unavailable_copy(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    other = ctx.members.register_member("MEM-00002", "Ravi Kumar", "ravi@example.com", "9812345678", "Student")
    with pytest.raises(BusinessRuleError) as exc:
        ctx.circulation.issue_book("BK-00001-C01", other["member_code"])
    assert exc.value.rule_code == "COPY_UNAVAILABLE"
    assert len(ctx.circulation.active_loans()) == 1
    assert ctx.quality.prevented_summary()["invalid_operations"] == 1


def test_unknown_member_or_copy_rejected_without_changes(ctx, book, member):
    with pytest.raises(BusinessRuleError):
        ctx.circulation.issue_book("BK-00001-C01", "MEM-77777")
    with pytest.raises(BusinessRuleError):
        ctx.circulation.issue_book("BK-77777-C01", "MEM-00001")
    assert len(ctx.books.available_copies("BK-00001")) == 2
    assert ctx.circulation.history() == []


def test_loan_limit_is_enforced(ctx, member):
    ctx.books.add_book("Many Copies", "Author", "Other", copies=5)
    for n in (1, 2, 3):
        ctx.circulation.issue_book(f"BK-00001-C0{n}", "MEM-00001")
    with pytest.raises(BusinessRuleError) as exc:
        ctx.circulation.issue_book("BK-00001-C04", "MEM-00001")
    assert exc.value.rule_code == "LOAN_LIMIT_REACHED"


def test_issue_date_in_future_is_rejected(ctx, book, member):
    with pytest.raises(ValidationError):
        ctx.circulation.issue_book("BK-00001-C01", "MEM-00001", date(2026, 12, 1), today=date(2026, 10, 14))
    assert ctx.circulation.history() == []


def test_return_restores_availability_and_calculates_fine(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001", date(2026, 9, 1), today=date(2026, 10, 14))   # due 15 Sep
    result = ctx.circulation.return_book("BK-00001-C01", date(2026, 9, 20), today=date(2026, 10, 14))
    assert result["overdue_days"] == 5
    assert result["fine"] == Decimal("10.00")
    assert len(ctx.books.available_copies("BK-00001")) == 2
    assert ctx.circulation.history(today=date(2026, 10, 14))[0]["fine"] == Decimal("10.00")


def test_return_on_due_date_has_no_fine(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001", date(2026, 9, 1), today=date(2026, 10, 14))
    assert ctx.circulation.return_book("BK-00001-C01", date(2026, 9, 15), today=date(2026, 10, 14))["fine"] == Decimal("0.00")


def test_invalid_returns_are_rejected(ctx, book, member):
    with pytest.raises(BusinessRuleError):                       # never issued
        ctx.circulation.return_book("BK-00001-C01")
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001", date(2026, 10, 10), today=date(2026, 10, 14))
    with pytest.raises(ValidationError):                         # before the issue date
        ctx.circulation.return_book("BK-00001-C01", date(2026, 10, 1), today=date(2026, 10, 14))
    with pytest.raises(ValidationError):                         # in the future
        ctx.circulation.return_book("BK-00001-C01", date(2026, 11, 1), today=date(2026, 10, 14))
    assert len(ctx.circulation.active_loans(today=date(2026, 10, 14))) == 1


def test_returning_twice_is_rejected(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    ctx.circulation.return_book("BK-00001-C01")
    with pytest.raises(BusinessRuleError):
        ctx.circulation.return_book("BK-00001-C01")


def test_history_is_preserved_after_return_and_reissue(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    ctx.circulation.return_book("BK-00001-C01")
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    assert len(ctx.circulation.history()) == 2


def test_overdue_list(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001", date(2026, 9, 1), today=date(2026, 10, 14))
    overdue = ctx.circulation.overdue_loans(today=date(2026, 10, 14))
    assert len(overdue) == 1 and overdue[0]["overdue_days"] == 29


def test_failed_issue_leaves_no_partial_update(ctx, book, member, monkeypatch):
    """If any step fails (here: writing the log), the copy status and loan row must not change."""
    def boom(*args, **kwargs):
        raise RuntimeError("simulated failure while logging")
    monkeypatch.setattr(AuditService, "add_activity", staticmethod(boom))
    with pytest.raises(RuntimeError):
        ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    monkeypatch.undo()
    assert len(ctx.books.available_copies("BK-00001")) == 2
    assert ctx.circulation.history() == []


def test_database_allows_only_one_open_loan_per_copy(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    with pytest.raises(IntegrityError):
        with ctx.db.session_scope() as session:
            copy_id = session.execute(
                text("SELECT id FROM book_copies WHERE copy_code='BK-00001-C01'")).scalar_one()
            session.add(IssueTransaction(copy_id=copy_id, member_id=1, issue_date=date(2026, 10, 1),
                                         due_date=date(2026, 10, 15)))


def test_database_refuses_to_delete_a_copy_with_history(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    ctx.circulation.return_book("BK-00001-C01")
    with pytest.raises(IntegrityError):
        with ctx.db.session_scope() as session:
            session.execute(text("DELETE FROM book_copies WHERE copy_code='BK-00001-C01'"))
