"""Comprehensive automated test suite for the Catalog Manager role, Book Supply, Issue/Return & RBAC."""
from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text

from config import settings
from ui.windows.catalog_activity_window import CatalogActivityWindow
from ui.windows.catalog_catalogue_window import CatalogCatalogueWindow
from ui.windows.catalog_dashboard_window import CatalogDashboardWindow
from ui.windows.catalog_issue_return_window import CatalogIssueReturnWindow
from ui.windows.catalog_overdue_window import CatalogOverdueWindow
from ui.windows.catalog_supply_window import CatalogSupplyWindow
from ui.windows.login_window import LoginWindow
from ui.windows.main_window import MainWindow
from validators.errors import BusinessRuleError, DuplicateError, PermissionDeniedError


def _seed(ctx):
    ctx.auth.ensure_stakeholder_presets()
    cm = ctx.auth.ensure_catalog_manager()
    admin = ctx.auth.authenticate("admin", "Admin@123")
    librarian = ctx.auth.authenticate("head_librarian", "Lib@123")
    ctx.set_current_session(admin)
    student, stu_member = ctx.auth.register_student("Ananya Patel", "ananya@college.edu", "Pass123!", "Pass123!")
    return cm, admin, librarian, student, stu_member


def test_1_and_2_catalog_manager_login_and_dashboard(ctx, app):
    cm, _, _, _, _ = _seed(ctx)
    auth_cm = ctx.auth.authenticate("rahul_catalog", "Catalog@123")
    assert auth_cm is not None
    assert auth_cm.id == cm.id
    assert auth_cm.role == "Catalog Manager"

    # Login window includes all 9 SRS stakeholder presets in the unified grid
    login_w = LoginWindow()
    assert len(login_w.preset_buttons) == 9
    assert "catalog" in login_w.preset_buttons
    assert login_w.preset_hdr.text() == "ALL 9 SRS STAKEHOLDER PRESETS (1-CLICK LOGIN):"
    login_w.close()

    ctx.set_current_session(auth_cm)
    win = MainWindow(ctx, current_user=auth_cm)
    assert win.is_catalog is True
    page_names = [n for n, _ in win.pages]
    assert page_names == [
        "Dashboard",
        "Book Supply Management",
        "Manage Catalogue",
        "Issue & Return Books",
        "Circulation History",
        "Overdue Books",
        "Fine Management",
        "Data Quality",
        "Reports",
        "Activity History",
        "Help",
    ]
    # Single Logout check: not duplicated in sidebar list; single bottom Log Out button present & clears session
    assert "Logout" not in page_names
    assert win.btn_logout.isHidden() is False
    logout_fired = []
    win.logout_requested.connect(lambda: logout_fired.append(True))

    # Shortcut navigation opens combined Issue & Return Books on the corresponding tab
    win.switch_to_page("Issue Book")
    combined_page = win.stack.currentWidget()
    assert isinstance(combined_page, CatalogIssueReturnWindow)
    assert combined_page.tabs.currentIndex() == 0
    win.switch_to_page("Return Book")
    assert combined_page.tabs.currentIndex() == 1

    win.btn_logout.click()
    assert len(logout_fired) == 1
    assert ctx.audit.current_user is None
    assert ctx.audit.current_role is None
    ctx.set_current_session(auth_cm)

    dash = win.pages[0][1]
    assert isinstance(dash, CatalogDashboardWindow)
    assert len(dash.cards) == 8
    assert dash.cat_chart._canvas is not None
    assert dash.avail_chart._canvas is not None
    win.close()


