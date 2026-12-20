"""Unit tests for AuthService, password hashing, and database authentication."""
from __future__ import annotations

import pytest
from services.security import hash_password, verify_password


def test_password_hashing_and_verification():
    pw = "SuperSecure@Library2026"
    hashed = hash_password(pw)

    assert hashed.startswith("scrypt$")
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword", hashed) is False
    assert verify_password("", hashed) is False
    assert verify_password(pw, "invalid_hash_string") is False


def test_salt_randomness():
    pw = "SamePassword123!"
    h1 = hash_password(pw)
    h2 = hash_password(pw)
    assert h1 != h2
    assert verify_password(pw, h1) is True
    assert verify_password(pw, h2) is True


def test_auth_service_initial_admin_creation(ctx):
    # AppContext.__init__ already calls ensure_initial_admin()
    user = ctx.auth.authenticate("admin", "Admin@123")
    assert user is not None
    assert user.username == "admin"
    assert user.role == "Admin"
    assert user.is_active is True

    # Case-insensitive username and email authentication
    user_by_email = ctx.auth.authenticate("ADMIN@LIBRIQ.LOCAL", "Admin@123")
    assert user_by_email is not None
    assert user_by_email.id == user.id

    # Idempotent bootstrap: calling ensure_initial_admin again does nothing
    created, msg = ctx.auth.ensure_initial_admin()
    assert created is False


def test_auth_service_invalid_credentials_rejected(ctx):
    # Wrong password
    user = ctx.auth.authenticate("admin", "IncorrectPassword!")
    assert user is None

    # Unknown user
    user = ctx.auth.authenticate("nonexistent_user", "Admin@123")
    assert user is None

    # Empty inputs
    assert ctx.auth.authenticate("", "Admin@123") is None
    assert ctx.auth.authenticate("admin", "") is None


def test_auth_service_inactive_user_rejected(ctx):
    # Deactivate admin user
    with ctx.db.session_scope() as session:
        from models.user import User
        from sqlalchemy import select
        u = session.execute(select(User).where(User.username == "admin")).scalar_one()
        u.is_active = False

    user = ctx.auth.authenticate("admin", "Admin@123")
    assert user is None


def test_mask_identifier():
    from services.security import mask_identifier

    assert mask_identifier("admin") == "ad***n"
    assert mask_identifier("kesarwani@12") == "ke***i@12"
    assert mask_identifier("kesarwani.suhani05@gmail.com") == "ke***5@gmail.com"
    assert mask_identifier("a@b.com") == "a***@b.com"
    assert mask_identifier("ab") == "a***"
    assert mask_identifier("a") == "a***"
    assert mask_identifier("") == "***"


def test_auth_failed_log_masks_identifier_and_never_exposes_password(ctx):
    secret_pass = "VerySecretPassword123!"
    # Attempt authentication with unknown email
    user = ctx.auth.authenticate("john.librarian@libriq.local", secret_pass)
    assert user is None

    # Verify audit logs
    activities = ctx.audit.recent_activities(limit=10)
    failed_logs = [a for a in activities if a["event_type"] == "AUTH_FAILED"]
    assert len(failed_logs) > 0

    latest_fail = failed_logs[0]
    # Sensitive password and full plaintext email must NOT be exposed
    assert secret_pass not in latest_fail["description"]
    assert "john.librarian@libriq.local" not in latest_fail["description"]
    assert "jo***n@libriq.local" in latest_fail["description"]


def test_safe_admin_creation_when_missing(ctx):
    # Test programmatic admin creation with safe password hashing
    new_admin = ctx.auth.create_admin(
        username="secadmin",
        password="SafePassword@2026",
        email="secadmin@libriq.local",
        full_name="Security Admin",
    )
    assert new_admin.username == "secadmin"
    assert new_admin.role == "Admin"
    assert new_admin.password_hash.startswith("scrypt$")

    # Verify authentication works with correct credentials
    auth_user = ctx.auth.authenticate("secadmin", "SafePassword@2026")
    assert auth_user is not None
    assert auth_user.username == "secadmin"

    # Verify incorrect password rejected
    assert ctx.auth.authenticate("secadmin", "WrongPass") is None


def test_auth_failure_reasons(ctx):
    # Empty identifier
    assert ctx.auth.authenticate("", "Admin@123") is None
    assert ctx.auth.last_failure_reason == "EMPTY_IDENTIFIER"

    # Empty password
    assert ctx.auth.authenticate("admin", "") is None
    assert ctx.auth.last_failure_reason == "EMPTY_PASSWORD"

    # User not found
    assert ctx.auth.authenticate("nonexistent", "Admin@123") is None
    assert ctx.auth.last_failure_reason == "USER_NOT_FOUND"

    # Wrong password
    assert ctx.auth.authenticate("admin", "Incorrect") is None
    assert ctx.auth.last_failure_reason == "INVALID_PASSWORD"

    # Success clears failure reason
    user = ctx.auth.authenticate("admin", "Admin@123")
    assert user is not None
    assert ctx.auth.last_failure_reason is None


def test_reset_password(ctx):
    # Reset existing user password
    success = ctx.auth.reset_password("admin", "NewAdminSecret@2026")
    assert success is True

    # Old password no longer works
    assert ctx.auth.authenticate("admin", "Admin@123") is None

    # New password works
    assert ctx.auth.authenticate("admin", "NewAdminSecret@2026") is not None

    # Reset unknown user returns False
    assert ctx.auth.reset_password("unknown_user", "Pass123") is False


