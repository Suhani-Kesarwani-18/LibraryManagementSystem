"""Comprehensive 14-workflow integration, RBAC, UI navigation, and logout verification across all 9 stakeholders."""
from __future__ import annotations

from datetime import date, timedelta

import pytest
from PySide6.QtWidgets import QPushButton

from services.permissions import PATRON_ROLES
from ui.windows.librarian_book_search_window import BOOK_COLUMNS, LibrarianBookSearchWindow
from ui.windows.main_window import MainWindow
from validators.errors import BusinessRuleError, PermissionDeniedError, ValidationError


def _provision_and_login(ctx, username: str, email: str, full_name: str, role: str, password: str = "Secret@123"):
    user = ctx.auth.create_user(username, password, email, full_name, role=role)
    ctx.set_current_session(user)
    return user


def _logout_buttons(win: MainWindow) -> list[QPushButton]:
    return [
        btn
        for btn in win.findChildren(QPushButton)
        if btn.objectName() == "sidebarLogoutBtn" or "log out" in btn.text().lower() or "logout" in btn.text().lower()
    ]


def test_workflow_01_admin_creates_and_edits_user_and_activity_report(ctx):
    """Workflow 1: Admin creates user, updates details with duplicate check, views total_users & user_activity report."""
    ctx.set_current_user("admin", role="Admin", user_id=1)
    u = ctx.auth.create_user("staff_one", "Pass@1234", "staff1@libriq.local", "Staff One", role="Management")
    ctx.auth.create_user("staff_two", "Pass@1234", "staff2@libriq.local", "Staff Two", role="Management")

    updated = ctx.auth.update_user_details(u.id, "Staff One Updated", "staff1.new@libriq.local")
    assert updated["full_name"] == "Staff One Updated"
    assert updated["email"] == "staff1.new@libriq.local"

    with pytest.raises(BusinessRuleError, match="already in use"):
        ctx.auth.update_user_details(u.id, "Staff One Updated", "staff2@libriq.local")

    stats = ctx.dashboard.stats()
    assert stats["total_users"] >= 3

    rep = ctx.report_data.build("user_activity")
    assert "Role" in rep.data.columns
    assert len(rep.data) >= 1


def test_workflows_02_to_08_supply_catalogue_circulation_and_patron_isolation(ctx):
    """Workflows 2-8: Supply -> Catalogue -> Issue -> Student & Faculty privacy -> Return -> Inventory."""
    # Setup Student & Faculty accounts (linked Member records are auto-created atomically by create_user)
    stu_user = ctx.auth.create_user("stu_demo", "Pass@1234", "studemo@libriq.local", "Student Demo", role="Student")
    fac_user = ctx.auth.create_user("fac_demo", "Pass@1234", "facdemo@libriq.local", "Faculty Demo", role="Faculty")
    stu_member = ctx.members.get_by_user_id(stu_user.id)
    fac_member = ctx.members.get_by_user_id(fac_user.id)
    assert stu_member is not None
    assert fac_member is not None

    # Authenticate as Catalog Manager
    cm = _provision_and_login(ctx, "cm_one", "cm1@libriq.local", "Catalog Lead", "Catalog Manager")
    assert cm.role == "Catalog Manager"

    # Workflow 2: Record DRAFT supply (stock must NOT increase until verified)
    sup = ctx.supplies.create_supplier("Pearson Academic", "9811223344", "orders@pearson.local", "Bengaluru")
    before_titles = ctx.dashboard.catalog_manager_stats()["total_titles"]
    draft = ctx.supplies.record_supply(
        supplier_id=sup["id"],
        invoice_number="INV-2026-001",
        date_received=date.today(),
        items=[{
            "book_title": "Design Patterns in Python",
            "isbn": "9780134685991",
            "author": "Erich Gamma",
            "publisher": "Addison-Wesley",
            "category": "Computer Science",
            "quantity_received": 3,
            "cost_per_copy": "650.00",
        }],
        verify_now=False,
    )
    assert draft["status"] == "DRAFT"
    assert ctx.dashboard.catalog_manager_stats()["total_titles"] == before_titles

    verified = ctx.supplies.verify_supply(draft["id"])
    assert verified["status"] == "VERIFIED"
    assert ctx.dashboard.catalog_manager_stats()["available_books"] >= 3

    # Workflow 3: Catalog Manager adds and edits a book
    bk = ctx.books.add_book(
        "Clean Architecture", "Robert Martin", "Computer Science",
        copies=2, isbn="9780134494166", publisher="Prentice Hall",
    )
    ctx.books.update_book(
        bk["id"], "Clean Architecture (2nd Ed)", "Robert Martin",
        "Computer Science", isbn="9780134494166", publisher="Pearson",
    )
    first_copy = ctx.books.list_copies(bk["id"])[0]["copy_code"]
    second_copy = ctx.books.list_copies(bk["id"])[1]["copy_code"]

    # Workflow 4: Issue book to Student and Faculty
    txn_stu = ctx.circulation.issue_book(first_copy, stu_member["member_code"], issue_date=date.today())
    assert txn_stu["copy_code"] == first_copy
    txn_fac = ctx.circulation.issue_book(second_copy, fac_member["member_code"], issue_date=date.today())
    assert txn_fac["copy_code"] == second_copy
    assert len(ctx.books.available_copies(bk["book_code"])) == 0

    # Workflow 5: Student views own loans and is isolated from Faculty records
    ctx.set_current_session(stu_user)
    own_stu_loans = ctx.members.get_member_loans(stu_member["id"])
    assert len(own_stu_loans) == 1
    assert own_stu_loans[0]["copy_code"] == first_copy
    with pytest.raises(PermissionDeniedError):
        ctx.members.get_member_loans(fac_member["id"])

    # Workflow 6: Faculty views own loans and is isolated from Student records
    ctx.set_current_session(fac_user)
    assert "Faculty" in PATRON_ROLES
    own_fac_loans = ctx.members.get_member_loans(fac_member["id"])
    assert len(own_fac_loans) == 1
    assert own_fac_loans[0]["copy_code"] == second_copy
    with pytest.raises(PermissionDeniedError):
        ctx.members.get_member_loans(stu_member["id"])

    # Workflows 7 & 8: Catalog Manager returns book & inventory restores accurately
    ctx.set_current_session(cm)
    ret_stu = ctx.circulation.return_book(first_copy, return_date=date.today(), condition="Good")
    assert ret_stu["copy_code"] == first_copy
    assert len(ctx.books.available_copies(bk["book_code"])) == 1


