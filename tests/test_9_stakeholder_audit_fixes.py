"""Comprehensive verification suite for the 9-Stakeholder Audit fixes (Tests A through H)."""
from __future__ import annotations

from datetime import date

import pytest

from config import settings
from models import Member, User
from services.container import AppContext
from services.permissions import PERM_CIRCULATE, normalize_role
from services.security import hash_password
from ui.dialogs.settings_dialog import SettingsDialog
from ui.windows.catalog_issue_return_window import CatalogIssueReturnWindow
from ui.windows.help_window import HelpWindow
from ui.windows.main_window import MainWindow
from ui.windows.reports_window import ReportsWindow
from ui.windows.student_settings_window import StudentSettingsWindow
from ui.windows.users_window import UsersWindow
from validators.errors import BusinessRuleError, PermissionDeniedError, ValidationError


def test_a_admin_member_linking_and_account_repair(ctx):
    """Test A: Admin-created Student/Faculty get linked Members; duplicates prevented; repair & role-change work."""
    ctx.set_current_user("admin", role="Admin", user_id=1)

    # Admin creates Student -> Member automatically created & linked
    s_user = ctx.auth.create_user("stu_created", "Pass@123", "stu.created@libriq.local", "Stu Created", role="Student")
    assert s_user.member_id is not None
    s_mem = ctx.members.get_by_user_id(s_user.id)
    assert s_mem is not None
    assert s_mem["member_type"] == "Student"
    assert s_mem["id"] == s_user.member_id

    # Admin creates Faculty -> Member automatically created & linked with unique code
    f_user = ctx.auth.create_user("fac_created", "Pass@123", "fac.created@libriq.local", "Dr. Rao", role="Faculty")
    assert f_user.member_id is not None
    f_mem = ctx.members.get_by_user_id(f_user.id)
    assert f_mem is not None
    assert f_mem["member_type"] == "Faculty"
    assert f_mem["member_code"] != s_mem["member_code"]

    # Create unlinked legacy Student row (simulating suman_12) + run repair_missing_patron_links()
    with ctx.db.session_scope() as session:
        orphan = User(
            username="suman_12",
            email="suman12@libriq.local",
            full_name="Suman Singh",
            password_hash=hash_password("Pass@123"),
            role="Student",
            is_active=True,
        )
        session.add(orphan)
        session.flush()
        orphan_id = orphan.id

    assert ctx.members.get_by_user_id(orphan_id) is None
    repaired = ctx.auth.repair_missing_patron_links()
    assert any(r["username"] == "suman_12" for r in repaired)
    repaired_mem = ctx.members.get_by_user_id(orphan_id)
    assert repaired_mem is not None

    # Idempotency: second repair creates zero duplicates
    assert ctx.auth.repair_missing_patron_links() == []

    # Role changes: Student -> Management preserves Member; Management -> Student reuses same Member
    ctx.auth.update_user_role(s_user.id, "Management")
    assert ctx.members.get_by_user_id(s_user.id)["id"] == s_mem["id"]
    ctx.auth.update_user_role(s_user.id, "Student")
    assert ctx.members.get_by_user_id(s_user.id)["id"] == s_mem["id"]

    # Non-patron -> Faculty creates & links a Member atomically
    m_user = ctx.auth.create_user("mgmt_to_fac", "Pass@123", "m2f@libriq.local", "Prof. Sen", role="Management")
    assert ctx.members.get_by_user_id(m_user.id) is None
    ctx.auth.update_user_role(m_user.id, "Faculty")
    assert ctx.members.get_by_user_id(m_user.id) is not None


