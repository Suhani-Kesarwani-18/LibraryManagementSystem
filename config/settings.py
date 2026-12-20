"""Central configuration for the Library Management System.

Every business rule that a librarian might want to tune (loan period, fine rate,
dropdown values) lives here, so the whole application applies the *same* rule
everywhere. This is the TQM principle of standardization.
"""
from __future__ import annotations

import os
from decimal import Decimal
from pathlib import Path

APP_NAME = "LibriQ - Library Management System"
APP_VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
LOG_DIR = BASE_DIR / "logs"
EXPORT_DIR = BASE_DIR / "exports"

# The database location can be overridden (used by the automated tests).
DB_PATH = Path(os.environ.get("LMS_DB_PATH", DATA_DIR / "library.db"))

# ---- Circulation & Library Policy Defaults -----------------------------------
LOAN_PERIOD_DAYS = 14                 # default number of days a copy may be kept
MAX_ACTIVE_LOANS_PER_MEMBER = 3       # a member may hold at most this many copies
RESERVATION_HOLD_DAYS = 3             # default days a reserved book stays on hold
LIBRARY_TIMINGS = "09:00 AM - 05:00 PM"  # default configurable library hours
FINE_ENABLED = True                   # set to False to switch fines off
FINE_PER_DAY = Decimal("2.00")        # fine charged for each overdue day (INR)
FINE_MAX = Decimal("500.00")          # upper limit for one transaction (None = no limit)
CURRENCY_SYMBOL = "\u20b9"            # rupee sign

# ---- Controlled vocabularies (used for dropdown lists AND for validation) -----
BOOK_CATEGORIES = [
    "Computer Science", "Engineering", "Mathematics", "Science", "Management",
    "Literature", "History", "Reference", "Biography", "Self-Help", "Other",
]
MEMBER_TYPES = ["Student", "Faculty", "Staff", "Guest"]
MEMBERSHIP_STATUSES = ["ACTIVE", "INACTIVE", "SUSPENDED"]
COPY_CONDITIONS = ["New", "Good", "Fair", "Poor"]
COPY_STATUSES = ["AVAILABLE", "ISSUED", "LOST", "WITHDRAWN"]
# Official 9 Stakeholder Roles (single source of truth for UI & Admin role assignment)
USER_ROLES = [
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
TRANSACTION_STATUSES = ["Issued", "Overdue", "Returned"]
FINE_STATUSES = ["All", "Paid", "Pending", "Waived", "No Fine"]

# ---- SRS Stakeholder Presets (9 Core RBAC Roles) ----------------------------
STAKEHOLDER_PRESETS = [
    {
        "key": "admin",
        "label": "Administrator",
        "role": "Admin",
        "username": "admin",
        "email": "admin@libriq.local",
        "full_name": "Library Administrator",
        "default_password": "Admin@123",
        "member_type": None,
        "icon": "crown",
        "bg": "#fef3c7",
        "border": "#fcd34d",
        "fg": "#92400e",
        "hover_bg": "#fde68a",
    },
    {
        "key": "librarian",
        "label": "Librarian",
        "role": "Librarian",
        "username": "head_librarian",
        "email": "librarian@libriq.local",
        "full_name": "Kavita Deshmukh",
        "default_password": "Lib@123",
        "member_type": None,
        "icon": "books",
        "bg": "#f0fdfa",
        "border": "#5eead4",
        "fg": "#0f766e",
        "hover_bg": "#ccfbf1",
    },
    {
        "key": "student",
        "label": "Student",
        "role": "Student",
        "username": "student_kiosk",
        "email": "student.kiosk@libriq.local",
        "full_name": "Aarav Student",
        "default_password": "Student@123",
        "member_type": "Student",
        "icon": "graduation_cap",
        "bg": "#ecfdf5",
        "border": "#6ee7b7",
        "fg": "#065f46",
        "hover_bg": "#d1fae5",
    },
    {
        "key": "faculty",
        "label": "Faculty",
        "role": "Faculty",
        "username": "faculty_member",
        "email": "faculty@libriq.local",
        "full_name": "Dr. Anil Verma",
        "default_password": "Faculty@123",
        "member_type": "Faculty",
        "icon": "microscope",
        "bg": "#f5f3ff",
        "border": "#c4b5fd",
        "fg": "#5b21b6",
        "hover_bg": "#ede9fe",
    },
    {
        "key": "management",
        "label": "Management",
        "role": "Management",
        "username": "college_mgmt",
        "email": "management@libriq.local",
        "full_name": "Prof. R. K. Malhotra",
        "default_password": "Mgmt@123",
        "member_type": None,
        "icon": "trend",
        "bg": "#eff6ff",
        "border": "#93c5fd",
        "fg": "#1e40af",
        "hover_bg": "#dbeafe",
    },
    {
        "key": "it_support",
        "label": "IT Support",
        "role": "IT Support",
        "username": "it_support",
        "email": "itsupport@libriq.local",
        "full_name": "Rohan Kapoor (IT)",
        "default_password": "Tech@123",
        "member_type": None,
        "icon": "server",
        "bg": "#ecfeff",
        "border": "#67e8f9",
        "fg": "#155e75",
        "hover_bg": "#cffafe",
    },
    {
        "key": "dba",
        "label": "Database Admin",
        "role": "Database Administrator",
        "username": "db_admin",
        "email": "dba@libriq.local",
        "full_name": "Siddharth Rao (DBA)",
        "default_password": "Dba@123",
        "member_type": None,
        "icon": "database",
        "bg": "#fff7ed",
        "border": "#fdba74",
        "fg": "#9a3412",
        "hover_bg": "#ffedd5",
    },
    {
        "key": "auditor",
        "label": "QA / Auditor",
        "role": "Quality Auditor",
        "username": "meera_auditor",
        "email": "auditor@libriq.local",
        "full_name": "Meera Joshi",
        "default_password": "Audit@123",
        "member_type": None,
        "icon": "quality",
        "bg": "#fff1f2",
        "border": "#fda4af",
        "fg": "#9f1239",
        "hover_bg": "#ffe4e6",
    },
    {
        "key": "catalog",
        "label": "Catalog Manager",
        "role": "Catalog Manager",
        "username": "rahul_catalog",
        "email": "catalog.manager@libriq.local",
        "full_name": "Rahul Verma (Catalog Manager)",
        "default_password": "Catalog@123",
        "member_type": None,
        "icon": "books",
        "bg": "#fff7ed",
        "border": "#fdba74",
        "fg": "#9a3412",
        "hover_bg": "#ffedd5",
    },
]

# ---- Field limits ------------------------------------------------------------
MAX_COPIES_PER_ADD = 100
MIN_PUBLICATION_YEAR = 1000

# ---- Identifier formats ------------------------------------------------------
BOOK_CODE_PREFIX = "BK-"       # e.g. BK-00001
MEMBER_CODE_PREFIX = "MEM-"    # e.g. MEM-00001
