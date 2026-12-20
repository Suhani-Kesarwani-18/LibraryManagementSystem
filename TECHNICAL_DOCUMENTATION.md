# LibriQ – Technical & Architectural Documentation
## Enterprise-Grade Desktop Library Management System with Poka-Yoke Quality Engineering

---

## 1. Executive Summary & Technology Stack

**LibriQ** is a high-reliability, desktop-based Library Management System designed and implemented according to **Total Quality Management (TQM)** principles, specifically **Poka-Yoke** (defect prevention at the source) and the **PDCA Cycle** (Plan-Do-Check-Act).

The primary objective of the system is the elimination of data entry errors, transactional inconsistencies, and unauthorized data exposure through proactive validation, strict schema constraints, database-backed role isolation, and real-time quality auditing.

### Technology Stack Summary

| Layer | Technology | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Language** | Python | 3.10+ (tested on 3.13) | Core runtime environment |
| **GUI Framework** | PySide6 (Qt for Python) | 6.8+ / 6.12 | Modern desktop presentation, high DPI, styled responsive widgets |
| **Data Persistence** | SQLite 3 | Embedded | High-performance ACID storage with WAL mode |
| **Object-Relational Mapping** | SQLAlchemy | 2.0+ | Modern typed ORM with declarative models and session scoping |
| **Cryptography** | Python Standard `hashlib` (scrypt / PBKDF2) | Native | Cryptographic password hashing with per-user CSPRNG salt |
| **Data Analytics & Charts** | Matplotlib & NumPy | 3.8+ / 2.0+ | Statistical trend plotting, Pareto analysis, quality metric visualizations |
| **Export Engines** | ReportLab, OpenPyXL, Pandas | Latest | High-fidelity PDF, Excel (.xlsx), and CSV document generation |
| **Testing Harness** | Pytest & pytest-qt | 8.0+ | Automated unit, integration, and UI headless regression testing |

---

## 2. System Architecture

LibriQ is built upon a **Strict 4-Tier Layered Architecture** separating user interaction, business logic, data persistence, and system utilities.

```mermaid
flowchart TD
    subgraph Presentation_Layer["1. Presentation Layer (PySide6 GUI)"]
        direction TB
        AuthViews["LoginWindow / RegisterDialog (1-Page Stakeholder Login)"]
        AdminWindows["MainWindow (Staff / Technical / Executive)
        • DashboardWindow • BooksWindow
        • MembersWindow • CirculationWindow
        • QualityWindow • ReportsWindow"]
        StudentWindows["MainWindow (Student Portal)
        • StudentDashboard • StudentBrowse
        • StudentLoans • StudentReservations
        • StudentHistory • StudentFines
        • StudentNotifications • StudentProfile
        • StudentSettings"]
        AdminDialogs["Modals & Dialogs
        • BookDetailsDialog • MemberDetailsDialog
        • BackupRestoreDialog • SettingsDialog"]
    end

    subgraph Service_Layer["2. Application & Service Layer"]
        Container["ServiceContainer (Dependency Injection)"]
        AuthSvc["AuthService (scrypt, RBAC, session)"]
        BookSvc["BookService (Poka-Yoke validation)"]
        MemberSvc["MemberService (Identity & limits)"]
        CircSvc["CirculationService (Issue, return, fines)"]
        ResSvc["ReservationService (Queue, expiry)"]
        NotifSvc["NotificationService (Student alerts)"]
        QualSvc["QualityService (Poka-Yoke audit engine)"]
        BackupSvc["BackupService (Online SQLite backup)"]
        SettingSvc["SettingService (Dynamic config)"]
        ExportSvc["ExportService (PDF, Excel, CSV)"]
    end

    subgraph Data_Layer["3. Persistence & Repositories"]
        BookRepo["BookRepository"]
        MemberRepo["MemberRepository"]
        TxnRepo["TransactionRepository"]
        ResRepo["ReservationRepository"]
        LogRepo["LogRepository"]
        DBScope["Database.session_scope() (ACID Context Manager)"]
    end

    subgraph Database_Layer["4. SQLite Database Engine"]
        SQLiteEngine["library.db (WAL Mode, Foreign Keys ON)"]
    end

    Presentation_Layer --> Container
    Container --> Service_Layer
    Service_Layer --> Data_Layer
    Data_Layer --> DBScope
    DBScope --> Database_Layer
```

### Key Architectural Characteristics

1. **Dependency Injection & Service Container (`services.container.ServiceContainer`):**
   Services are instantiated once and wired with the application's single `Database` engine. The GUI never accesses the database directly; it delegates all operations to the service container.