def test_b_official_9_roles_dropdown_and_legacy_preservation(ctx, app):
    """Test B: UsersWindow dropdown shows strictly 9 official roles; legacy DB accounts still authenticate safely."""
    expected_9 = [
        "Administrator",
        "Librarian",
        "Catalog Manager",
        "Student",
        "Faculty",
        "Management",
        "IT Support",
        "Database Administrator",
        "Quality Auditor",
    ]
    assert settings.USER_ROLES == expected_9
    for legacy in ("Circulation Staff", "Staff", "Guest"):
        assert legacy not in settings.USER_ROLES

    ctx.set_current_user("admin", role="Admin", user_id=1)
    u_win = UsersWindow(ctx)
    combo_roles = [u_win.cmb_role.itemText(i) for i in range(u_win.cmb_role.count())]
    assert combo_roles == expected_9
    u_win.close()

    # Legacy DB accounts inserted manually preserve login & restricted scope
    with ctx.db.session_scope() as session:
        session.add(User(
            username="legacy_guest", email="lg@libriq.local", full_name="Legacy Guest",
            password_hash=hash_password("Guest@123"), role="Guest", is_active=True,
        ))
        session.add(User(
            username="legacy_circ", email="lc@libriq.local", full_name="Legacy Circ",
            password_hash=hash_password("Circ@123"), role="Circulation Staff", is_active=True,
        ))

    auth_guest = ctx.auth.authenticate("legacy_guest", "Guest@123")
    assert auth_guest is not None
    ctx.set_current_session(auth_guest)
    with pytest.raises(PermissionDeniedError):
        ctx.auth.list_users_safe()

    auth_circ = ctx.auth.authenticate("legacy_circ", "Circ@123")
    assert auth_circ is not None
    ctx.set_current_session(auth_circ)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")


def test_c_and_d_permissions_and_all_new_dashboard_pages(ctx, app):
    """Tests C & D: Role permissions and new Librarian Reports, Student Help, Faculty Settings/Help pages."""
    ctx.auth.ensure_stakeholder_presets()
    ctx.auth.ensure_catalog_manager()

    # Librarian: Reports page opens with authorized reports only; Admin user_activity blocked
    lib = ctx.auth.authenticate("head_librarian", "Lib@123")
    ctx.set_current_session(lib)
    w_lib = MainWindow(ctx, current_user=lib)
    lib_names = [n for n, _ in w_lib.pages]
    assert lib_names == [
        "Dashboard",
        "Student Search",
        "Book Search",
        "Reservations",
        "Fine Management",
        "Circulation History",
        "Notifications",
        "Reports",
        "Help",
    ]
    w_lib.switch_to_page("Reports")
    rep_win = w_lib.stack.currentWidget()
    assert isinstance(rep_win, ReportsWindow)
    lib_report_keys = [rep_win.combo.itemData(i) for i in range(rep_win.combo.count())]
    assert "overdue" in lib_report_keys
    assert "user_activity" not in lib_report_keys
    assert "supplies" not in lib_report_keys
    with pytest.raises(PermissionDeniedError):
        ctx.report_data.build("user_activity")
    w_lib.close()

    # Student: has Settings and Help (10 pages), zero chatbot
    stu = ctx.auth.authenticate("student_kiosk", "Student@123")
    ctx.set_current_session(stu)
    w_stu = MainWindow(ctx, current_user=stu)
    assert [n for n, _ in w_stu.pages] == [
        "Dashboard", "Browse Books", "My Issued Books", "My Reservations",
        "Borrowing History", "My Fines", "Notifications", "My Profile", "Settings", "Help",
    ]
    w_stu.switch_to_page("Help")
    assert isinstance(w_stu.stack.currentWidget(), HelpWindow)
    w_stu.switch_to_page("Settings")
    assert isinstance(w_stu.stack.currentWidget(), StudentSettingsWindow)
    w_stu.close()

    # Faculty: has Academic Catalogue, Settings, and Help (10 pages)
    fac = ctx.auth.authenticate("faculty_member", "Faculty@123")
    ctx.set_current_session(fac)
    w_fac = MainWindow(ctx, current_user=fac)
    assert [n for n, _ in w_fac.pages] == [
        "Dashboard", "Academic Catalogue", "My Issued Books", "My Reservations",
        "Borrowing History", "My Fines", "Notifications", "My Profile", "Settings", "Help",
    ]
    w_fac.switch_to_page("Settings")
    assert isinstance(w_fac.stack.currentWidget(), StudentSettingsWindow)
    w_fac.switch_to_page("Help")
    assert isinstance(w_fac.stack.currentWidget(), HelpWindow)
    w_fac.close()


