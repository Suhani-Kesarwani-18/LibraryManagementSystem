"""Automated tests for Phase 2: Student Registration, Database Models, and Session RBAC."""
from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication
from sqlalchemy import func, select

from models.member import Member
from models.notification import Notification
from models.reservation import Reservation
from models.setting import LibrarySetting
from models.user import User
from ui.dialogs.register_dialog import RegisterDialog
from ui.windows.main_window import MainWindow


@pytest.fixture()
def app():
    return QApplication.instance() or QApplication([])


# ============================================================================
# 1. Database Schema & Integrity Tests
# ============================================================================

def test_database_schema_models_integrity(ctx):
    """Verify Reservation, Notification, LibrarySetting tables exist and have valid structure."""
    with ctx.db.session_scope() as session:
        # Create a library setting
        setting = LibrarySetting(
            setting_key="MAX_LOAN_DAYS",
            setting_value="14",
            description="Maximum days a standard book copy can be borrowed",
        )
        session.add(setting)
        session.flush()

        loaded_setting = session.scalar(
            select(LibrarySetting).where(LibrarySetting.setting_key == "MAX_LOAN_DAYS")
        )
        assert loaded_setting is not None
        assert loaded_setting.setting_value == "14"

        # Create a notification for admin
        admin = session.scalar(select(User).where(User.username == "admin"))
        assert admin is not None

        notif = Notification(
            user_id=admin.id,
            title="System Alert",
            message="Database models migration verified.",
            is_read=False,
            notification_type="SYSTEM",
        )
        session.add(notif)
        session.flush()

        loaded_notif = session.scalar(
            select(Notification).where(Notification.user_id == admin.id)
        )
        assert loaded_notif is not None
        assert loaded_notif.title == "System Alert"
        assert loaded_notif.is_read is False


# ============================================================================
# 2. Student Registration & Linked Member Tests
# ============================================================================

def test_successful_student_registration_and_linked_member(ctx):
    """Test public student registration creates linked User and Member records atomically."""
    user, member = ctx.auth.register_student(
        full_name="Aarav Sharma",
        email="aarav.sharma@college.edu",
        password="StudentPassword@2026",
        confirm_password="StudentPassword@2026",
        phone="9876543210",
    )

    assert user is not None
    assert member is not None
    assert user.role == "Student"
    assert user.is_active is True
    assert user.email == "aarav.sharma@college.edu"
    assert user.password_hash.startswith("scrypt$")

    assert member.member_type == "Student"
    assert member.status == "ACTIVE"
    assert member.full_name == "Aarav Sharma"
    assert member.email == "aarav.sharma@college.edu"
    assert member.phone == "9876543210"
    assert member.user_id == user.id

    # Verify database persistence
    with ctx.db.session_scope() as session:
        db_user = session.get(User, user.id)
        db_member = session.get(Member, member.id)
        assert db_user is not None
        assert db_member is not None
        assert db_member.user_id == db_user.id
        # Relationship back_populates verification
        assert db_user.member_profile.id == db_member.id
        assert db_member.user.id == db_user.id


def test_student_registration_with_optional_phone(ctx):
    """Test registration succeeds when phone is omitted, generating valid unique phone."""
    user, member = ctx.auth.register_student(
        full_name="Priya Patel",
        email="priya.patel@college.edu",
        password="PriyaSecret@123",
        confirm_password="PriyaSecret@123",
        phone=None,
    )

    assert user is not None
    assert member is not None
    assert member.user_id == user.id
    assert len(member.phone) == 10
    assert member.phone.startswith("90")


def test_duplicate_email_rejection(ctx):
    """Test that registration rejects an email address already registered."""
    ctx.auth.register_student(
        full_name="Original User",
        email="duplicate.test@college.edu",
        password="Password123!",
        confirm_password="Password123!",
        phone="9123456780",
    )

    with pytest.raises(ValueError, match="already registered"):
        ctx.auth.register_student(
            full_name="Another User",
            email="duplicate.test@college.edu",
            password="AnotherPassword123!",
            confirm_password="AnotherPassword123!",
            phone="9123456781",
        )


def test_invalid_registration_data_validation(ctx):
    """Test validation errors for empty fields, bad email format, short and mismatched passwords."""
    # Empty full name
    with pytest.raises(ValueError, match="Full name cannot be empty"):
        ctx.auth.register_student("", "valid@college.edu", "Password123", "Password123")

    # Invalid email format
    with pytest.raises(ValueError, match="valid email"):
        ctx.auth.register_student("Valid Name", "invalid-email-address", "Password123", "Password123")

    # Password too short (< 6 characters)
    with pytest.raises(ValueError, match="at least 6 characters"):
        ctx.auth.register_student("Valid Name", "valid@college.edu", "123", "123")

    # Passwords do not match
    with pytest.raises(ValueError, match="Passwords do not match"):
        ctx.auth.register_student("Valid Name", "valid@college.edu", "Password123", "DifferentPassword123")


def test_public_registration_never_allows_admin_role(ctx):
    """Verify that public student registration strictly sets role='Student' and never 'Admin'."""
    user, member = ctx.auth.register_student(
        full_name="Test Student",
        email="test.student@college.edu",
        password="StudentSecure@123",
        confirm_password="StudentSecure@123",
    )

    assert user.role == "Student"
    assert user.role != "Admin"
    assert member.member_type == "Student"
    assert member.member_type != "Staff"