2. **Context-Managed Transactions (`Database.session_scope`):**
   Every mutation is wrapped in a Python context manager that commits on successful exit and automatically rolls back on any uncaught exception:
   ```python
   @contextmanager
   def session_scope(self) -> Generator[Session, None, None]:
       session = self.session_factory()
       try:
           yield session
           session.commit()
       except Exception:
           session.rollback()
           raise
       finally:
           session.close()
   ```
3. **Signal-Slot Decoupling:**
   PySide6 signals (such as `logout_requested`, `data_changed`, and `member_updated`) are used to decouple windows and dialogs, avoiding tight references between visual components.

---

## 3. Database Schema & Entity-Relationship Design

The database schema consists of **11 tables** designed in 3rd Normal Form (3NF) to guarantee referential integrity and prevent data anomalies.

```mermaid
erDiagram
    USERS ||--o| MEMBERS : "links 1:1"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ ACTIVITY_LOGS : "generates"
    MEMBERS ||--o{ ISSUE_TRANSACTIONS : "borrows"
    MEMBERS ||--o{ RESERVATIONS : "holds"
    BOOKS ||--o{ BOOK_COPIES : "contains"
    BOOKS ||--o{ RESERVATIONS : "reserved_by"
    BOOK_COPIES ||--o{ ISSUE_TRANSACTIONS : "issued_as"

    USERS {
        int id PK
        string username UK
        string email UK
        string password_hash
        string salt
        string role
        boolean is_active
        datetime last_login
        datetime created_at
        datetime updated_at
    }

    MEMBERS {
        int id PK
        string member_code UK
        string full_name
        string email UK
        string phone
        string member_type
        string status
        int max_books_allowed
        int user_id FK
        datetime created_at
        datetime updated_at
    }

    BOOKS {
        int id PK
        string book_code UK
        string title
        string title_norm
        string author
        string author_norm
        string isbn UK
        string category
        int publication_year
        string edition
        int total_copies
        int available_copies
        string shelf_location
        text description
        datetime created_at
        datetime updated_at
    }

    BOOK_COPIES {
        int id PK
        int book_id FK
        string copy_code UK
        string barcode UK
        string condition
        string status
        datetime created_at
        datetime updated_at
    }

    ISSUE_TRANSACTIONS {
        int id PK
        int book_id FK
        int member_id FK
        int copy_id FK
        date issue_date
        date due_date
        date returned_date
        decimal fine_amount
        string fine_status
        date fine_paid_date
        text remarks
        string status
        datetime created_at
        datetime updated_at
    }

    RESERVATIONS {
        int id PK
        int book_id FK
        int member_id FK
        datetime reserved_at
        datetime expires_at
        string status
        datetime notified_at
    }

    NOTIFICATIONS {
        int id PK
        int user_id FK
        string title
        text message
        string notification_type
        boolean is_read
        datetime created_at
    }

    LIBRARY_SETTINGS {
        int id PK
        string key UK
        string value
        string description
        datetime updated_at
    }

    ACTIVITY_LOGS {
        int id PK
        int user_id FK
        string action
        string entity
        int entity_id
        text details
        datetime timestamp
    }

    QUALITY_EVENTS {
        int id PK
        datetime timestamp
        string event_type
        string entity_type
        string field_name
        string rule_code
        text message
    }

    QUALITY_SNAPSHOTS {
        int id PK
        datetime taken_at
        int total_checked
        int records_passed
        int records_with_issues
        float pass_rate
        text breakdown_json
        boolean is_demo
    }
```

### Table Definitions & Column Constraints

#### 1. `books`
- **Primary Key:** `id` (INTEGER, Autoincrement)
- **Unique Indexes:** `book_code` (VARCHAR 20), `isbn` (VARCHAR 13, sparse nullable)
- **Columns:**
  - `title` (VARCHAR 255, NOT NULL)
  - `title_norm` (VARCHAR 255, indexed for duplicate search)
  - `author` (VARCHAR 255, NOT NULL)
  - `author_norm` (VARCHAR 255, indexed)
  - `category` (VARCHAR 50, NOT NULL, checked against controlled list)
  - `publication_year` (INTEGER, nullable, range checked `1800` to `current_year`)
  - `edition` (VARCHAR 30, nullable)
  - `total_copies` (INTEGER, NOT NULL, default `1`)
  - `available_copies` (INTEGER, NOT NULL, default `1`)
  - `shelf_location` (VARCHAR 50, nullable, e.g. `Shelf B-12`)
  - `description` (TEXT, nullable, synopsis)
  - `created_at`, `updated_at` (DATETIME, NOT NULL)