def test_workflow_09_management_analytics_and_readonly_rbac(ctx):
    """Workflow 9: Management views analytics, charts, and cannot perform operational mutations."""
    mgmt = _provision_and_login(ctx, "mgmt_lead", "mgmt@libriq.local", "Dean Sharma", "Management")
    assert mgmt.role == "Management"
    ms = ctx.dashboard.management_stats()
    assert "total_users" in ms
    assert "available_copies" in ms
    assert "issued_copies" in ms

    with pytest.raises(PermissionDeniedError):
        ctx.auth.list_users_safe()
    with pytest.raises(PermissionDeniedError):
        ctx.books.add_book("Blocked Book", "Author", "Science", copies=1)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")


def test_workflow_10_qa_auditor_quality_pdca_and_audit_logs(ctx):
    """Workflow 10: QA/Auditor checks data quality, audit logs with roles, and PDCA metrics cleanly."""
    qa = _provision_and_login(ctx, "qa_auditor", "qa@libriq.local", "QA Officer", "Quality Auditor")
    assert qa.role == "Quality Auditor"

    report = ctx.quality.run_checks()
    assert report.total_checked >= 0
    snap = ctx.quality.save_snapshot(report)
    assert snap["is_demo"] is False

    logs = ctx.quality.audit_logs_with_roles(50)
    assert len(logs) >= 1
    assert "password_hash" not in str(logs).lower()

    with pytest.raises(PermissionDeniedError):
        ctx.auth.update_user_role(qa.id, "Admin")
    with pytest.raises(PermissionDeniedError):
        ctx.backup.restore_backup("nonexistent.db")


def test_workflow_11_dba_backup_verify_and_maintenance(ctx, tmp_path):
    """Workflow 11: DBA creates backup, verifies SQLite integrity & FKs on the archive."""
    dba = _provision_and_login(ctx, "dba_lead", "dba@libriq.local", "DBA Lead", "Database Administrator")
    assert dba.role == "Database Administrator"
    ctx.backup.backup_dir = tmp_path / "dba_backups"

    backup_path = ctx.backup.create_backup()
    verified = ctx.backup.verify_backup(backup_path)
    assert verified["ok"] is True
    assert verified["integrity"] == "OK"
    assert verified["fk_violations"] == 0
    assert verified["table_count"] >= 5

    with pytest.raises(PermissionDeniedError):
        ctx.auth.list_users_safe()


