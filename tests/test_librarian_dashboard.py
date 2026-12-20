"""Complete Librarian Dashboard & Single-Librarian Circulation test suite (17 core scenarios)."""
from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import date, timedelta
from decimal import Decimal

import pytest

from config import settings
from ui.windows.librarian_book_search_window import LibrarianBookSearchWindow
from ui.windows.librarian_dashboard_window import LibrarianDashboardWindow
from ui.windows.librarian_fines_window import LibrarianFinesWindow
from ui.windows.librarian_history_window import LibrarianHistoryWindow
from ui.windows.librarian_issue_window import LibrarianIssueWindow
from ui.windows.librarian_notifications_window import LibrarianNotificationsWindow
from ui.windows.librarian_reservations_window import LibrarianReservationsWindow
from ui.windows.librarian_return_window import LibrarianReturnWindow
from ui.windows.librarian_student_search_window import LibrarianStudentSearchWindow
from ui.windows.main_window import MainWindow
from validators.errors import BusinessRuleError, PermissionDeniedError


def _setup_seed(ctx):
    """Ensure presets plus 2 sample books and 2 students (1 active, 1 inactive)."""
    ctx.auth.ensure_stakeholder_presets()
    admin = ctx.auth.authenticate("admin", "Admin@123")
    librarian = ctx.auth.authenticate("head_librarian", "Lib@123")

    ctx.set_current_session(admin)
    b1 = ctx.books.add_book("Database System Concepts", "Silberschatz", "Computer Science", copies=4, shelf_location="CS-A1")
    b2 = ctx.books.add_book("Clean Code", "Robert Martin", "Computer Science", copies=1, shelf_location="CS-B2")
    s1_user, s1_member = ctx.auth.register_student("Rohan Sharma", "rohan@college.edu", "Pass123!", "Pass123!")
    s2_member = ctx.members.register_member("MEM-09999", "Inactive Student", "inactive@college.edu", "9876543210", "Student", status="INACTIVE")
    return admin, librarian, s1_user, s1_member, s2_member, b1, b2


def test_1_authorized_librarian_login_and_dashboard(ctx, app):
    admin, librarian, _, _, _, b1, _ = _setup_seed(ctx)
    assert librarian is not None
    assert librarian.role == "Librarian"

    ctx.set_current_session(librarian)
    dash = LibrarianDashboardWindow(ctx, current_user=librarian)
    assert len(dash.cards) == 8
    assert int(dash.cards["Total Books"]._value.text()) == 2
    assert int(dash.cards["Available Books"]._value.text()) == 5
    assert dash.lib_name == librarian.full_name
    assert dash.daily_issues_chart._canvas is not None
    assert dash.daily_returns_chart._canvas is not None
    assert dash.monthly_chart._canvas is not None
    assert dash.most_borrowed_chart._canvas is not None
    assert dash.availability_chart._canvas is not None
    dash.close()