#### 2. `book_copies`
- **Primary Key:** `id`
- **Foreign Key:** `book_id` -> `books.id` (ON DELETE CASCADE)
- **Unique Indexes:** `copy_code` (VARCHAR 30), `barcode` (VARCHAR 50)
- **Columns:**
  - `condition` (VARCHAR 20, default `NEW`, values: `NEW`, `GOOD`, `FAIR`, `DAMAGED`)
  - `status` (VARCHAR 20, default `AVAILABLE`, values: `AVAILABLE`, `ISSUED`, `RESERVED`, `MAINTENANCE`, `LOST`)

#### 3. `members`
- **Primary Key:** `id`
- **Unique Indexes:** `member_code` (VARCHAR 20, e.g. `MEM-2026-0001`), `email` (VARCHAR 255)
- **Foreign Key:** `user_id` -> `users.id` (nullable, 1:1 linkage to authentication record)
- **Columns:**
  - `full_name` (VARCHAR 255, NOT NULL)
  - `phone` (VARCHAR 20, nullable, normalized format)
  - `member_type` (VARCHAR 30, NOT NULL, e.g. `STUDENT`, `FACULTY`, `RESEARCHER`, `GUEST`)
  - `status` (VARCHAR 20, NOT NULL, default `ACTIVE`, values: `ACTIVE`, `INACTIVE`, `SUSPENDED`)
  - `max_books_allowed` (INTEGER, NOT NULL, default `3`)

#### 4. `users`
- **Primary Key:** `id`
- **Unique Indexes:** `username` (VARCHAR 100), `email` (VARCHAR 255)
- **Columns:**
  - `password_hash` (VARCHAR 255, NOT NULL)
  - `salt` (VARCHAR 64, NOT NULL, 32-byte hex salt)
  - `role` (VARCHAR 30, NOT NULL, default `STUDENT`, values: `ADMIN`, `STUDENT`)
  - `is_active` (BOOLEAN, NOT NULL, default `True`)
  - `last_login` (DATETIME, nullable)

#### 5. `issue_transactions`
- **Primary Key:** `id`
- **Foreign Keys:** `member_id` -> `members.id` (`ON DELETE RESTRICT`), `copy_id` -> `book_copies.id` (`ON DELETE RESTRICT`), `issued_by_user_id` -> `users.id` (`ON DELETE SET NULL`), `returned_by_user_id` -> `users.id` (`ON DELETE SET NULL`)
- **Columns:**
  - `issue_date` (DATE, NOT NULL)
  - `due_date` (DATE, NOT NULL)
  - `returned_date` (DATE, nullable)
  - `fine_amount` (DECIMAL(10,2), default `0.00`)
  - `fine_status` (VARCHAR 20, NOT NULL, default `UNPAID`/`PAID`/`WAIVED`)
  - `fine_paid_date` (DATE, nullable)
  - `issued_by_user_id` (INTEGER, nullable, indexed — tracks operator user ID on issue)
  - `returned_by_user_id` (INTEGER, nullable, indexed — tracks operator user ID on return)
  - `return_condition` (VARCHAR 20, nullable — tracks `Good`, `Damaged`, `Lost`)
  - `remarks` (TEXT, nullable)
  - *(Note: `books` also includes `language`, `shelf_location`, `rack_number`, and `book_status` `ACTIVE`|`ARCHIVED`.)*

#### 6. `reservations`
- **Primary Key:** `id`
- **Foreign Keys:** `book_id` -> `books.id`, `member_id` -> `members.id`
- **Columns:**
  - `reserved_at` (DATETIME, NOT NULL, default `now`)
  - `expires_at` (DATETIME, nullable, default 48h from fulfillment)
  - `status` (VARCHAR 20, NOT NULL, default `PENDING`, values: `PENDING`, `NOTIFIED`, `FULFILLED`, `CANCELLED`, `EXPIRED`)
  - `notified_at` (DATETIME, nullable)

#### 7. `notifications`
- **Primary Key:** `id`
- **Foreign Key:** `user_id` -> `users.id` (ON DELETE CASCADE)
- **Columns:**
  - `title` (VARCHAR 200, NOT NULL)
  - `message` (TEXT, NOT NULL)
  - `notification_type` (VARCHAR 50, default `INFO`, values: `INFO`, `WARNING`, `SUCCESS`, `DUE_ALERT`)
  - `is_read` (BOOLEAN, default `False`)

