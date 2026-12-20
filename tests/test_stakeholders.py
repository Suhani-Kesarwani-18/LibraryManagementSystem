"""Comprehensive tests for all 8 Core SRS Stakeholders, service-layer RBAC, and dashboards."""
from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from config import settings
from ui.windows.circulation_window import CirculationWindow
from ui.windows.copies_window import PhysicalCopiesWindow
from ui.windows.login_window import LoginWindow
from ui.windows.main_window import MainWindow
from ui.windows.users_window import UsersWindow
from validators.errors import BusinessRuleError, PermissionDeniedError


def test_provision_all_eight_stakeholder_presets_idempotent(ctx):
    created_first = ctx.auth.ensure_stakeholder_presets()
    assert set(created_first) == {
        "head_librarian",
        "student_kiosk",
        "faculty_member",
        "college_mgmt",
        "it_support",
        "db_admin",
        "meera_auditor",
        "rahul_catalog",
    }

    assert ctx.auth.ensure_stakeholder_presets() == []

    for preset in settings.STAKEHOLDER_PRESETS:
        user = ctx.auth.authenticate(preset["username"], preset["default_password"])
        assert user is not None, f"Failed to authenticate {preset['username']}"
        assert user.role == preset["role"]
        if preset["member_type"]:
            member = ctx.members.get_by_user_id(user.id)
            assert member is not None
            assert member["member_type"] == preset["member_type"]
            assert member["status"] == "ACTIVE"


def test_login_window_has_eight_stakeholder_preset_buttons_and_one_click_login(app):
    win = LoginWindow()
    assert win.preset_hdr.text() == "ALL 9 SRS STAKEHOLDER PRESETS (1-CLICK LOGIN):"
    assert len(win.preset_buttons) == len(settings.STAKEHOLDER_PRESETS) == 9
    for preset in settings.STAKEHOLDER_PRESETS:
        key = preset["key"]
        assert key in win.preset_buttons
        assert win.preset_buttons[key].text() == preset["label"]

    # Verify Catalog Manager occupies row 5 (index 4) spanning both columns (full width)
    idx = win.preset_grid.indexOf(win.preset_buttons["catalog"])
    row, col, rowspan, colspan = win.preset_grid.getItemPosition(idx)
    assert (row, col, rowspan, colspan) == (4, 0, 1, 2)

    signals = []
    win.login_requested.connect(lambda u, p, r: signals.append((u, p, r)))
    win.preset_buttons["catalog"].click()

    assert win.txt_username.text() == "rahul_catalog"
    assert win.txt_password.text() == "Catalog@123"
    assert len(signals) == 1
    assert signals[0][:2] == ("rahul_catalog", "Catalog@123")
    win.close()


