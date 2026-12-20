"""Central Role-Based Access Control (RBAC) policy and service-layer enforcement."""
from __future__ import annotations

from validators.errors import PermissionDeniedError

# ---- Granular Permission Constants -----------------------------------------
PERM_MANAGE_BOOKS = "manage_books"
PERM_DELETE_BOOKS = "delete_books"
PERM_MANAGE_COPIES = "manage_copies"
PERM_MANAGE_SUPPLIERS = "manage_suppliers"
PERM_MANAGE_SUPPLIES = "manage_supplies"
PERM_VERIFY_SUPPLIES = "verify_supplies"
PERM_MANAGE_MEMBERS = "manage_members"
PERM_DELETE_MEMBERS = "delete_members"
PERM_CIRCULATE = "circulate"
PERM_MANAGE_RESERVATIONS = "manage_reservations"
PERM_MANAGE_FINES = "manage_fines"
PERM_VIEW_REPORTS = "view_reports"
PERM_EXPORT_REPORTS = "export_reports"
PERM_VIEW_QUALITY = "view_quality"
PERM_MANAGE_QUALITY = "manage_quality"
PERM_MANAGE_USERS = "manage_users"
PERM_MANAGE_SETTINGS = "manage_settings"
PERM_BACKUP_DB = "backup_db"
PERM_RESTORE_DB = "restore_db"
PERM_VIEW_LOGS = "view_logs"
PERM_VIEW_DB_HEALTH = "view_db_health"
PERM_MANAGE_SUPPORT = "manage_support"
PERM_SELF_PORTAL = "self_portal"

PATRON_ROLES = frozenset({"Student", "Faculty", "Researcher", "Staff", "Guest"})

# ---- Canonical Role Normalization ------------------------------------------
_ROLE_ALIASES = {
    "admin": "Admin",
    "administrator": "Admin",
    "library admin": "Admin",
    "library administrator": "Admin",
    "librarian": "Librarian",
    "head librarian": "Librarian",
    "circulation staff": "Circulation Staff",
    "catalog manager": "Catalog Manager",
    "student": "Student",
    "student (kiosk)": "Student",
    "faculty": "Faculty",
    "faculty member": "Faculty",
    "researcher": "Researcher",
    "staff": "Staff",
    "staff member": "Staff",
    "guest": "Guest",
    "guest visitor": "Guest",
    "management": "Management",
    "college management": "Management",
    "dean": "Management",
    "it support": "IT Support",
    "it": "IT Support",
    "dba": "Database Administrator",
    "database administrator": "Database Administrator",
    "quality auditor": "Quality Auditor",
    "qa / auditor": "Quality Auditor",
    "auditor": "Quality Auditor",
    "qa": "Quality Auditor",
}


def normalize_role(role: str | None) -> str | None:
    if not role:
        return None
    cleaned = str(role).strip().lower()
    return _ROLE_ALIASES.get(cleaned, str(role).strip())