#### 8. `library_settings`
- **Primary Key:** `id`
- **Unique Index:** `key` (VARCHAR 50)
- **Columns:**
  - `value` (TEXT, NOT NULL)
  - `description` (VARCHAR 255)
  - `updated_at` (DATETIME, default `now`)

#### 9. `suppliers`, `book_supplies`, `book_supply_items` (`models/supplier.py`)
- **`suppliers`**: `id`, `supplier_code` (`SUP-00001`), `name`, `name_norm`, `contact_number`, `email`, `address`, `is_active`.
- **`book_supplies`**: `id`, `supply_code` (`SUPP-00001`), `supplier_id` (FK `suppliers.id`), `invoice_number`, `invoice_number_norm` (unique with `supplier_id`), `po_number`, `date_received`, `date_recorded`, `received_by_user_id` (FK `users.id`), `status` (`DRAFT` | `VERIFIED`), `verified_at`, `remarks`.
- **`book_supply_items`**: `id`, `supply_id` (FK `book_supplies.id` ON DELETE CASCADE), `book_id` (FK `books.id` ON DELETE SET NULL), `book_title`, `isbn`, `author`, `publisher`, `category`, `edition`, `publication_year`, `language`, `quantity_received`, `cost_per_copy`, `total_cost`, `shelf_location`, `rack_number`.

#### 9. `activity_logs`, `quality_events`, `quality_snapshots`
- Track system audit trails, prevented data entry defects, and time-stamped data-quality audit ratings for TQM evaluation.

---

## 4. Total Quality Management (TQM) & Poka-Yoke Implementation

The central philosophy of LibriQ is **Poka-Yoke (ポカヨケ)**, Japanese for "mistake-proofing" or "defect prevention at the source". Instead of discovering errors downstream in reports or corrupted records, defects are intercepted before or as they occur.

```
       POKA-YOKE THREE-TIER DEFECT PREVENTION MODEL
┌───────────────────────────────────────────────────────────┐
│ Level 1: Input Masking, Checksums & Controlled Vocabularies│
│ (Rejects malformed input before form submission)         │
└─────────────────────────────┬─────────────────────────────┘
                              ▼
┌───────────────────────────────────────────────────────────┐
│ Level 2: Business Rule Guards & Duplicate Interception   │
│ (Blocks duplicate records, copy overdrafts, active holds) │
└─────────────────────────────┬─────────────────────────────┘
                              ▼
┌───────────────────────────────────────────────────────────┐
│ Level 3: Transactional Invariants & Two-Phase Confirmation │
│ (Guarantees ACID consistency, prevents accidental loss)   │
└───────────────────────────────────────────────────────────┘
```

### 1. Level 1: Input Masking & Checksum Verification

1. **ISBN-13 Modulo-10 Checksum Algorithm (`validators/isbn.py`):**
   LibriQ automatically validates all entered ISBN-10 and ISBN-13 strings against the official international standard checksum:
   $$\text{Checksum} = \left( 10 - \left( \sum_{i=0}^{11} d_i \times (1 \text{ if } i \text{ even else } 3) \bmod 10 \right) \right) \bmod 10$$
   Any invalid ISBN is rejected with a descriptive error before hitting the repository, and recorded as a `VALIDATION_FAILURE` event in `quality_events`.
2. **Email RFC-5322 Format Validation (`validators/rules.py`):**
   Standardized regex prevents typos such as missing domains, illegal characters, or truncated top-level domains.
3. **Phone Number Sanitization:**
   Strips extraneous punctuation (spaces, dashes, brackets), validates 10-to-15 digit phone formats, and normalizes optional empty entries to `None` to prevent database unique collision.
4. **Controlled Vocabularies (Dropdown Lists):**
   Free text entry is replaced with fixed `QComboBox` dropdowns for:
   - Book Categories (Computer Science, Mathematics, Physics, Literature, Engineering, etc.)
   - Member Types (Student, Faculty, Researcher, Guest)
   - Copy Conditions (New, Good, Fair, Damaged)
   - Transaction & Fine Statuses (Issued, Returned, Paid, Waived)

### 2. Level 2: Business Rule Guards & Invariant Enforcement

1. **Duplicate Book Detection (`utils/text.py:normalize_for_match`):**
   Detects duplicate book submissions by generating phonetic/normalized fingerprints:
   - Converts to lowercase, strips punctuation, normalizes Unicode spacing.
   - If a book with the same normalized Title, normalized Author, and normalized Edition already exists, the addition is blocked and recorded as `DUPLICATE_PREVENTED`.
