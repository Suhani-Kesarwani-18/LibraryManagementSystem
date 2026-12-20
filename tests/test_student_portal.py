"""Tests for Phase 4: Complete Student Portal with all 10 sidebar modules."""
from __future__ import annotations

import pytest

from ui.windows.main_window import MainWindow
from ui.windows.student_browse_window import StudentBrowseWindow
from ui.windows.student_dashboard_window import StudentDashboardWindow
from ui.windows.student_fines_window import StudentFinesWindow
from ui.windows.student_history_window import StudentHistoryWindow
from ui.windows.student_loans_window import StudentLoansWindow
from ui.windows.student_notifications_window import StudentNotificationsWindow
from ui.windows.student_profile_window import StudentProfileWindow
from ui.windows.student_reservations_window import StudentReservationsWindow
from ui.windows.student_settings_window import StudentSettingsWindow


@pytest.fixture()
def student_session(ctx):
    """Registers a student user + member and returns (user, member)."""
    user, member = ctx.auth.register_student(
        full_name="Ananya Sharma",
        email="ananya.sharma@college.edu",
        password="ValidPass123!",
        confirm_password="ValidPass123!",
        phone="9871112233",
    )
    return user, member


def test_student_sidebar_has_all_10_modules(ctx, app, student_session):
    """Verify Student MainWindow has the 9 content modules + single bottom Log Out button (no duplicate Logout)."""
    user, _ = student_session
    win = MainWindow(ctx, current_user=user)

    assert win.is_student is True
    assert win.sidebar.count() == 10

    expected_items = [
        "Dashboard",
        "Browse Books",
        "My Issued Books",
        "My Reservations",
        "Borrowing History",
        "My Fines",
        "Notifications",
        "My Profile",
        "Settings",
        "Help",
    ]

    actual_items = [win.pages[i][0] for i in range(len(win.pages))]
    assert actual_items == expected_items
    assert "Logout" not in actual_items
    assert win.btn_logout.isHidden() is False

    # Verify clicking bottom Log Out button clears session and emits logout_requested
    logout_called = []
    win.logout_requested.connect(lambda: logout_called.append(True))
    win.btn_logout.click()
    assert len(logout_called) == 1
    assert ctx.audit.current_user is None
    win.close()


def test_student_dashboard_kpis(ctx, app, student_session):
    """Verify StudentDashboardWindow displays accurate KPIs for the logged-in student."""
    user, member = student_session
    dash = StudentDashboardWindow(ctx, current_user=user)
    dash.refresh()

    assert dash.card_loans._val_label.text() == "0"
    assert dash.card_overdue._val_label.text() == "0"
    assert dash.card_holds._val_label.text() == "0"
    assert dash.card_fines._val_label.text() == "₹0.00"
    dash.close()


def test_student_browse_and_reserve(ctx, app, student_session, monkeypatch):
    """Verify student catalog browsing and placing hold requests."""
    monkeypatch.setattr("ui.windows.student_browse_window.show_info", lambda *a, **kw: None)
    monkeypatch.setattr("ui.windows.student_browse_window.confirm", lambda *a, **kw: True)

    user, _ = student_session
    book = ctx.books.add_book("Deep Learning", "Ian Goodfellow", "Computer Science", copies=1)

    win = StudentBrowseWindow(ctx, current_user=user)
    win.refresh()

    assert win.table is not None
    # Select first book
    win.table.table.selectRow(0)
    win.reserve_book()

    # Verify reservation created
    holds = ctx.reservations.list_reservations(member_id=win.member_id)
    assert len(holds) == 1
    assert holds[0]["title"] == "Deep Learning"
    win.close()