# ---- Role -> Permission Matrix ---------------------------------------------
ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "Admin": frozenset({
        PERM_MANAGE_BOOKS,
        PERM_DELETE_BOOKS,
        PERM_MANAGE_COPIES,
        PERM_MANAGE_MEMBERS,
        PERM_DELETE_MEMBERS,
        PERM_MANAGE_RESERVATIONS,
        PERM_MANAGE_FINES,
        PERM_VIEW_REPORTS,
        PERM_EXPORT_REPORTS,
        PERM_VIEW_QUALITY,
        PERM_MANAGE_QUALITY,
        PERM_MANAGE_USERS,
        PERM_MANAGE_SETTINGS,
        PERM_BACKUP_DB,
        PERM_RESTORE_DB,
        PERM_VIEW_LOGS,
        PERM_VIEW_DB_HEALTH,
        PERM_MANAGE_SUPPORT,
    }),
    "Librarian": frozenset({
        PERM_MANAGE_RESERVATIONS,
        PERM_MANAGE_FINES,
        PERM_VIEW_REPORTS,
        PERM_EXPORT_REPORTS,
    }),
    "Circulation Staff": frozenset({
        PERM_MANAGE_MEMBERS,
        PERM_MANAGE_RESERVATIONS,
        PERM_MANAGE_FINES,
    }),
    "Catalog Manager": frozenset({
        PERM_MANAGE_BOOKS,
        PERM_DELETE_BOOKS,
        PERM_MANAGE_COPIES,
        PERM_MANAGE_SUPPLIERS,
        PERM_MANAGE_SUPPLIES,
        PERM_VERIFY_SUPPLIES,
        PERM_CIRCULATE,
        PERM_MANAGE_RESERVATIONS,
        PERM_MANAGE_FINES,
        PERM_VIEW_REPORTS,
        PERM_EXPORT_REPORTS,
        PERM_VIEW_QUALITY,
        PERM_MANAGE_QUALITY,
    }),
    "Student": frozenset({PERM_SELF_PORTAL}),
    "Faculty": frozenset({PERM_SELF_PORTAL}),
    "Researcher": frozenset({PERM_SELF_PORTAL}),
    "Staff": frozenset({PERM_SELF_PORTAL}),
    "Guest": frozenset({PERM_SELF_PORTAL}),
    "Management": frozenset({
        PERM_VIEW_REPORTS,
        PERM_EXPORT_REPORTS,
        PERM_VIEW_QUALITY,
    }),
    "IT Support": frozenset({
        PERM_VIEW_LOGS,
        PERM_VIEW_DB_HEALTH,
        PERM_MANAGE_SUPPORT,
    }),
    "Database Administrator": frozenset({
        PERM_BACKUP_DB,
        PERM_RESTORE_DB,
        PERM_VIEW_DB_HEALTH,
        PERM_VIEW_QUALITY,
        PERM_VIEW_LOGS,
    }),
    "Quality Auditor": frozenset({
        PERM_VIEW_QUALITY,
        PERM_MANAGE_QUALITY,
        PERM_VIEW_REPORTS,
        PERM_EXPORT_REPORTS,
    }),
}


def has_permission(role: str | None, permission: str) -> bool:
    canonical = normalize_role(role)
    if canonical is None:
        return False
    return permission in ROLE_PERMISSIONS.get(canonical, frozenset())


def has_session_permission(audit, permission: str) -> bool:
    """Check whether the active session holds ``permission``, including explicit Librarian delegation."""
    role = getattr(audit, "current_role", None)
    if role is None:
        return True
    if has_permission(role, permission):
        return True
    if permission == PERM_CIRCULATE and bool(getattr(audit, "explicit_circulate", False)):
        return True
    return False


def enforce_permission(audit, permission: str, operation: str) -> None:
    """Verify active session role holds ``permission``; no-op if no active session role is bound."""
    role = getattr(audit, "current_role", None)
    if role is None:
        return  # internal/fixture call without authenticated session
    canonical = normalize_role(role)
    allowed = has_permission(canonical, permission) or (
        permission == PERM_CIRCULATE and bool(getattr(audit, "explicit_circulate", False))
    )
    if not allowed:
        if permission == PERM_CIRCULATE:
            msg = "Access denied. Only the authorized Catalog Manager can perform routine Book Issue and Return operations."
        else:
            msg = (
                f"Access denied: role '{canonical}' is not authorized to perform '{operation}' "
                f"(missing permission: {permission})."
            )
        audit.log_activity(
            "UNAUTHORIZED_ACCESS",
            msg,
            entity_type="Security",
            entity_ref=permission,
            result="DENIED",
        )
        audit.record_quality_event("INVALID_OPERATION", "Security", msg, None, "PERMISSION_DENIED")
        raise PermissionDeniedError(msg)


def enforce_patron_ownership(audit, target_user_id: int | None, operation: str) -> None:
    """Ensure patron roles can access only records linked to their own user ID."""
    role = normalize_role(getattr(audit, "current_role", None))
    if role is None or role not in PATRON_ROLES:
        return
    session_uid = getattr(audit, "current_user_id", None)
    if session_uid is None or target_user_id != session_uid:
        msg = f"Privacy enforcement: '{role}' accounts may only access their own records ({operation})."
        audit.log_activity(
            "UNAUTHORIZED_ACCESS",
            msg,
            entity_type="Security",
            entity_ref=operation,
            result="DENIED",
        )
        raise PermissionDeniedError(msg)