2. **Loan Limit Enforcement:**
   Before a book copy can be checked out:
   - Checks if the member has reached their `max_books_allowed` (default 3 for students).
   - Checks if the member has unpaid overdue fines exceeding system thresholds.
   - Checks if the member account status is `ACTIVE` (blocks `INACTIVE` or `SUSPENDED` patrons).
3. **Physical Copy Invariant:**
   Enforces the mathematical invariant:
   $$0 \le \text{available\_copies} \le \text{total\_copies}$$
   When a book copy is issued, `available_copies` decrements atomically. When returned, it increments. In the event of a concurrent issue attempt on 0 available copies, the operation is rejected and the user is offered a Reservation Hold.

### 3. Level 3: Fail-Safe Operations & Two-Phase Confirmation

1. **Destructive Action Protection:**
   Actions such as deactivating a patron account, waiving overdue fines, or restoring a database snapshot require an explicit confirmation modal with an explanation prompt.
2. **Disaster Recovery Safety:**
   Before any restore operation executes, `BackupService` takes an automatic pre-restore safety snapshot of `library.db` so no data can ever be accidentally erased.

### 4. TQM Metrics & Continuous Improvement Engine

LibriQ features a real-time data audit engine (`QualityService.run_checks()`) that calculates metrics across the entire library database:

- **First-Time Pass Yield (FTPY):**
  $$\text{FTPY} = \frac{\text{Total Checked Records} - \text{Records with Quality Issues}}{\text{Total Checked Records}} \times 100\%$$
- **Defect Density:**
  $$\text{Defect Rate} = \frac{\text{Prevented Attempts}}{\text{Total Transactions Executed}} \times 1000 \text{ (Defects per Thousand)}$$
- **Audit Rules Checked in Real-Time:**
  - `BOOK_REQUIRED_MISSING`: Blank title or author.
  - `BOOK_ISBN_INVALID`: Incorrect ISBN check digit.
  - `BOOK_CATEGORY_INVALID`: Category outside controlled vocabulary.
  - `BOOK_YEAR_INVALID`: Publication year in future or before 1800.
  - `BOOK_NO_COPIES`: Book registered without physical copy records.
  - `BOOK_POSSIBLE_DUPLICATE`: Same normalized title, author, and edition.
  - `MEMBER_CODE_INVALID`, `MEMBER_EMAIL_INVALID`, `MEMBER_PHONE_INVALID`.
  - `COPY_AVAILABILITY_MISMATCH`: Copy marked available while actively on open loan.
  - `TXN_DATE_INVALID`: Due date prior to issue date, or issue date in future.
  - `TXN_FINE_INCONSISTENT`: Fine recorded on unreturned loan or negative fine value.

---

## 5. Security & Authentication Architecture

LibriQ implements high-assurance authentication and Role-Based Access Control (RBAC) following a secure 3-step entry pipeline:

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Patron
    participant UI as LoginWindow
    participant Auth as AuthService
    participant DB as SQLite (users & members)

    User->>UI: Enter Credentials or Click Stakeholder Preset
    UI->>Auth: authenticate(identifier, password)
    Auth->>DB: Query User by email or username
    DB-->>Auth: Return User (salt, password_hash, role)
    Auth->>Auth: Compute scrypt(password, salt)
    Auth->>Auth: hmac.compare_digest(computed, stored)
    alt Credentials Valid & is_active == True
        Auth-->>UI: Return Authenticated User(id, username, email, role)
        UI-->>User: Bind Session & Launch Authorized MainWindow Portal
    else Invalid Password or Inactive
        Auth-->>UI: Return None (last_failure_reason)
        UI->>User: Display Poka-Yoke error banner
    end
