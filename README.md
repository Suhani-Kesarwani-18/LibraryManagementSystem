# LibriQ – Library Management System (TQM Edition)

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/GUI-PySide6%20Qt6-teal.svg)](https://wiki.qt.io/Qt_for_Python)
[![Database](https://img.shields.io/badge/Database-SQLite%203%20%2B%20SQLAlchemy%202.0-green.svg)](https://www.sqlalchemy.org/)
[![Quality](https://img.shields.io/badge/TQM-Poka--Yoke%20%7C%20PDCA-orange.svg)]()
[![Tests](https://img.shields.io/badge/Tests-231%20Passed%20%7C%20100%25-brightgreen.svg)]()

**LibriQ** is a desktop-based, enterprise-grade Library Management System architected for Total Quality Management (TQM) evaluation and academic excellence. Its primary quality objective is **Data Accuracy and Defect Prevention at the Source (Poka-Yoke)**.

---

## 1. Key Highlights & Architectural Strengths

- **Zero-Defect Architecture (Poka-Yoke)**: Defect prevention enforced simultaneously across UI input masks, centralized business validators, service layer invariants, and SQLite database constraints (`FOREIGN KEY`, `CHECK`, `UNIQUE`, `ON DELETE RESTRICT`).
- **Strict Multi-Stakeholder RBAC (`services/permissions.py`)**: Enforced in both the service layer and PySide6 navigation across **9 Core Stakeholders** (`Administrator`, `Librarian`, `Student`, `Faculty` with Academic/Researcher view, `College Management` read-only, `IT Support`, `Database Administrator`, `Quality Assurance / Auditor`, and `Catalog Manager`):
  - **Administrator Portal**: Manages Books, Physical Book Copies, Members, Reports (`12` real-time reports including `User Activity`), TQM Data Quality, User & Role Management (strict 9 official stakeholder role dropdown, search, edit user details, atomic Student/Faculty `Member` card creation/linking, account activation/deactivation, explicit Issue/Return delegation), System Settings (`LIBRARY_TIMINGS`, `RESERVATION_HOLD_DAYS`, loan rules, fines), and Backup/Restore. **Issue & Return operations are restricted by default** unless explicitly delegated circulation authority.
  - **Catalog Manager Desk (`rahul_catalog`)**: Full operational portal featuring **Book Supply Management** (external suppliers, draft receipts, verified stock ingestion), **Book Catalogue Management** (metadata, language, shelf/rack locations, copy additions to existing ISBNs, safe archival, TQM quality checks), combined **Issue & Return Books** (`Issue Book` with active reservation fulfillment selector & `Return Book` tabs with `Good`/`Damaged`/`Lost` condition handling), **Circulation History**, **Overdue Books & Fines**, and reports.
  - **Librarian Desk (`head_librarian`)**: Dedicated workspace for Student Search, Book Search (with Publisher & live copy availability), Reservations Management, Fine Management, Circulation History, Notifications, authorized **Reports**, and Help (routine issue/return reserved for Catalog Manager by default).
  - **Student & Faculty Portals**: Personalized 10-page self-service portals (`Dashboard`, catalog/loans/reservations/history/fines/notifications/profile/`Settings`/`Help`) with strict service-layer record isolation (`Academic / Research` catalog filtering for Faculty).
  - **Executive, QA & Technical Consoles**: Read-only **College Management** analytics (monthly trends, category distribution, inventory availability pie chart, book popularity), **QA / Auditor** Poka-Yoke, Read-Only Audit Logs & live PDCA console, **IT Support** telemetry, Support Ticket tracking & Diagnostic Report export (zero secrets), and **Database Administrator** SQLite `PRAGMA` diagnostics, backup archive verification & confirmed recovery. Every stakeholder dashboard displays **exactly one `Log Out` button** in the sidebar footer.
- **Cryptographic Authentication**: Zero plaintext passwords; modern `scrypt` hashing with 16-byte cryptographically secure random salts; constant-time password verification; rate-limiting defense against brute-force attacks.
- **Automated Circulation & Financial Tracking**: Configurable loan periods, automated due dates, dynamic overdue fine calculations, fine settlements (`PAID`), auditable waivers (`WAIVED`), and hold request queue management.
- **Reporting & Business Intelligence**: 12 analytical report engines (including User Activity & Audit Report and Supply Receipt Report) with live preview and one-click export to **PDF (ReportLab)**, **Excel (OpenPyXL)**, and **CSV (Pandas)**.
- **Disaster Recovery & Dynamic Policy Management**: Online SQLite snapshot backups, archive integrity verification, atomic restores with pre-restore safety copies, and dynamic policy configuration stored in the database.
- **100% Automated Test Coverage**: **231 automated unit, RBAC, UI, and integration tests** passing across 25 test suites.

---

## 2. Technology Stack

| Layer | Technology / Library | Role |
|---|---|---|
| **Programming Language** | Python 3.10+ (tested on Python 3.13) | Core application logic |
| **GUI Framework** | PySide6 (Qt 6 for Python) | Desktop UI, responsive layouts, vector SVG icons |
| **Database** | SQLite 3 (`data/library.db`) | Relational transactional persistence |
| **ORM & Data Access** | SQLAlchemy 2.0 | Type-safe ORM, session scoping, migrations |
| **Analytics & Data Processing** | Pandas & NumPy | Data aggregation, reporting, metrics computation |
| **Data Visualization** | Matplotlib (Agg / Qt backend) | Pareto defect charts, compliance trends |
| **Document Generation** | ReportLab & OpenPyXL | Formatted PDF publishing, native Excel exports |
| **Quality testing** | pytest & pytest-qt | Automated test suite (231 passing tests) |

---

## 3. System Architecture

```
                  ┌────────────────────────────────────────┐
                  │    User Interface Layer (PySide6)      │
                  │   Admin Portal  │   Student Portal     │
                  └──────────────────┬─────────────────────┘
                                     │
                  ┌──────────────────▼─────────────────────┐
                  │          Service Layer (IoC)           │
                  │  AuthService     │ CirculationService  │
                  │  BookService     │ ReservationService  │
                  │  MemberService   │ NotificationService │
                  │  SettingService  │ BackupService       │
                  │  ExportService   │ QualityService      │
                  └──────────────────┬─────────────────────┘
                                     │
                  ┌──────────────────▼─────────────────────┐
                  │      Repository & Validation Layer     │
                  │  BookRepo        │ MemberRepo          │
                  │  TxnRepo         │ ReservationRepo     │
                  │  Poka-Yoke Rules │ Checksum Validators │
                  └──────────────────┬─────────────────────┘
                                     │
                  ┌──────────────────▼─────────────────────┐
                  │      Database Layer (SQLite + ORM)     │
                  │  Foreign Keys    │ Partial Indexes     │
                  │  Check Contraints│ Integrity Checks    │
                  └────────────────────────────────────────┘
```

---

## 4. Feature Summary by Module

### A. Administrator Modules
1. **Dashboard**: High-level KPIs (Total Titles, Physical Copies, Active Loans, Overdue Books, Registered Patrons, Quality Pass Rate), visual circulation trend charts, and real-time audit ledger.
2. **Book Management**: Full CRUD bibliographic cataloging, ISBN-10/13 checksum validation, physical barcode copy tracking, shelf location, category classification, search-before-add dialog, and duplicate prevention.
3. **Member Management**: Patron registration, auto-sequencing Member IDs (`MEM-00001`), unique email/phone enforcement, member status lifecycle (`ACTIVE`, `INACTIVE`, `SUSPENDED`), borrowing history inspection, and outstanding fines breakdown.
4. **Circulation Counter**:
   - **Book Issue**: Member and copy auto-complete, available copy verification, auto-calculated due date, maximum loan quota enforcement.
   - **Book Return**: Real-time overdue calculation, fine assessment, copy restoration to available status.
   - **Fine Management**: Ledger of fines, recording fine collections (`PAID`), auditable fine waivers (`WAIVED`) with mandatory justification.
   - **Reservations Queue**: Patron hold queue management, stock arrival notification, fulfillment tracking, hold cancellation.
5. **Catalog Search**: Fast unified search across books and patrons with dynamic suggestions and availability filters.
6. **Data Quality (TQM)**: Continuous quality monitoring, 8 real-time quality cards, baseline snapshot recording, anomaly detection, Pareto defect analysis, and PDCA continuous improvement cycle.
7. **Reports & Exports**: 12 real-time analytical reports with one-click export to PDF, Excel, and CSV.
8. **Disaster Recovery & Settings**: Instant database backups, integrity verification, point-in-time restoration, and dynamic library policy tuning.

### B. Student Portal (10 Modules)
1. **Dashboard**: Personalized welcome banner, 4 live KPI cards (Active Loans, Overdue Books, Active Holds, Outstanding Fines), loan countdown alerts, and library guidelines.
2. **Browse Books**: Student catalog exploration with real-time shelf status and direct "Reserve Book / Place Hold" action.
3. **My Issued Books**: Active borrowed items, countdown of days remaining, overdue warnings, and running fine calculations.
4. **My Reservations**: Active and historical hold requests with one-click cancellation.
5. **Borrowing History**: Complete historical reading ledger of all past returned loans with search and date filters.
6. **My Fines**: Financial balance statement detailing overdue instances, fee breakdowns, paid fees, and clear settlement instructions.
7. **Notifications**: In-app notice inbox for due-date reminders, hold pickup notifications, and library circulars.
8. **My Profile**: Institutional patron record card and secure self-service password update.
9. **Settings**: Alert preferences (due date notice lead time, hold ready alerts) and semester reading goals.
10. **Logout**: Clean session clearance returning to the login window.

---

## 5. Total Quality Management (TQM) Implementation

LibriQ embeds core TQM principles into software engineering:

- **Poka-Yoke (Mistake Proofing)**:
  - Form field masking for phone numbers (`9876543210`), member codes (`MEM-00001`), publication years, and dates.
  - Strict algorithmic checksum validation for ISBN-10 and ISBN-13.
  - Two-tier duplicate detection: soft-matching warning with override confirmation for duplicate titles; hard block for duplicate ISBNs, emails, and phone numbers.
  - Confirmation dialogs where the default selected button is **Cancel** (destructive actions require explicit affirmative consent).
  - Deletion of books or patrons with transaction history is strictly blocked (`ON DELETE RESTRICT`) to preserve audit compliance.
- **PDCA (Plan-Do-Check-Act) Quality Cycle**:
  - **Plan**: Standardized library rules, borrowing quotas, and data schemas.
  - **Do**: Enforce defect prevention at data entry.
  - **Check**: The Data Quality audit center inspects 100% of live database records against formal quality rules.
  - **Act**: Immediate corrective actions and historical snapshot trend analysis.

---

## 6. Installation & Quick Start

### Prerequisites
- Python 3.10, 3.11, 3.12, or 3.13
- Windows 10/11 (or Linux/macOS with X11/Wayland)

### Setup Instructions

```powershell
# 1. Navigate to project root
cd c:\Users\kesar\Downloads\library_management_system

# 2. Create and activate a virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt

# 4. Launch the application
python main.py
```

### Single-Page Login & Role Routing Flow
LibriQ uses a streamlined single-page authentication flow: **Login Page → Verified Database RBAC → Role-Based Dashboard**.
1. **Sign In**: Enter username/email and password, or use one of the **9 SRS Stakeholder Presets (1-Click Login)** directly on the sign-in card.
2. **Poka-Yoke RBAC Guard**: Both session routing (`main.py`) and the backend service layer (`services/permissions.py`) verify the authenticated user's database role. Unauthorized service mutations raise `PermissionDeniedError`.
3. **Strict Catalog Manager Circulation & Supply Control**: Routine Book Issue, Book Return (`Good`/`Damaged`/`Lost`), and Book Supply Verification (`DRAFT` -> `VERIFIED` stock addition) are restricted to the **Catalog Manager** (`rahul_catalog`). Administrator, Student, and Librarian accounts are blocked from routine issue/return by default unless explicitly delegated via `EXPLICIT_CIRCULATION_USER_ID`. Every issue, return, and supply confirmation logs the operator's user ID to `activity_logs`.

### Stakeholder Demonstration Credentials
| Role | Username | Password | Access Scope |
|---|---|---|---|
| **Administrator** | `admin` | `Admin@123` | Full library, user, policy & backup management |
| **Catalog Manager** | `rahul_catalog` | `Catalog@123` | Book supply verification, catalogue CRUD & routine Issue/Return |
| **Librarian** | `head_librarian` | `Lib@123` | Reservations, fines, student/book search & alerts |
| **Student** | `student_kiosk` | `Student@123` | Personal Student Portal (isolated records) |
| **Faculty** | `faculty_member` | `Faculty@123` | Faculty Portal with Academic/Research filter |
| **Management** | `college_mgmt` | `Mgmt@123` | Read-only executive KPIs, trends & reports |
| **IT Support** | `it_support` | `Tech@123` | System monitoring, error logs & masked alerts |
| **Database Admin** | `db_admin` | `Dba@123` | SQLite integrity checks & confirmed recovery |
| **QA / Auditor** | `meera_auditor` | `Audit@123` | TQM audits, defect logs, PDCA & quality reports |

- **Public Student Registration**: Click **"Create Account"** on the login screen to register as a new student instantly (`Student` role only).

---

## 7. Running the Automated Test Suite

To run the full suite of **231 automated tests**:

```powershell
pytest -q
```

To run specific module test suites:

```powershell
pytest tests/test_stakeholders.py tests/test_all_stakeholders_workflows.py -v
pytest tests/test_student_portal.py -v
pytest tests/test_circulation_phase3cd.py -v
pytest tests/test_backup_settings_phase56.py -v
```

---

## 8. Documentation

- [User Manual](USER_MANUAL.md): Step-by-step operator and student user guide.
- [Technical Documentation](TECHNICAL_DOCUMENTATION.md): Deep-dive system architecture, database schema, and API reference.
- [TQM Mapping](docs/TQM_MAPPING.md): Academic matrix mapping TQM principles to software components.