def test_student_loans_and_privacy_enforcement(ctx, app, student_session):
    """Verify student only sees their own active borrowings."""
    user1, member1 = student_session

    # Another student
    user2, member2 = ctx.auth.register_student(
        full_name="Rishi Patel",
        email="rishi.patel@college.edu",
        password="ValidPass123!",
        confirm_password="ValidPass123!",
    )

    book1 = ctx.books.add_book("Linear Algebra", "Gilbert Strang", "Mathematics", copies=1)
    copy1 = ctx.books.list_copies(book1["id"])[0]

    book2 = ctx.books.add_book("Calculus Early Transcendentals", "James Stewart", "Mathematics", copies=1)
    copy2 = ctx.books.list_copies(book2["id"])[0]

    # Issue book1 to student 1, book2 to student 2
    ctx.circulation.issue_book(copy1["copy_code"], member1.member_code)
    ctx.circulation.issue_book(copy2["copy_code"], member2.member_code)

    # Student 1 loans window
    win1 = StudentLoansWindow(ctx, current_user=user1)
    win1.refresh()

    rows1 = ctx.circulation.history(limit=100)
    assert len(rows1) == 2  # Total in system is 2

    # But win1 table only has 1 (member 1's book)
    assert win1.table.table.rowCount() == 1
    assert "Linear Algebra" in win1.table.table.item(0, 1).text()
    win1.close()


def test_student_reservations_window_cancel(ctx, app, student_session, monkeypatch):
    """Verify student can inspect and cancel active hold requests."""
    monkeypatch.setattr("ui.windows.student_reservations_window.show_info", lambda *a, **kw: None)
    monkeypatch.setattr("ui.windows.student_reservations_window.confirm", lambda *a, **kw: True)

    user, member = student_session
    book = ctx.books.add_book("Discrete Structures", "Seymour Lipschutz", "Mathematics", copies=1)

    ctx.reservations.create_reservation(book["id"], member.id)

    win = StudentReservationsWindow(ctx, current_user=user)
    win.refresh()
    assert win.table.table.rowCount() == 1

    win.table.table.selectRow(0)
    win.cancel_hold()

    holds = ctx.reservations.list_reservations(member_id=member.id)
    assert holds[0]["status"] == "CANCELLED"
    win.close()


def test_student_history_and_fines_windows(ctx, app, student_session):
    """Verify borrowing history and fine ledger windows load cleanly."""
    user, _ = student_session

    hist_win = StudentHistoryWindow(ctx, current_user=user)
    hist_win.refresh()
    assert hist_win.table is not None
    hist_win.close()

    fines_win = StudentFinesWindow(ctx, current_user=user)
    fines_win.refresh()
    assert fines_win.table is not None
    fines_win.close()


def test_student_notifications_window(ctx, app, student_session, monkeypatch):
    """Verify in-app notification inbox, unread counts, and mark as read."""
    monkeypatch.setattr("ui.windows.student_notifications_window.show_info", lambda *a, **kw: None)

    user, _ = student_session
    ctx.notifications.create_notification(
        user_id=user.id,
        title="Due Date Reminder",
        message="Your book is due in 2 days.",
        notification_type="REMINDER",
    )

    notif_win = StudentNotificationsWindow(ctx, current_user=user)
    notif_win.refresh()
    assert notif_win.table.table.rowCount() == 1

    # Mark as read
    notif_win.table.table.selectRow(0)
    notif_win.mark_read()
    assert ctx.notifications.count_unread(user.id) == 0
    notif_win.close()


def test_student_profile_password_change(ctx, app, student_session, monkeypatch):
    """Verify StudentProfileWindow displays profile and handles password updates."""
    monkeypatch.setattr("ui.windows.student_profile_window.show_info", lambda *a, **kw: None)
    monkeypatch.setattr("ui.windows.student_profile_window.show_warning", lambda *a, **kw: None)

    user, _ = student_session
    win = StudentProfileWindow(ctx, current_user=user)
    win.refresh()

    assert win.lbl_name.text() == "Ananya Sharma"
    assert win.lbl_email.text() == "ananya.sharma@college.edu"

    # Change password
    win.txt_current_pw.setText("ValidPass123!")
    win.txt_new_pw.setText("BrandNewPass456#")
    win.txt_confirm_pw.setText("BrandNewPass456#")
    win._change_password()

    # Re-authentication with old password fails
    assert ctx.auth.authenticate(user.username, "ValidPass123!") is None

    # Re-authentication with new password succeeds
    assert ctx.auth.authenticate(user.username, "BrandNewPass456#") is not None
    win.close()


def test_student_settings_window(ctx, app, monkeypatch):
    """Verify StudentSettingsWindow preferences save."""
    monkeypatch.setattr("ui.windows.student_settings_window.show_info", lambda *a, **kw: None)
    win = StudentSettingsWindow(ctx)
    win._save_preferences()
    win.close()