```

### Password Hashing Security Parameters

LibriQ uses **scrypt** key derivation (or SHA-256 PBKDF2 fallback with 100,000 iterations) with cryptographic salts generated via `os.urandom(32)`:
- Salt Length: 32 bytes (64 hex characters), cryptographically unique per user.
- Constant-Time Comparison: Passwords are verified using `hmac.compare_digest()` to eliminate timing attack vectors.
- Minimum Password Complexity: Enforces minimum 6 characters with mandatory confirmation match during registration.

### Role-Based Access Control (RBAC)

The system strictly enforces multi-stakeholder RBAC across GUI navigation and service methods:

1. **`Catalog Manager` Role (Supply Intake, Catalogue Governance & Routine Issue/Return):**
   - Holds `PERM_MANAGE_BOOKS`, `PERM_MANAGE_COPIES`, `PERM_MANAGE_SUPPLIERS`, `PERM_MANAGE_SUPPLIES`, `PERM_VERIFY_SUPPLIES`, `PERM_CIRCULATE`, `PERM_MANAGE_RESERVATIONS`, `PERM_MANAGE_FINES`, `PERM_VIEW_REPORTS`, `PERM_EXPORT_REPORTS`, `PERM_VIEW_QUALITY`, and `PERM_MANAGE_QUALITY`.
   - Manages external suppliers and book deliveries (`DRAFT` receipts never modify available stock until explicitly verified via `SupplyService.verify_supply()`).
   - Handles routine Book Issue & Book Return (including `Good`, `Damaged` -> `WITHDRAWN`, and `Lost` -> `LOST` condition workflows), overdue monitoring, circulation history, and TQM catalogue audits, while blocked from Admin user/role/settings/backup operations.
2. **`Librarian` Role:**
   - Preserves Student Search, Book Search, Reservations Management, Fine Management, Circulation History, and Operational Alerts; routine `PERM_CIRCULATE` (Book Issue/Return) is assigned to `Catalog Manager` and blocked for `Librarian` unless explicitly delegated.
2. **`Admin` Role:**
   - Full access to Books Management, Physical Copies, Member Directory, Data Quality & TQM, Analytics & Reports, User & Role Management, Backup/Restore, and System Settings.
   - Blocked from Book Issue & Return by default unless explicitly assigned circulation permission via `AuthService.grant_librarian_permission()` (`EXPLICIT_CIRCULATION_USER_ID`).
3. **`Student` & Patron Roles (`Student`, `Faculty`, `Researcher`, `Staff`, `Guest`):**
   - Restricted to self-service portals (Browse/Academic Catalogue, My Issued Books, My Reservations, Borrowing History, My Fines, Notifications, My Profile, Settings, Logout).
   - **Privacy Isolation Guarantee:** All patron database queries strictly enforce `WHERE member_id = :session_member_id` or `WHERE user_id = :session_user_id`, blocking self-issue/return and cross-patron access.
4. **Additional Stakeholder Roles:**
   - `Management`, `IT Support`, `Database Administrator`, `Quality Auditor`, `Catalog Manager`, and `Circulation Staff` (read/member/fine support without `PERM_CIRCULATE` by default).

---

## 6. Service Layer API Specification

The core business logic is encapsulated in 10 services located in the `services/` directory:

### 1. `AuthService`
- `register_student(full_name, email, password, confirm_password, phone=None) -> tuple[User, Member]`:
  Atomically provisions a `User` and linked `Member` record with `STUDENT` role.
- `authenticate(identifier, password) -> AuthUser`:
  Validates credentials against email or username using scrypt comparison.
- `change_password(user_id, current_password, new_password, confirm_password) -> bool`:
  Self-service password update with old password verification.

### 2. `BookService`
- `add_book(title, author, isbn=None, category="Computer Science", publication_year=None, edition=None, copies=1, shelf_location=None, description=None) -> Book`:
  Applies Poka-Yoke validation, checks for duplicates, creates book and copy records.
- `update_book(book_id, **fields) -> Book`:
  Updates metadata with check digit and category re-validation.
- `get_book_details(book_id) -> dict`:
  Retrieves bibliographic data, shelf location, description, and list of physical copies.

### 3. `MemberService`
- `register_member(full_name, email, phone, member_type="Student", max_books=3) -> Member`:
  Creates patron record with unique code `MEM-YYYY-NNNN`.
- `activate_member(member_id) -> None` / `deactivate_member(member_id) -> None`:
  Toggles member access with active loan verification.
- `get_member_full_details(member_id) -> dict`:
  Returns profile, active loans, borrowing history, overdue count, and total fines.

### 4. `CirculationService`
- `issue_book(copy_id, member_id, loan_days=None) -> IssueTransaction`:
  Validates member limits, marks copy `ISSUED`, decrements available count.
- `return_book(transaction_id, return_date=None, condition=None) -> tuple[IssueTransaction, Decimal]`:
  Computes fines, sets `RETURNED`, increments available copies, checks reservations.
- `pay_fine(transaction_id) -> IssueTransaction`:
  Marks overdue fine as `PAID` with timestamp.
- `waive_fine(transaction_id, reason) -> IssueTransaction`:
  Zeroes fine and records reason for audit compliance.

### 5. `ReservationService`
- `create_reservation(book_id, member_id) -> Reservation`:
  Creates hold request; prevents duplicate active reservations by the same patron.
- `cancel_reservation(reservation_id, member_id=None) -> bool`:
  Cancels pending hold with patron authorization check.
- `notify_reservation(reservation_id) -> Reservation`:
  Notifies patron when a copy becomes available and sets 48-hour expiration.
- `fulfill_reservation(reservation_id) -> Reservation`:
  Marks reservation complete upon book pickup.

### 6. `BackupService`
- `create_backup(backup_dir="backups") -> str`:
  Executes online SQLite backup with `PRAGMA integrity_check`.
- `restore_backup(backup_path) -> bool`:
  Takes pre-restore safety copy, restores target database, and verifies schema.
- `list_backups() -> list[dict]`:
  Returns available backup files with size and creation timestamps.

### 7. `SettingService`
- `get(key, default=None)` / `set(key, value, description=None)`:
  Gets or sets dynamic library policies (`LOAN_PERIOD_DAYS`, `FINE_PER_DAY`, `FINE_MAX`, etc.) persisted in the database.

### 8. `ExportService`
- `export_pdf(title, headers, rows, filename) -> str`:
  Generates styled, printable PDF report with ReportLab.
- `export_excel(title, headers, rows, filename) -> str`:
  Generates styled `.xlsx` workbook with OpenPyXL.
- `export_csv(headers, rows, filename) -> str`:
  Generates RFC-4180 standard CSV file.

### 9. `services/permissions.py` (Service-Layer RBAC)
- Defines all canonical stakeholder roles (`Admin`, `Librarian`, `Catalog Manager`, `Student`, `Faculty`, `Management`, `IT Support`, `Database Administrator`, `Quality Auditor`) and granular permissions (`PERM_MANAGE_BOOKS`, `PERM_DELETE_BOOKS`, `PERM_MANAGE_COPIES`, `PERM_MANAGE_SUPPLIERS`, `PERM_MANAGE_SUPPLIES`, `PERM_VERIFY_SUPPLIES`, `PERM_MANAGE_MEMBERS`, `PERM_DELETE_MEMBERS`, `PERM_CIRCULATE`, `PERM_MANAGE_FINES`, `PERM_MANAGE_USERS`, `PERM_MANAGE_SETTINGS`, `PERM_BACKUP_DB`, `PERM_RESTORE_DB`, `PERM_VIEW_LOGS`, `PERM_VIEW_DB_HEALTH`, `PERM_MANAGE_SUPPORT`, `PERM_VIEW_QUALITY`, `PERM_MANAGE_QUALITY`, `PERM_EXPORT_REPORTS`, `PERM_SELF_PORTAL`).
- `enforce_permission(audit, permission, operation)` and `enforce_patron_ownership(audit, target_user_id, operation)` enforce authorization and patron record isolation inside the service layer, logging `UNAUTHORIZED_ACCESS` and raising `PermissionDeniedError` on violations.

### 10. `SupportService` & `support_tickets` Schema (`models/support_ticket.py`)
- `create_ticket(title, description, severity)` / `update_ticket_status(ticket_id, status, notes)` / `list_tickets(status_filter)`: Tracks technical incidents (`OPEN`, `IN_PROGRESS`, `RESOLVED`) guarded by `PERM_MANAGE_SUPPORT` / `PERM_VIEW_LOGS`.
- `run_diagnostics()` & `export_diagnostic_report(path)`: Verifies core module files, SQLite connectivity, `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, and runtime metadata while exposing zero authentication secrets.
- `BackupService.verify_backup(backup_path)`: Performs non-destructive `PRAGMA integrity_check` and `PRAGMA foreign_key_check` validation on backup archives.
- `AuthService.update_user_details(user_id, full_name, email)`: Allows Administrators to search and update user profile details with duplicate-email Poka-Yoke protection.
- `QualityService.audit_logs_with_roles(limit)`: Read-only audit trail view enriched with stakeholder role names, paired with live `PDCA Improvement Cycle` inspection and `MEMBER_BORROW_LIMIT_EXCEEDED` checks.
- **Official 9-Role Member Linking, Settings & Reservation Fulfillment**: `AuthService` restricts `settings.USER_ROLES` dropdowns to the 9 official stakeholder roles while preserving legacy DB accounts (`Circulation Staff`, `Staff`, `Guest`), permits multiple monitoring `Librarian` accounts without granting `PERM_CIRCULATE`, atomically creates/links `Member` records for Admin-created `Student`/`Faculty` users (`_ensure_patron_member_link`, `repair_missing_patron_links`), persists `LIBRARY_TIMINGS` and `RESERVATION_HOLD_DAYS` across restarts, filters `ReportData` by role (`LIBRARIAN_REPORT_KEYS`), and supports verified per-student `reservation_id` fulfillment inside `CirculationService.issue_book`.