def test_workflow_12_it_support_tickets_diagnostics_and_zero_secrets(ctx, tmp_path):
    """Workflow 12: IT Support runs diagnostics, creates & resolves ticket, exports report without secrets."""
    it_user = _provision_and_login(ctx, "it_eng", "it@libriq.local", "IT Engineer", "IT Support")
    assert it_user.role == "IT Support"

    tkt = ctx.support.create_ticket("Printer spooler delay", "Circulation desk thermal receipt stalled", "HIGH")
    assert tkt["status"] == "OPEN"

    with pytest.raises(ValidationError):
        ctx.support.update_ticket_status(tkt["id"], "RESOLVED", "")

    resolved = ctx.support.update_ticket_status(tkt["id"], "RESOLVED", "Restarted spooler and verified driver")
    assert resolved["status"] == "RESOLVED"

    diag = ctx.support.run_diagnostics()
    assert diag["overall_status"] == "HEALTHY"
    assert diag["db_connected"] is True

    csv_out = ctx.support.export_diagnostic_report(tmp_path / "diag.csv", diag)
    assert csv_out.exists()
    content = csv_out.read_text(encoding="utf-8").lower()
    assert "password_hash" not in content
    assert "scrypt" not in content

    with pytest.raises(PermissionDeniedError):
        ctx.auth.list_users_safe()


def test_workflow_13_librarian_permissions_and_publisher_column(ctx, app):
    """Workflow 13: Librarian searches catalogue (including Publisher) & monitors circulation, cannot circulate."""
    lib = _provision_and_login(ctx, "lib_chief", "lib@libriq.local", "Head Librarian", "Librarian")
    assert lib.role == "Librarian"
    assert ("publisher", "Publisher") in BOOK_COLUMNS

    win = LibrarianBookSearchWindow(ctx)
    win.refresh()
    win.close()

    with pytest.raises(PermissionDeniedError):
        ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.return_book("BK-00001-C01")


def test_workflow_14_all_9_stakeholders_ui_navigation_and_single_logout(ctx, app, tmp_path):
    """Workflow 14: All 9 stakeholders load MainWindow, visit every page cleanly, show 1 Log Out btn, and log out."""
    ctx.backup.backup_dir = tmp_path / "ui_backups"
    ctx.members.register_member("MEM-90001", "Student UI", "stu_ui@libriq.local", "9876543211", "Student")
    ctx.members.register_member("MEM-90002", "Faculty UI", "fac_ui@libriq.local", "9876543212", "Faculty")

    stakeholders = [
        ("admin_ui", "admin_ui@libriq.local", "Admin UI", "Admin"),
        ("lib_ui", "lib_ui@libriq.local", "Librarian UI", "Librarian"),
        ("stu_ui", "stu_ui@libriq.local", "Student UI", "Student"),
        ("fac_ui", "fac_ui@libriq.local", "Faculty UI", "Faculty"),
        ("mgmt_ui", "mgmt_ui@libriq.local", "Management UI", "Management"),
        ("it_ui", "it_ui@libriq.local", "IT UI", "IT Support"),
        ("dba_ui", "dba_ui@libriq.local", "DBA UI", "Database Administrator"),
        ("qa_ui", "qa_ui@libriq.local", "QA UI", "Quality Auditor"),
        ("cm_ui", "cm_ui@libriq.local", "Catalog UI", "Catalog Manager"),
    ]

    for uname, email, fname, role in stakeholders:
        user = _provision_and_login(ctx, uname, email, fname, role)
        win = MainWindow(ctx, current_user=user)
        app.processEvents()

        # Verify zero chatbot menu items exist & navigate across every authorized sidebar module cleanly
        page_names = [n for n, _ in win.pages]
        assert not any("chatbot" in n.lower() or "ai assistant" in n.lower() for n in page_names), (
            f"Unexpected chatbot item in {role}: {page_names}"
        )
        assert not hasattr(ctx, "chatbot")
        assert win.sidebar.count() == len(win.pages)
        for idx in range(win.sidebar.count()):
            win.sidebar.setCurrentRow(idx)
            app.processEvents()

        # Verify exactly one Log Out button exists
        logout_btns = _logout_buttons(win)
        assert len(logout_btns) == 1, f"{role} rendered {len(logout_btns)} logout buttons"

        # Trigger Log Out and verify session is cleared
        emitted = []
        win.logout_requested.connect(lambda: emitted.append(True))
        logout_btns[0].click()
        app.processEvents()
        assert emitted == [True]
        assert ctx.audit.current_user is None
        assert ctx.audit.current_role is None
        win.close()