# ============================================================================
# 3. Authentication & Login Tests for Registered Students
# ============================================================================

def test_successful_student_login_by_email_and_username(ctx):
    """Registered student can authenticate using either their email or username."""
    user, member = ctx.auth.register_student(
        full_name="Kavita Rao",
        email="kavita.rao@college.edu",
        password="KavitaPass@2026",
        confirm_password="KavitaPass@2026",
        phone="9988776655",
    )

    # 1. Login by Email
    login_by_email = ctx.auth.authenticate("kavita.rao@college.edu", "KavitaPass@2026")
    assert login_by_email is not None
    assert login_by_email.id == user.id
    assert login_by_email.role == "Student"

    # 2. Login by Username
    login_by_username = ctx.auth.authenticate(user.username, "KavitaPass@2026")
    assert login_by_username is not None
    assert login_by_username.id == user.id

    # 3. Case-insensitive login
    login_case = ctx.auth.authenticate("KAVITA.RAO@COLLEGE.EDU", "KavitaPass@2026")
    assert login_case is not None
    assert login_case.id == user.id


def test_incorrect_login_credentials(ctx):
    """Authentication fails for wrong password and unknown identifiers."""
    ctx.auth.register_student(
        full_name="Rohan Verma",
        email="rohan.verma@college.edu",
        password="CorrectPassword@1",
        confirm_password="CorrectPassword@1",
    )

    # Wrong password
    assert ctx.auth.authenticate("rohan.verma@college.edu", "WrongPassword!") is None
    assert ctx.auth.last_failure_reason == "INVALID_PASSWORD"

    # Nonexistent identifier
    assert ctx.auth.authenticate("nobody@college.edu", "AnyPassword") is None
    assert ctx.auth.last_failure_reason == "USER_NOT_FOUND"


# ============================================================================
# 4. Session Handling & Role-Based Access Control (RBAC) Tests
# ============================================================================

def test_admin_and_student_role_separation_in_main_window(ctx, app):
    """Students should only have access to Student modules; Admins have access to all modules."""
    # 1. Create a student user
    student_user, _ = ctx.auth.register_student(
        full_name="Devan Singh",
        email="devan.singh@college.edu",
        password="DevanPassword@123",
        confirm_password="DevanPassword@123",
    )

    student_window = MainWindow(ctx, current_user=student_user)
    student_page_names = [name for name, _ in student_window.pages]

    # Student has access to Dashboard and student book catalog
    assert "Dashboard" in student_page_names
    assert "Browse Books" in student_page_names

    # Student CANNOT access administrative modules
    assert "Books" not in student_page_names
    assert "Members" not in student_page_names
    assert "Issue / Return" not in student_page_names
    assert "Data Quality" not in student_page_names
    assert "Reports" not in student_page_names
    assert "Reports" not in student_page_names

    assert student_window.is_student is True
    assert student_window.initials == "DS"
    student_window.close()

    # 2. Admin User
    admin_user = ctx.auth.authenticate("admin", "Admin@123")
    admin_window = MainWindow(ctx, current_user=admin_user)
    admin_page_names = [name for name, _ in admin_window.pages]

    # Admin manages administrative modules; Issue / Return is restricted to Librarian unless delegated
    assert "Dashboard" in admin_page_names
    assert "Books" in admin_page_names
    assert "Members" in admin_page_names
    assert "Issue / Return" not in admin_page_names
    assert "Search" in admin_page_names
    assert "Data Quality" in admin_page_names
    assert "Reports" in admin_page_names
    assert "Help" in admin_page_names

    assert admin_window.is_student is False
    admin_window.close()


def test_logout_and_session_clearing(ctx, app):
    """Test logout clears session context and emits signal."""
    user = ctx.auth.authenticate("admin", "Admin@123")
    ctx.set_current_user(user.username)
    assert ctx.audit.current_user == "admin"

    window = MainWindow(ctx, current_user=user)
    logout_emitted = []
    window.logout_requested.connect(lambda: logout_emitted.append(True))

    # Trigger logout
    window.logout_requested.emit()
    assert len(logout_emitted) == 1

    # Session clearing
    ctx.set_current_user(None)
    assert ctx.audit.current_user is None
    window.close()


# ============================================================================
# 5. RegisterDialog UI Integration Test
# ============================================================================

def test_register_dialog_student_flow(ctx, app):
    """Verify RegisterDialog completes end-to-end student creation through PySide6 controls."""
    dlg = RegisterDialog(None, ctx.auth, prefill_identifier="anita@college.edu")
    assert dlg.txt_email.text() == "anita@college.edu"

    dlg.txt_name.setText("Anita Roy")
    dlg.txt_pw.setText("AnitaPass@123")
    dlg.txt_cpw.setText("AnitaPass@123")
    dlg._on_submit()

    assert dlg.created_username != ""
    assert dlg.created_email == "anita@college.edu"

    # Authenticate new student
    auth_user = ctx.auth.authenticate(dlg.created_username, "AnitaPass@123")
    assert auth_user is not None
    assert auth_user.role == "Student"
    assert auth_user.full_name == "Anita Roy"