def test_service_layer_rbac_enforcement_and_isolation(ctx, tmp_path):
    ctx.auth.ensure_stakeholder_presets()
    ctx.backup.backup_dir = tmp_path / "backups"

    # Seed 1 book + 2 students as Admin
    admin = ctx.auth.authenticate("admin", "Admin@123")
    ctx.set_current_session(admin)
    b = ctx.books.add_book("Clean Architecture", "Robert Martin", "Computer Science", copies=2)
    copy_code = ctx.books.list_copies(b["id"])[0]["copy_code"]
    stu1, mem1 = ctx.auth.register_student("Student One", "s1@college.edu", "Pass123!", "Pass123!")
    stu2, mem2 = ctx.auth.register_student("Student Two", "s2@college.edu", "Pass123!", "Pass123!")

    # Admin list_users_safe must never expose password_hash
    safe_users = ctx.auth.list_users_safe()
    assert len(safe_users) >= 10
    for u_row in safe_users:
        assert "password_hash" not in u_row

    # 1. Student isolation & blocked admin/circulation calls
    ctx.set_current_session(stu1)
    assert ctx.members.get_member_summary(mem1.id)["member"]["id"] == mem1.id
    with pytest.raises(PermissionDeniedError):
        ctx.members.get_member_summary(mem2.id)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.list_fines(member_id=mem2.id)
    with pytest.raises(PermissionDeniedError):
        ctx.books.add_book("Unauthorized", "Author", "Science")
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.issue_book(copy_code, mem1.member_code)
    with pytest.raises(PermissionDeniedError):
        ctx.backup.create_backup()
    with pytest.raises(PermissionDeniedError):
        ctx.settings_svc.set("LOAN_PERIOD_DAYS", "30")

    # 2. Librarian: reservations/fines/reports allowed, routine issue/return & admin mutations blocked
    librarian = ctx.auth.authenticate("head_librarian", "Lib@123")
    ctx.set_current_session(librarian)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.issue_book(copy_code, mem1.member_code)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.return_book(copy_code)
    with pytest.raises(PermissionDeniedError):
        ctx.books.delete_book(b["id"])
    with pytest.raises(PermissionDeniedError):
        ctx.backup.create_backup()
    with pytest.raises(PermissionDeniedError):
        ctx.settings_svc.set("LOAN_PERIOD_DAYS", "20")
    with pytest.raises(PermissionDeniedError):
        ctx.auth.list_users_safe()

    # 2b. Catalog Manager: authorized for catalogue, supplies, and routine circulation
    cm = ctx.auth.ensure_catalog_manager()
    ctx.set_current_session(cm)
    ctx.circulation.issue_book(copy_code, mem1.member_code)
    ctx.circulation.return_book(copy_code)

    # 3. Management: read-only reports/export OK, mutations blocked
    mgmt = ctx.auth.authenticate("college_mgmt", "Mgmt@123")
    ctx.set_current_session(mgmt)
    assert ctx.dashboard.management_stats()["total_titles"] == 1
    out_csv = ctx.exports.export("inventory", "csv", tmp_path / "inv.csv")
    assert out_csv.exists()
    with pytest.raises(PermissionDeniedError):
        ctx.books.add_book("Blocked", "Author", "Science")
    with pytest.raises(PermissionDeniedError):
        ctx.quality.save_snapshot()

    # 4. Quality Auditor: can save snapshots & export, cannot issue/delete/restore
    auditor = ctx.auth.authenticate("meera_auditor", "Audit@123")
    ctx.set_current_session(auditor)
    snap = ctx.quality.save_snapshot()
    assert snap["id"] > 0
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.issue_book(copy_code, mem1.member_code)
    with pytest.raises(PermissionDeniedError):
        ctx.backup.create_backup()

    # 5. IT Support: cannot list users or create/restore backups or mutate data
    it_user = ctx.auth.authenticate("it_support", "Tech@123")
    ctx.set_current_session(it_user)
    health = ctx.dashboard.technical_health_stats(ctx.backup.backup_dir)
    assert health["integrity_status"] == "OK"
    with pytest.raises(PermissionDeniedError):
        ctx.auth.list_users_safe()
    with pytest.raises(PermissionDeniedError):
        ctx.backup.create_backup()

    # 6. DBA: can backup & restore, cannot mutate library books or users
    dba_user = ctx.auth.authenticate("db_admin", "Dba@123")
    ctx.set_current_session(dba_user)
    bpath = ctx.backup.create_backup()
    assert ctx.backup.restore_backup(bpath) is True
    with pytest.raises(PermissionDeniedError):
        ctx.books.add_book("DBA Blocked", "Author", "Science")
    with pytest.raises(PermissionDeniedError):
        ctx.auth.list_users_safe()


