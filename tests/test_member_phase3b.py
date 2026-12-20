"""Tests for Phase 3B: Member Management, Member Details Dialog, and Lifecycle."""
from __future__ import annotations

import pytest

from ui.dialogs.member_details_dialog import MemberDetailsDialog
from ui.windows.members_window import MembersWindow
from validators.errors import BusinessRuleError, DuplicateError


def test_member_registration_and_duplicate_prevention(ctx):
    """Verify clean member registration and unique constraints."""
    mem = ctx.members.register_member(
        member_code=None,
        full_name="Aarav Sharma",
        email="aarav.sharma@example.com",
        phone="9876543210",
        member_type="Student",
    )
    assert mem["member_code"].startswith("MEM-")
    assert mem["full_name"] == "Aarav Sharma"
    assert mem["status"] == "ACTIVE"

    # Duplicate email prevention
    with pytest.raises(DuplicateError, match="email address"):
        ctx.members.register_member(
            member_code=None,
            full_name="Another Aarav",
            email="aarav.sharma@example.com",
            phone="9876543211",
            member_type="Student",
        )

    # Duplicate phone prevention
    with pytest.raises(DuplicateError, match="phone number"):
        ctx.members.register_member(
            member_code=None,
            full_name="Different Name",
            email="different@example.com",
            phone="9876543210",
            member_type="Student",
        )


def test_member_activation_deactivation_lifecycle(ctx):
    """Verify deactivation prevents borrowing and activation restores privileges."""
    mem = ctx.members.register_member(
        member_code=None,
        full_name="Priya Patel",
        email="priya.patel@example.com",
        phone="9876543212",
        member_type="Student",
    )
    book = ctx.books.add_book("Python Mastery", "Guido van Rossum", "Computer Science", copies=1)
    copy = ctx.books.list_copies(book["id"])[0]

    # Deactivate
    deactivated = ctx.members.deactivate_member(mem["id"])
    assert deactivated["status"] == "INACTIVE"

    # Borrowing while inactive is blocked
    with pytest.raises(BusinessRuleError, match="only ACTIVE members can borrow"):
        ctx.circulation.issue_book(copy["copy_code"], mem["member_code"])

    # Activate
    activated = ctx.members.activate_member(mem["id"])
    assert activated["status"] == "ACTIVE"

    # Now borrowing succeeds
    loan = ctx.circulation.issue_book(copy["copy_code"], mem["member_code"])
    assert loan["member_code"] == mem["member_code"]

    # Deactivating while books are issued is blocked
    with pytest.raises(BusinessRuleError, match="still has books issued"):
        ctx.members.deactivate_member(mem["id"])


def test_member_summary_and_loans_query(ctx):
    """Verify aggregated loans, overdue statistics, and fine calculation in member summary."""
    mem = ctx.members.register_member(
        member_code=None,
        full_name="Rohan Verma",
        email="rohan.verma@example.com",
        phone="9876543213",
        member_type="Student",
    )
    book = ctx.books.add_book("Discrete Mathematics", "Kenneth Rosen", "Mathematics", copies=2)
    copies = ctx.books.list_copies(book["id"])

    # Initial summary
    summary0 = ctx.members.get_member_summary(mem["id"])
    assert summary0["total_loans"] == 0
    assert summary0["active_loans"] == 0
    assert summary0["total_fines"] == 0.0

    # Issue one book
    ctx.circulation.issue_book(copies[0]["copy_code"], mem["member_code"])

    summary1 = ctx.members.get_member_summary(mem["id"])
    assert summary1["total_loans"] == 1
    assert summary1["active_loans"] == 1
    assert len(summary1["loans"]) == 1
    assert summary1["loans"][0]["copy_code"] == copies[0]["copy_code"]

    # Return book
    ctx.circulation.return_book(copies[0]["copy_code"])

    summary2 = ctx.members.get_member_summary(mem["id"])
    assert summary2["total_loans"] == 1
    assert summary2["active_loans"] == 0


def test_member_details_dialog_rendering(ctx, app):
    """Verify MemberDetailsDialog renders patron data and loans correctly."""
    mem = ctx.members.register_member(
        member_code=None,
        full_name="Sneha Rao",
        email="sneha.rao@example.com",
        phone="9876543214",
        member_type="Faculty",
    )
    summary = ctx.members.get_member_summary(mem["id"])

    dlg = MemberDetailsDialog(None, summary)
    assert dlg.windowTitle() == f"Member Details • {mem['member_code']}"
    assert dlg.member["full_name"] == "Sneha Rao"
    dlg.close()


def test_members_window_ui_integration(ctx, app, monkeypatch):
    """Verify MembersWindow displays rows, filters, and loads details."""
    monkeypatch.setattr("ui.windows.members_window.show_info", lambda *a, **kw: None)
    monkeypatch.setattr("ui.windows.members_window.show_warning", lambda *a, **kw: None)
    monkeypatch.setattr("ui.windows.members_window.confirm", lambda *a, **kw: True)

    win = MembersWindow(ctx)
    win.refresh()
    assert win.table is not None

    # Register member via form
    win.name.setText("Vikram Joshi")
    win.email.setText("vikram.joshi@example.com")
    win.phone.setText("9876543215")
    win.member_type.setCurrentText("Student")
    win._register(confirmed=True)

    win.refresh()
    rows = ctx.search.search_members("Vikram Joshi")
    assert len(rows) == 1

    # Select the row in table
    win.table.table.selectRow(0)
    assert win.name.text() != ""

    win.clear_form()
    assert win.name.text() == ""
    assert win.selected_id is None
    win.close()

