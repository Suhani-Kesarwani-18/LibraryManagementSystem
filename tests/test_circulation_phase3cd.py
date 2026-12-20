"""Tests for Phase 3C & 3D: Circulation, Fine Settlement & Waivers, and Reservations Queue."""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from ui.windows.circulation_window import CirculationWindow
from validators.errors import BusinessRuleError


def test_fine_calculation_and_settlement(ctx):
    """Verify overdue fine calculation, settlement as PAID, and duplicate payment prevention."""
    book = ctx.books.add_book("Database Internals", "Alex Petrov", "Computer Science", copies=1)
    copy = ctx.books.list_copies(book["id"])[0]
    member = ctx.members.register_member("MEM-00091", "Kavya Menon", "kavya@example.com", "9123456780", "Student")

    # Issue with an issue date 25 days in the past (standard loan 14 days -> 11 days overdue)
    past_issue = date.today() - timedelta(days=25)
    loan = ctx.circulation.issue_book(copy["copy_code"], member["member_code"], issue_date=past_issue, loan_days=14)

    # Return book today
    ret = ctx.circulation.return_book(copy["copy_code"], return_date=date.today())
    assert ret["overdue_days"] == 11
    assert ret["fine"] > 0

    # Verify fine appears in list_fines
    fines = ctx.circulation.list_fines(status_filter="UNPAID")
    match = [f for f in fines if f["id"] == loan["transaction_id"]]
    assert len(match) == 1
    assert match[0]["fine_status"] == "UNPAID"

    # Pay fine
    paid = ctx.circulation.pay_fine(loan["transaction_id"])
    assert paid["fine_status"] == "PAID"
    assert paid["paid_date"] == date.today()

    # Second payment is rejected
    with pytest.raises(BusinessRuleError, match="already been paid"):
        ctx.circulation.pay_fine(loan["transaction_id"])

    # Cannot waive an already paid fine
    with pytest.raises(BusinessRuleError, match="Paid fines cannot be waived"):
        ctx.circulation.waive_fine(loan["transaction_id"], "Test waive")


def test_fine_waiver(ctx):
    """Verify fine waiver workflow and audit log reason."""
    book = ctx.books.add_book("Operating Systems", "Andrew Tanenbaum", "Computer Science", copies=1)
    copy = ctx.books.list_copies(book["id"])[0]
    member = ctx.members.register_member("MEM-00092", "Arjun Nair", "arjun@example.com", "9123456781", "Student")

    past_issue = date.today() - timedelta(days=20)
    loan = ctx.circulation.issue_book(copy["copy_code"], member["member_code"], issue_date=past_issue, loan_days=14)
    ctx.circulation.return_book(copy["copy_code"], return_date=date.today())

    # Waive the fine
    waived = ctx.circulation.waive_fine(loan["transaction_id"], "Medical exemption verified")
    assert waived["fine_status"] == "WAIVED"
    assert waived["reason"] == "Medical exemption verified"

    # Cannot re-waive
    with pytest.raises(BusinessRuleError, match="already waived"):
        ctx.circulation.waive_fine(loan["transaction_id"], "Duplicate")


def test_reservation_lifecycle_and_duplicate_prevention(ctx):
    """Verify reservation creation, queue lookup, notification, fulfillment, and duplicate block."""
    book = ctx.books.add_book("Compilers: Principles, Techniques", "Aho & Ullman", "Computer Science", copies=1)
    member1 = ctx.members.register_member("MEM-00093", "Meera Sen", "meera@example.com", "9123456782", "Student")
    member2 = ctx.members.register_member("MEM-00094", "Dev Kapoor", "dev@example.com", "9123456783", "Student")

    # Member 1 places a reservation
    res1 = ctx.reservations.create_reservation(book["id"], member1["id"])
    assert res1["status"] == "PENDING"
    assert res1["title"] == "Compilers: Principles, Techniques"

    # Duplicate reservation by member 1 for the same book is blocked
    with pytest.raises(BusinessRuleError, match="already exists"):
        ctx.reservations.create_reservation(book["id"], member1["id"])

    # Member 2 can reserve the same book (forms queue)
    res2 = ctx.reservations.create_reservation(book["id"], member2["id"])
    assert res2["status"] == "PENDING"

    # Member 1 is notified
    notified = ctx.reservations.notify_reservation(res1["id"])
    assert notified["status"] == "NOTIFIED"

    # Member 1 borrows / fulfills
    fulfilled = ctx.reservations.fulfill_reservation(res1["id"])
    assert fulfilled["status"] == "FULFILLED"

    # Member 2 cancels their reservation
    cancelled = ctx.reservations.cancel_reservation(res2["id"], member_id=member2["id"])
    assert cancelled["status"] == "CANCELLED"


def test_circulation_window_tabs_integration(ctx, app, monkeypatch):
    """Verify CirculationWindow loads all 5 tabs and refreshes cleanly."""
    monkeypatch.setattr("ui.windows.circulation_window.show_info", lambda *a, **kw: None)
    monkeypatch.setattr("ui.windows.circulation_window.confirm", lambda *a, **kw: True)

    win = CirculationWindow(ctx)
    win.refresh()

    assert win.tabs.count() == 5
    assert win.tabs.tabText(0) == "Active Loans"
    assert win.tabs.tabText(1) == "Overdue Loans"
    assert win.tabs.tabText(2) == "Full Loan History"
    assert win.tabs.tabText(3) == "Fine Management"
    assert win.tabs.tabText(4) == "Reservations Queue"

    assert win.fines_table is not None
    assert win.reservations_table is not None
    win.close()