def test_3_to_5_suppliers_supply_recording_and_verified_stock_update(ctx):
    cm, _, _, _, _ = _seed(ctx)
    ctx.set_current_session(cm)

    # 3. Supplier creation & editing
    sup = ctx.supplies.create_supplier("Pearson Academic Press", "9811223344", "orders@pearson.local", "New Delhi")
    assert sup["supplier_code"].startswith("SUP-")
    updated = ctx.supplies.update_supplier(sup["id"], "Pearson Academic India", "9811223355", "orders@pearson.local", "Noida")
    assert updated["name"] == "Pearson Academic India"

    # 4 & 5. Record DRAFT supply -> must NOT add available stock yet
    draft = ctx.supplies.record_supply(
        supplier_id=sup["id"],
        invoice_number="INV-2026-001",
        date_received=date.today(),
        items=[{
            "book_title": "Database System Concepts",
            "isbn": "9780073523323",
            "author": "Abraham Silberschatz",
            "publisher": "McGraw-Hill",
            "category": "Computer Science",
            "edition": "7th",
            "publication_year": 2020,
            "quantity_received": 3,
            "cost_per_copy": "450.00",
            "shelf_location": "CS-S1",
            "rack_number": "R-04",
        }],
        verify_now=False,
    )
    assert draft["status"] == "DRAFT"
    assert ctx.search.search_books("9780073523323") == []

    # Duplicate invoice on same supplier is rejected; different invoice succeeds
    with pytest.raises(DuplicateError):
        ctx.supplies.record_supply(
            supplier_id=sup["id"],
            invoice_number="INV-2026-001",
            date_received=date.today(),
            items=[{"book_title": "Other", "author": "Author", "category": "Science", "quantity_received": 1}],
        )

    # 5. Verify supply -> atomically creates Book + 3 AVAILABLE BookCopy records; second verify blocked
    verified = ctx.supplies.verify_supply(draft["id"])
    assert verified["status"] == "VERIFIED"
    books = ctx.search.search_books("9780073523323")
    assert len(books) == 1
    assert books[0]["total_copies"] == 3
    assert books[0]["available_copies"] == 3
    assert books[0]["shelf_location"] == "CS-S1"
    assert books[0]["rack_number"] == "R-04"

    with pytest.raises(BusinessRuleError) as exc_double:
        ctx.supplies.verify_supply(draft["id"])
    assert exc_double.value.rule_code == "SUPPLY_ALREADY_VERIFIED"

    # 22. Supply audit trail created
    logs = ctx.audit.recent_activities(limit=20)
    assert any(l["event_type"] == "SUPPLY_RECORDED" for l in logs)
    assert any(l["event_type"] == "SUPPLY_VERIFIED" for l in logs)


def test_6_and_7_catalogue_crud_duplicate_isbn_and_archival(ctx):
    cm, _, _, _, stu_member = _seed(ctx)
    ctx.set_current_session(cm)

    # 7. Create & edit with Language, Shelf, Rack
    b = ctx.books.add_book(
        "Clean Code", "Robert Martin", "Computer Science", copies=1,
        isbn="9780132350884", publisher="Prentice Hall", publication_year=2008,
        edition="1st", shelf_location="CS-A1", rack_number="R-01", language="English",
    )
    assert b["language"] == "English"
    assert b["rack_number"] == "R-01"

    b_upd = ctx.books.update_book(
        b["id"], title="Clean Code (Updated)", author="Robert C. Martin", category="Computer Science",
        isbn="9780132350884", publisher="Prentice Hall", publication_year=2009,
        edition="2nd", shelf_location="CS-A2", rack_number="R-02", language="English",
    )
    assert b_upd["rack_number"] == "R-02"

    # 6. Duplicate ISBN detection + add copies to existing ISBN
    with pytest.raises(DuplicateError) as exc_dup:
        ctx.books.add_book("Clean Code Clone", "Robert C. Martin", "Computer Science", copies=2, isbn="0132350882")
    assert exc_dup.value.field == "isbn"

    added = ctx.books.add_copies_by_isbn("9780132350884", 2)
    assert added["book"]["total_copies"] == 3
    assert added["book"]["available_copies"] == 3

    # Archive while issued blocked; archive when available succeeds and blocks issue until restored
    copies = ctx.books.list_copies(b["id"])
    ctx.circulation.issue_book(copies[0]["copy_code"], stu_member.member_code)
    with pytest.raises(BusinessRuleError) as exc_arch:
        ctx.books.archive_book(b["id"])
    assert exc_arch.value.rule_code == "BOOK_HAS_OPEN_LOANS"

    ctx.circulation.return_book(copies[0]["copy_code"])
    archived = ctx.books.archive_book(b["id"])
    assert archived["book_status"] == "ARCHIVED"
    with pytest.raises(BusinessRuleError) as exc_iss_arch:
        ctx.circulation.issue_book(copies[0]["copy_code"], stu_member.member_code)
    assert exc_iss_arch.value.rule_code == "BOOK_INACTIVE"

    restored = ctx.books.restore_book(b["id"])
    assert restored["book_status"] == "ACTIVE"