def test_e_library_settings_timings_and_hold_days_persistence(tmp_path, app):
    """Test E: LIBRARY_TIMINGS & RESERVATION_HOLD_DAYS validate input and persist across restarts."""
    db_file = tmp_path / "settings_persist.db"
    ctx1 = AppContext(db_file)
    ctx1.set_current_user("admin", role="Admin", user_id=1)

    with pytest.raises(ValidationError):
        ctx1.settings_svc.set("LIBRARY_TIMINGS", "   ")
    with pytest.raises(ValidationError):
        ctx1.settings_svc.set("RESERVATION_HOLD_DAYS", "-2")

    dlg = SettingsDialog(None, ctx1)
    dlg.txt_timings.setText("08:30 AM - 07:00 PM")
    dlg.spin_hold_days.setValue(5)
    dlg._save_settings()
    dlg.close()
    ctx1.close()

    # Simulate application restart against same DB
    ctx2 = AppContext(db_file)
    assert ctx2.settings_svc.get("LIBRARY_TIMINGS") == "08:30 AM - 07:00 PM"
    assert ctx2.settings_svc.get_int("RESERVATION_HOLD_DAYS") == 5
    assert settings.LIBRARY_TIMINGS == "08:30 AM - 07:00 PM"
    assert settings.RESERVATION_HOLD_DAYS == 5
    ctx2.close()


def test_f_reservation_fulfillment_in_issue_workflow(ctx, app, monkeypatch):
    """Test F: Reservation shown & fulfilled on Issue to right student; wrong student or duplicate blocked."""
    monkeypatch.setattr("ui.windows.catalog_issue_return_window.confirm", lambda *a, **kw: True)
    cm = ctx.auth.ensure_catalog_manager()
    stu_a, mem_a = ctx.auth.register_student("Alice Patron", "alice.res@libriq.local", "Pass@123", "Pass@123", "9876100001")
    _, mem_b = ctx.auth.register_student("Bob Patron", "bob.res@libriq.local", "Pass@123", "Pass@123", "9876100002")

    ctx.set_current_session(cm)
    book = ctx.books.add_book("Clean Code", "Robert Martin", "Computer Science", copies=3, isbn="9780132350884")
    copies = [c["copy_code"] for c in ctx.books.list_copies(book["id"])]

    res_a = ctx.reservations.create_reservation(book["id"], mem_a.id)
    assert res_a["status"] == "PENDING"
    assert "hold_expires_on" in ctx.reservations.list_reservations(member_id=mem_a.id)[0]

    # Issuing to Student B directly does NOT auto-fulfill Student A's reservation
    ctx.circulation.issue_book(copies[0], mem_b.member_code)
    assert ctx.reservations.list_reservations(member_id=mem_a.id)[0]["status"] == "PENDING"

    # Attempting to fulfill Student A's hold while issuing to Student B raises error
    with pytest.raises(BusinessRuleError) as exc_mismatch:
        ctx.circulation.issue_book(copies[1], mem_b.member_code, reservation_id=res_a["id"])
    assert exc_mismatch.value.rule_code == "RESERVATION_MEMBER_MISMATCH"

    # Catalog Manager Issue window surfaces Student A's active hold when Student A + book are selected
    win = CatalogIssueReturnWindow(ctx)
    win.iss_stu_query.setText(mem_a.member_code)
    win._search_issue_students()
    win.student_table.table.selectRow(0)
    win._on_issue_student_selected()

    win.iss_bk_query.setText(book["book_code"])
    win._search_issue_books()
    win.book_table.table.selectRow(0)
    win._on_issue_book_selected()

    assert win.cmb_reservation.count() == 2
    assert win.cmb_reservation.currentData() == res_a["id"]
    win.issue()
    win.close()

    # Reservation is now FULFILLED and duplicate fulfillment on another available copy is blocked
    assert ctx.reservations.list_reservations(member_id=mem_a.id)[0]["status"] == "FULFILLED"
    with pytest.raises(BusinessRuleError) as exc_dup:
        ctx.circulation.issue_book(copies[2], mem_a.member_code, reservation_id=res_a["id"])
    assert exc_dup.value.rule_code == "RESERVATION_ALREADY_RESOLVED"