def test_main_window_dashboards_for_all_eight_stakeholders(ctx, app):
    ctx.auth.ensure_stakeholder_presets()

    admin_user = ctx.auth.authenticate("admin", "Admin@123")
    ctx.set_current_session(admin_user)
    w_admin = MainWindow(ctx, current_user=admin_user)
    admin_names = [n for n, _ in w_admin.pages]
    for required in ("Dashboard", "Books", "Physical Copies", "Members", "Search", "Data Quality", "Reports", "User & Role Management", "Help"):
        assert required in admin_names
    assert "Issue / Return" not in admin_names
    w_admin.close()

    lib_user = ctx.auth.authenticate("head_librarian", "Lib@123")
    ctx.set_current_session(lib_user)
    w_lib = MainWindow(ctx, current_user=lib_user)
    assert w_lib.is_librarian is True
    assert [n for n, _ in w_lib.pages] == [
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
    assert w_lib.btn_logout.isHidden() is False
    assert "Issue Book" not in [n for n, _ in w_lib.pages]
    assert "User & Role Management" not in [n for n, _ in w_lib.pages]
    w_lib.close()

    stu_user = ctx.auth.authenticate("student_kiosk", "Student@123")
    ctx.set_current_session(stu_user)
    w_stu = MainWindow(ctx, current_user=stu_user)
    assert len(w_stu.pages) == 10
    assert "Help" in [n for n, _ in w_stu.pages]
    assert "Logout" not in [n for n, _ in w_stu.pages]
    assert w_stu.btn_logout.isHidden() is False
    assert w_stu.is_student is True
    w_stu.close()

    fac_user = ctx.auth.authenticate("faculty_member", "Faculty@123")
    ctx.set_current_session(fac_user)
    w_fac = MainWindow(ctx, current_user=fac_user)
    assert w_fac.is_faculty is True
    assert "Academic Catalogue" in [n for n, _ in w_fac.pages]
    assert "Settings" in [n for n, _ in w_fac.pages]
    assert "Help" in [n for n, _ in w_fac.pages]
    assert "Logout" not in [n for n, _ in w_fac.pages]
    assert w_fac.btn_logout.isHidden() is False
    assert "Faculty Account" in w_fac.pages[0][1].lbl_sub.text()
    w_fac.close()

    mgmt_user = ctx.auth.authenticate("college_mgmt", "Mgmt@123")
    ctx.set_current_session(mgmt_user)
    w_mgmt = MainWindow(ctx, current_user=mgmt_user)
    assert [n for n, _ in w_mgmt.pages] == ["Executive Dashboard", "Reports", "Quality Performance", "Search Catalog", "Help"]
    w_mgmt.close()

    it_user = ctx.auth.authenticate("it_support", "Tech@123")
    ctx.set_current_session(it_user)
    w_it = MainWindow(ctx, current_user=it_user)
    assert [n for n, _ in w_it.pages] == ["System Monitoring", "Help"]
    w_it.close()

    dba_user = ctx.auth.authenticate("db_admin", "Dba@123")
    ctx.set_current_session(dba_user)
    w_dba = MainWindow(ctx, current_user=dba_user)
    assert [n for n, _ in w_dba.pages] == ["Database Overview", "Data Consistency", "Help"]
    w_dba.close()

    aud_user = ctx.auth.authenticate("meera_auditor", "Audit@123")
    ctx.set_current_session(aud_user)
    w_aud = MainWindow(ctx, current_user=aud_user)
    assert [n for n, _ in w_aud.pages] == ["Quality Dashboard", "Reports", "Inspect Records", "Help"]
    w_aud.close()


def test_copies_and_users_windows_smoke(ctx, app):
    ctx.auth.ensure_stakeholder_presets()
    admin_user = ctx.auth.authenticate("admin", "Admin@123")
    ctx.set_current_session(admin_user)
    ctx.books.add_book("Domain-Driven Design", "Eric Evans", "Computer Science", copies=2)

    cw = PhysicalCopiesWindow(ctx)
    assert cw.table.table.rowCount() == 2
    cw.close()

    uw = UsersWindow(ctx)
    assert uw.table.table.rowCount() >= 8
    uw.close()


def test_single_librarian_circulation_rbac_and_tracking(ctx, app, monkeypatch):
    """Verify Catalog Manager handles routine Issue/Return with user ID tracking, blocking Admin/Student/Librarian."""
    ctx.auth.ensure_stakeholder_presets()
    cm = ctx.auth.ensure_catalog_manager()
    admin = ctx.auth.authenticate("admin", "Admin@123")
    librarian = ctx.auth.authenticate("head_librarian", "Lib@123")
    student, stu_member = ctx.auth.register_student("Test Student", "ts@college.edu", "Pass123!", "Pass123!")

    # Admin sets up catalog data but CANNOT issue or return books by default
    ctx.set_current_session(admin)
    book = ctx.books.add_book("Operating Systems", "Silberschatz", "Computer Science", copies=2)
    copy_code = ctx.books.list_copies(book["id"])[0]["copy_code"]

    with pytest.raises(PermissionDeniedError) as exc_admin_issue:
        ctx.circulation.issue_book(copy_code, stu_member.member_code)
    assert "Catalog Manager" in str(exc_admin_issue.value)

    with pytest.raises(PermissionDeniedError):
        ctx.circulation.preview_return(copy_code)

    with pytest.raises(PermissionDeniedError):
        ctx.circulation.return_book(copy_code)

    # Multiple Librarian monitoring/reservation accounts are permitted (single-Librarian restriction removed);
    # neither Librarian may perform routine circulation without PERM_CIRCULATE.
    second_lib = ctx.auth.create_user("second_lib", "Lib@1234", "second.lib@libriq.local", "Second Librarian", role="Librarian")
    assert second_lib.role == "Librarian"

    # Librarian & Student cannot issue or return books
    for blocked in (librarian, second_lib, student):
        ctx.set_current_session(blocked)
        with pytest.raises(PermissionDeniedError):
            ctx.circulation.issue_book(copy_code, stu_member.member_code)
        with pytest.raises(PermissionDeniedError):
            ctx.circulation.return_book(copy_code)

    # Catalog Manager issues & returns the book; user_id is recorded on transaction & audit log
    ctx.set_current_session(cm)
    issued = ctx.circulation.issue_book(copy_code, stu_member.member_code)
    assert issued["issued_by_user_id"] == cm.id

    preview = ctx.circulation.preview_return(copy_code)
    assert preview["copy_code"] == copy_code

    returned = ctx.circulation.return_book(copy_code)
    assert returned["returned_by_user_id"] == cm.id

    hist = ctx.circulation.history()
    assert len(hist) == 1
    assert hist[0]["issued_by_user_id"] == cm.id
    assert hist[0]["returned_by_user_id"] == cm.id
    assert hist[0]["issued_by"] == f"#{cm.id} ({cm.username})"
    assert hist[0]["returned_by"] == f"#{cm.id} ({cm.username})"

    logs = ctx.audit.recent_activities(limit=20)
    issue_logs = [l for l in logs if l["event_type"] == "BOOK_ISSUED"]
    return_logs = [l for l in logs if l["event_type"] == "BOOK_RETURNED"]
    assert issue_logs and f"librarian_id={cm.id}" in issue_logs[0]["description"]
    assert stu_member.member_code in issue_logs[0]["description"]
    assert return_logs and f"user_id={cm.id}" in return_logs[0]["description"]

    # UI guards: Admin cannot navigate to Issue/Return or click disabled buttons inside CirculationWindow
    warnings: list[tuple[str, str]] = []
    monkeypatch.setattr("ui.windows.main_window.show_warning", lambda _p, t, m: warnings.append((t, m)))
    monkeypatch.setattr("ui.windows.circulation_window.show_warning", lambda _p, t, m: warnings.append((t, m)))

    ctx.set_current_session(admin)
    w_admin = MainWindow(ctx, current_user=admin)
    w_admin.switch_to_page("Issue / Return")
    assert any("Access Denied" in t for t, _ in warnings)
    w_admin.close()

    cw_admin = CirculationWindow(ctx)
    assert cw_admin.btn_issue.isEnabled() is False
    assert cw_admin.btn_return.isEnabled() is False
    cw_admin.issue()
    assert len(warnings) >= 2
    cw_admin.close()

    # Catalog Manager CirculationWindow enables controls
    ctx.set_current_session(cm)
    cw_cm = CirculationWindow(ctx)
    assert cw_cm.btn_issue.isEnabled() is True
    assert cw_cm.btn_return.isEnabled() is True
    cw_cm.close()

    # Explicit delegation to Admin unlocks Issue/Return; revoking restores the block
    ctx.set_current_session(admin)
    ctx.auth.grant_librarian_permission(admin.id)
    assert ctx.auth.get_explicit_circulation_user_id() == admin.id
    ctx.set_current_session(admin)
    issued_by_admin = ctx.circulation.issue_book(copy_code, stu_member.member_code)
    assert issued_by_admin["issued_by_user_id"] == admin.id
    w_admin_delegated = MainWindow(ctx, current_user=admin)
    assert "Issue / Return" in [n for n, _ in w_admin_delegated.pages]
    w_admin_delegated.close()

    ctx.auth.revoke_librarian_permission()
    assert ctx.auth.get_explicit_circulation_user_id() is None
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.return_book(copy_code)


def test_all_nine_stakeholders_single_logout_and_session_reset(ctx, app):
    """Audit all 9 stakeholder dashboards: exactly 1 visible Logout button at bottom of sidebar, clearing session cleanly."""
    from PySide6.QtWidgets import QPushButton

    ctx.auth.ensure_stakeholder_presets()
    for preset in settings.STAKEHOLDER_PRESETS:
        user = ctx.auth.authenticate(preset["username"], preset["default_password"])
        assert user is not None, f"Failed to authenticate preset {preset['username']}"
        ctx.set_current_session(user)

        win = MainWindow(ctx, current_user=user)
        # 1. No 'Logout' item duplicated inside sidebar list
        assert "Logout" not in [name for name, _ in win.pages], f"Duplicate list Logout for {preset['role']}"
        # 2. Exactly one visible Logout QPushButton across the entire window (in bottom footer)
        logout_btns = [
            b for b in win.findChildren(QPushButton)
            if not b.isHidden() and ("logout" in b.text().lower().replace(" ", ""))
        ]
        assert len(logout_btns) == 1, f"Expected 1 Logout button for {preset['role']}, got {len(logout_btns)}"
        assert logout_btns[0] is win.btn_logout

        # 3. Clicking Logout clears session and emits logout_requested
        fired = []
        win.logout_requested.connect(lambda: fired.append(True))
        win.btn_logout.click()
        assert len(fired) == 1
        assert ctx.audit.current_user is None
        assert ctx.audit.current_role is None
        assert ctx.audit.current_user_id is None
        win.close()