def test_8_to_18_issue_return_fines_damaged_lost_and_consistency(ctx):
    cm, _, _, _, stu_member = _seed(ctx)
    ctx.set_current_session(cm)

    b = ctx.books.add_book("Algorithms", "Cormen", "Computer Science", copies=5, shelf_location="S1", rack_number="R1")
    copies = [c["copy_code"] for c in ctx.books.list_copies(b["id"])]

    # 8. Issue successfully
    iss_day = date.today() - timedelta(days=20)
    t1 = ctx.circulation.issue_book(copies[0], stu_member.member_code, issue_date=iss_day)
    assert t1["issued_by_user_id"] == cm.id
    assert ctx.books.get_book(b["id"])["available_copies"] == 4

    # 11. Duplicate issue prevention on same copy
    with pytest.raises(BusinessRuleError) as exc_dup:
        ctx.circulation.issue_book(copies[0], stu_member.member_code)
    assert exc_dup.value.rule_code == "COPY_UNAVAILABLE"

    # 10. Borrowing limit exceeded (hold 3 -> 4th fails)
    ctx.circulation.issue_book(copies[1], stu_member.member_code)
    ctx.circulation.issue_book(copies[2], stu_member.member_code)
    with pytest.raises(BusinessRuleError) as exc_lim:
        ctx.circulation.issue_book(copies[3], stu_member.member_code)
    assert exc_lim.value.rule_code == "LOAN_LIMIT_REACHED"

    # 12, 14, 15. Return Good + Overdue days + Fine calculation
    ret_good = ctx.circulation.return_book(copies[0], return_date=date.today(), condition="Good")
    assert ret_good["returned_by_user_id"] == cm.id
    assert ret_good["overdue_days"] == 6
    assert ret_good["fine"] == Decimal("12.00")
    assert ret_good["copy_status"] == "AVAILABLE"
    assert ctx.books.get_book(b["id"])["available_copies"] == 3

    # 13. Duplicate return prevention
    with pytest.raises(BusinessRuleError) as exc_ret_twice:
        ctx.circulation.return_book(copies[0])
    assert exc_ret_twice.value.rule_code == "NOT_ISSUED"

    # 16. Damaged book handling -> WITHDRAWN/Poor, NOT available
    ret_dmg = ctx.circulation.return_book(copies[1], condition="Damaged")
    assert ret_dmg["condition"] == "Damaged"
    assert ret_dmg["copy_status"] == "WITHDRAWN"
    assert ctx.books.get_book(b["id"])["available_copies"] == 3

    # 17. Lost book handling -> LOST/Poor, NOT available
    ret_lost = ctx.circulation.return_book(copies[2], condition="Lost")
    assert ret_lost["condition"] == "Lost"
    assert ret_lost["copy_status"] == "LOST"
    assert ctx.books.get_book(b["id"])["available_copies"] == 3

    # 9. Issue when no copies are available
    b_single = ctx.books.add_book("Single Copy Book", "Author X", "Science", copies=1)
    single_code = ctx.books.list_copies(b_single["id"])[0]["copy_code"]
    ctx.circulation.issue_book(single_code, stu_member.member_code)
    with pytest.raises(BusinessRuleError) as exc_no_copy:
        ctx.circulation.issue_book(single_code, stu_member.member_code)
    assert exc_no_copy.value.rule_code == "COPY_UNAVAILABLE"

    # 18. Inventory consistency & quality audit
    report = ctx.quality.run_checks()
    assert report.pass_rate == 100.0
    qa = ctx.quality.catalog_quality_audit()
    assert qa["incomplete_count"] >= 1  # b_single has no shelf/rack/isbn