def test_2_to_12_librarian_issue_return_rules_fines_copies_and_audits(ctx):
    """Circulation rules tested under Catalog Manager, with Librarian blocked from routine issue/return."""
    admin, librarian, student, mem_active, mem_inactive, b1, b2 = _setup_seed(ctx)
    cm = ctx.auth.ensure_catalog_manager()
    b1_copies = [c["copy_code"] for c in ctx.books.list_copies(b1["id"])]
    b2_copy = ctx.books.list_copies(b2["id"])[0]["copy_code"]

    ctx.set_current_session(cm)
    # 2. Issue book successfully + 11. Available copy updates + 12. Audit log created
    issue_day = date.today() - timedelta(days=20)
    issued = ctx.circulation.issue_book(b2_copy, mem_active.member_code, issue_date=issue_day)
    assert issued["issued_by_user_id"] == cm.id
    assert ctx.books.get_book(b2["id"])["available_copies"] == 0

    # 4. Issue unavailable book
    with pytest.raises(BusinessRuleError) as exc_unavail:
        ctx.circulation.issue_book(b2_copy, mem_active.member_code)
    assert exc_unavail.value.rule_code == "COPY_UNAVAILABLE"

    # 5. Issue book to inactive student
    with pytest.raises(BusinessRuleError) as exc_inact:
        ctx.circulation.issue_book(b1_copies[0], mem_inactive["member_code"])
    assert exc_inact.value.rule_code == "MEMBER_NOT_ACTIVE"

    # 6. Exceed borrowing limit (already holds 1 from b2_copy; issue 2 from b1 -> 3 max -> 4th fails)
    ctx.circulation.issue_book(b1_copies[0], mem_active.member_code)
    ctx.circulation.issue_book(b1_copies[1], mem_active.member_code)
    with pytest.raises(BusinessRuleError) as exc_limit:
        ctx.circulation.issue_book(b1_copies[2], mem_active.member_code)
    assert exc_limit.value.rule_code == "LOAN_LIMIT_REACHED"

    # 8. Invalid student ID
    with pytest.raises(BusinessRuleError) as exc_mem:
        ctx.circulation.issue_book(b1_copies[3], "MEM-NOPE-01")
    assert exc_mem.value.rule_code == "MEMBER_NOT_FOUND"

    # 9. Invalid book / copy ID
    with pytest.raises(BusinessRuleError) as exc_copy:
        ctx.circulation.issue_book("BK-NOPE-C01", mem_active.member_code)
    assert exc_copy.value.rule_code == "COPY_NOT_FOUND"

    # 3. Return book successfully + 10. Fine calculation (20 days total - 14 loan = 6 overdue days = ₹12.00)
    ret = ctx.circulation.return_book(b2_copy, return_date=date.today())
    assert ret["returned_by_user_id"] == cm.id
    assert ret["overdue_days"] == 6
    assert ret["fine"] == Decimal("12.00")
    assert ctx.books.get_book(b2["id"])["available_copies"] == 1

    # Pay fine verifies workflow
    paid = ctx.circulation.pay_fine(ret["transaction_id"])
    assert paid["fine_status"] == "PAID"

    # 7. Return an already returned book
    with pytest.raises(BusinessRuleError) as exc_twice:
        ctx.circulation.return_book(b2_copy)
    assert exc_twice.value.rule_code == "NOT_ISSUED"

    # 12. Audit logs verify success + failed events with operator user ID
    logs = ctx.audit.recent_activities(limit=50)
    issued_logs = [l for l in logs if l["event_type"] == "BOOK_ISSUED"]
    ret_logs = [l for l in logs if l["event_type"] == "BOOK_RETURNED"]
    failed_logs = [l for l in logs if l["result"] == "FAILED"]
    assert issued_logs and f"librarian_id={cm.id}" in issued_logs[0]["description"]
    assert ret_logs and f"user_id={cm.id}" in ret_logs[0]["description"]
    assert len(failed_logs) >= 4


def test_13_to_17_rbac_admin_student_and_multi_librarian_restrictions(ctx, app, monkeypatch):
    admin, librarian, student, mem_active, _, b1, _ = _setup_seed(ctx)
    b1_copy = ctx.books.list_copies(b1["id"])[0]["copy_code"]

    # 13 & 15. Unauthorized Admin issue & return attempts (service + UI)
    warnings: list[tuple[str, str]] = []
    monkeypatch.setattr("ui.windows.main_window.show_warning", lambda _p, t, m: warnings.append((t, m)))
    monkeypatch.setattr("ui.windows.librarian_issue_window.show_warning", lambda _p, t, m: warnings.append((t, m)))
    monkeypatch.setattr("ui.windows.librarian_return_window.show_warning", lambda _p, t, m: warnings.append((t, m)))

    ctx.set_current_session(admin)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.issue_book(b1_copy, mem_active.member_code)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.return_book(b1_copy)

    w_admin = MainWindow(ctx, current_user=admin)
    assert "Issue Book" not in [n for n, _ in w_admin.pages]
    assert "Return Book" not in [n for n, _ in w_admin.pages]
    w_admin.switch_to_page("Issue Book")
    w_admin.switch_to_page("Return Book")
    assert len(warnings) >= 2
    w_admin.close()

    issue_ui_admin = LibrarianIssueWindow(ctx)
    assert issue_ui_admin.btn_issue.isEnabled() is False
    issue_ui_admin.issue()
    issue_ui_admin.close()

    ret_ui_admin = LibrarianReturnWindow(ctx)
    assert ret_ui_admin.btn_return.isEnabled() is False
    ret_ui_admin.return_book()
    ret_ui_admin.close()

    # 14 & 16. Unauthorized Student issue & return attempts
    ctx.set_current_session(student)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.issue_book(b1_copy, mem_active.member_code)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.return_book(b1_copy)

    w_stu = MainWindow(ctx, current_user=student)
    w_stu.switch_to_page("Issue Book")
    w_stu.switch_to_page("Return Book")
    assert "Issue Book" not in [n for n, _ in w_stu.pages]
    w_stu.close()

    # 17. Multiple Librarian monitoring accounts are allowed cleanly without gaining circulation authority
    ctx.set_current_session(admin)
    second_lib = ctx.auth.create_user("other_lib", "Lib@9999", "other.lib@libriq.local", "Other Lib", role="Librarian")
    assert second_lib.role == "Librarian"
    ctx.set_current_session(second_lib)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.issue_book(b1_copy, mem_active.member_code)

    ctx.set_current_session(librarian)
    with pytest.raises(PermissionDeniedError):
        ctx.books.add_book("Unauthorized Edit", "Author", "Other")
    with pytest.raises(PermissionDeniedError):
        ctx.auth.list_users_safe()
    with pytest.raises(PermissionDeniedError):
        ctx.settings_svc.set("LOAN_PERIOD_DAYS", "30")
    with pytest.raises(PermissionDeniedError):
        ctx.auth.create_user("hacker_lib", "Pass1234", "h@l.local", "H", role="Librarian")