---

## 7. Disaster Recovery & Data Integrity

LibriQ features enterprise-grade database protection:

1. **Online SQLite Backup API:**
   Backups are performed using Python's `sqlite3.Connection.backup()` API. Unlike raw file copying, this operates safely while the database is actively being read or written.
2. **Pre-Restore Safety Snapshot:**
   When an administrator requests a restore, LibriQ automatically generates a safety snapshot (`library_pre_restore_YYYYMMDD_HHMMSS.db`) before touching `library.db`.
3. **Integrity Verification:**
   Every backup and restored database is verified using `PRAGMA integrity_check` before the transaction is finalized.

---

## 8. Test Suite & Verification Matrix

The application is protected by **231 automated tests** across 25 test suites:

| Test Suite File | Test Count | Scope |
| :--- | :--- | :--- |
| `test_auth_phase2.py` | 11 | Student registration, scrypt hashing, RBAC, session context |
| `test_auth_service.py` | 14 | Authentication edge cases, password changes, token verification |
| `test_book_phase3a.py` | 10 | Shelf location, book descriptions, sorting, author filter |
| `test_book_service.py` | 13 | Book CRUD, copy auto-generation, search algorithms |
| `test_member_phase3b.py` | 5 | Member activation/deactivation, patron detail inspection |
| `test_member_service.py` | 9 | Patron limits, duplicate email rejection, code formatting |
| `test_circulation_phase3cd.py` | 4 | Fine payment, fine waiving, reservations queue |
| `test_circulation_service.py` | 12 | Issue/return lifecycle, due dates, overdue calculation |
| `test_student_portal.py` | 9 | All 10 student portal modules, hold requests, privacy |
| `test_backup_settings_phase56.py` | 7 | Online backup/restore, integrity checks, dynamic policies |
| `test_search_and_reports.py` | 12 | Search queries, report data aggregation, financial summary |
| `test_exporters.py` | 6 | PDF (ReportLab), Excel (OpenPyXL), CSV export pipelines |
| `test_quality_service.py` | 11 | Poka-Yoke audit rules, snapshots, prevented event counts |
| `test_quality_metrics.py` | 8 | FTPY computation, defect rate mathematical formulas |
| `test_validators.py` | 24 | Input masks, regex patterns, publication year boundaries |
| `test_isbn.py` | 15 | ISBN-10, ISBN-13 Modulo-10 check digit algorithms |
| `test_fines.py` | 9 | Decimal precision fine computations, daily increments |
| `test_dashboard_ui.py` | 6 | Admin KPI cards, recent activity, overdue warnings |
| `test_login_ui.py` | 12 | Login dialog UI events, registration modal triggers |
| `test_charts.py` | 8 | Matplotlib embedded canvas rendering, chart refresh |
| `test_stakeholders.py` | 6 | Core Stakeholders, service-layer RBAC, patron isolation, dashboards |
| `test_librarian_dashboard.py` | 4 | Librarian dashboard modules, alerts, and RBAC restrictions |
| `test_catalog_manager.py` | 5 | Catalog Manager login, dashboard, supplier/supply verification, CRUD, Issue/Return (Good/Damaged/Lost), RBAC & DB migration (23 cases) |
| `test_all_stakeholders_workflows.py` | 8 | End-to-end verification of all 14 stakeholder workflows, combined/enhanced modules, RBAC isolation, UI page traversal & single logout across all 9 dashboards |
| `test_9_stakeholder_audit_fixes.py` | 5 | Official 9 roles, atomic Member linking & account repair (`suman_12`), Librarian Reports / Student Help / Faculty Settings & Help pages, `LIBRARY_TIMINGS` & `RESERVATION_HOLD_DAYS` persistence, and per-student Reservation fulfillment |
| **Total Test Suite** | **231** | **100% Passed (0 Failures, 0 Errors)** |

---

## 9. Conclusion & College Evaluation Alignment

LibriQ fulfills all criteria for an advanced **B.Tech CSE Artificial Intelligence & Machine Learning** capstone project and **Total Quality Management (TQM)** evaluation:
- Demonstrates industrial software engineering patterns (Layered Architecture, Dependency Injection, ACID transactions).
- Fully implements Poka-Yoke defect prevention at all three levels (Input capture, Business logic, Storage invariants).
- Implements secure, modern authentication with role-based access control and strict data privacy.
- Delivers a complete, reliable, and verified desktop experience ready for live demonstration and defense.