def test_19_to_23_rbac_restrictions_ui_smoke_and_db_migration(ctx, app, monkeypatch):
    cm, admin, librarian, student, stu_member = _seed(ctx)
    ctx.set_current_session(cm)
    b = ctx.books.add_book("System Design", "Alex Xu", "Computer Science", copies=1, isbn="9781736049112")
    copy_code = ctx.books.list_copies(b["id"])[0]["copy_code"]

    # Catalog Manager cannot manage admin users or system settings or restore backups
    with pytest.raises(PermissionDeniedError):
        ctx.auth.list_users_safe()
    with pytest.raises(PermissionDeniedError):
        ctx.settings_svc.set("LOAN_PERIOD_DAYS", "30")

    # 19. Student restricted from supply, catalogue, issue, return
    ctx.set_current_session(student)
    for fn in (
        lambda: ctx.supplies.create_supplier("X", "9876543210", "x@y.com"),
        lambda: ctx.books.add_book("No", "No", "Other"),
        lambda: ctx.circulation.issue_book(copy_code, stu_member.member_code),
        lambda: ctx.circulation.return_book(copy_code),
    ):
        with pytest.raises(PermissionDeniedError):
            fn()

    # 20. Admin blocked from routine issue & return by default
    ctx.set_current_session(admin)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.issue_book(copy_code, stu_member.member_code)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.return_book(copy_code)

    # 21. Librarian blocked from routine issue & return & catalogue mutations, while keeping reservations/fines
    ctx.set_current_session(librarian)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.issue_book(copy_code, stu_member.member_code)
    with pytest.raises(PermissionDeniedError):
        ctx.circulation.return_book(copy_code)
    with pytest.raises(PermissionDeniedError):
        ctx.books.add_book("Lib Blocked", "A", "Other")
    res = ctx.reservations.create_reservation(b["id"], stu_member.id)
    assert res["status"] == "PENDING"

    # Catalog Manager UI smoke across combined Issue & Return + all Catalog Manager screens
    ctx.set_current_session(cm)
    for cls in (
        CatalogSupplyWindow,
        CatalogCatalogueWindow,
        CatalogOverdueWindow,
        CatalogActivityWindow,
    ):
        w = cls(ctx)
        w.close()

    # Combined Issue & Return Books page exercises both tabs cleanly on one page without state loss
    combined = CatalogIssueReturnWindow(ctx)
    assert combined.tabs.count() == 2
    assert combined.tabs.tabText(0) == "Issue Book"
    assert combined.tabs.tabText(1) == "Return Book"
    assert combined.btn_issue.isEnabled() is True
    assert combined.btn_return.isEnabled() is True
    combined.student_table.table.selectRow(0)
    combined._on_issue_student_selected()
    selected_sid = combined.lbl_stu_id.text()
    combined.select_tab("return")
    assert combined.tabs.currentIndex() == 1
    combined.select_tab("issue")
    assert combined.lbl_stu_id.text() == selected_sid
    combined.close()

    # 23. DB migration tables & PRAGMA integrity verified
    with ctx.db.session_scope() as session:
        tables = {
            r[0]
            for r in session.execute(text("SELECT name FROM sqlite_master WHERE type='table'")).fetchall()
        }
        assert {"suppliers", "book_supplies", "book_supply_items"} <= tables
        assert session.execute(text("PRAGMA integrity_check")).scalar_one() == "ok"
        assert session.execute(text("PRAGMA foreign_key_check")).fetchall() == []