def test_librarian_all_screens_functional_and_alerts_deduped(ctx, app, tmp_path, monkeypatch):
    _, librarian, _, mem_active, _, b1, b2 = _setup_seed(ctx)
    cm = ctx.auth.ensure_catalog_manager()
    b1_copy = ctx.books.list_copies(b1["id"])[0]["copy_code"]

    ctx.set_current_session(cm)
    ctx.circulation.issue_book(b1_copy, mem_active.member_code, issue_date=date.today() - timedelta(days=18))
    ctx.set_current_session(librarian)
    ctx.reservations.create_reservation(b2["id"], mem_active.id)

    # Librarian has Student Search, Book Search, Reservations, Fines, History, Notifications; Issue/Return blocked by default
    w_issue = LibrarianIssueWindow(ctx)
    assert w_issue.btn_issue.isEnabled() is False
    w_issue.close()

    w_ret = LibrarianReturnWindow(ctx)
    assert w_ret.btn_return.isEnabled() is False
    w_ret.stu_query.setText(mem_active.member_code)
    w_ret._search_students()
    w_ret.student_table.table.selectRow(0)
    w_ret._on_student_selected()
    assert w_ret.loans_table.table.rowCount() == 1
    w_ret.close()

    w_stu_search = LibrarianStudentSearchWindow(ctx)
    assert w_stu_search.student_table.table.rowCount() >= 2
    w_stu_search.close()

    w_bk_search = LibrarianBookSearchWindow(ctx)
    assert w_bk_search.table.table.rowCount() >= 2
    w_bk_search.close()

    w_res = LibrarianReservationsWindow(ctx)
    assert w_res.table.table.rowCount() == 1
    w_res.close()

    w_fines = LibrarianFinesWindow(ctx)
    assert w_fines.fines_table.table.rowCount() == 1
    assert w_fines.overdue_table.table.rowCount() == 1
    w_fines.close()

    # Circulation History PDF & Excel export
    w_hist = LibrarianHistoryWindow(ctx)
    assert w_hist.history_table.table.rowCount() == 1
    assert w_hist.audit_table.table.rowCount() >= 1

    pdf_out = tmp_path / "hist.pdf"
    xlsx_out = tmp_path / "hist.xlsx"
    monkeypatch.setattr("ui.windows.librarian_history_window.show_info", lambda *_a, **_k: None)
    monkeypatch.setattr(
        "ui.windows.librarian_history_window.QFileDialog.getSaveFileName",
        lambda *_a, **_k: (str(pdf_out), "PDF"),
    )
    w_hist._export("pdf")
    monkeypatch.setattr(
        "ui.windows.librarian_history_window.QFileDialog.getSaveFileName",
        lambda *_a, **_k: (str(xlsx_out), "Excel"),
    )
    w_hist._export("excel")
    assert pdf_out.exists() and pdf_out.stat().st_size > 0
    assert xlsx_out.exists() and xlsx_out.stat().st_size > 0
    w_hist.close()

    # Deduplicated alerts cover overdue, pending reservation, low stock, and validation/DB events
    ctx.audit.record_quality_event("INVALID_OPERATION", "Issue", "Simulated blocked issue", None, "TEST_RULE")
    alerts = ctx.dashboard.librarian_alerts()
    cats = {a["category"] for a in alerts}
    assert {"Overdue Book", "Pending Reservation", "Low Availability", "Validation / DB Alert"} <= cats
    assert len(alerts) == len({(a["category"], a["ref"]) for a in alerts})

    w_notif = LibrarianNotificationsWindow(ctx)
    assert w_notif.table.table.rowCount() == len(alerts)
    w_notif.close()
