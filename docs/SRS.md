# Software Requirements Specification (SRS)
## Project: LibriQ – Library Management System (TQM Project)
**Document Version:** 1.0  
**Subject:** Total Quality Management (TQM)  
**Target Platform:** Windows Desktop (Python 3.10+, PySide6, SQLite, SQLAlchemy)

---

### 1. Introduction and Purpose

#### 1.1 Purpose
The purpose of this document is to specify the complete software requirements for **LibriQ – Library Management System**. LibriQ is engineered specifically as a capstone project for **Total Quality Management (TQM)**. Unlike generic CRUD applications, LibriQ focuses primarily on **data accuracy, defect prevention at source (Poka-Yoke), standardized vocabularies, process automation, and measurable continuous quality improvement (Deming's PDCA cycle)**.

#### 1.2 Problem Statement
Traditional library operations face frequent data anomalies that erode operational efficiency and user trust:
1. **Duplicate Records:** Cataloging the same book multiple times under slight typographical differences, or registering identical patrons with variations of their names.
2. **Invalid Identifiers:** Typos in ISBN numbers and corrupt 10-digit mobile phone numbers that prevent automated notifications and traceability.
3. **Inconsistent Availability:** Physical copies marked as "Available" when they are actually issued, leading to misplaced inventory.
4. **Historical Loss:** Hard-deleting members or books causes cascading deletion of circulation history, violating audit and accounting standards.

TQM mandates that **preventing defects at the point of entry is far cheaper and more reliable than inspecting and correcting them later**.

#### 1.3 Quality Objectives
1. **Error Prevention at Entry:** Intercept invalid inputs via regex masks, ISBN check-digit verification algorithms, and controlled dropdown vocabularies.
2. **Data Consistency & Uniqueness:** Ensure strict relational and uniqueness constraints across bibliographic titles, individual physical copies, members, and active loans.
3. **Objective Quality Measurement:** Provide an automated quality monitoring engine that evaluates 100% of stored records against defined standards and computes an unmanipulated pass rate ($\text{Pass Rate} = \frac{\text{Passed Records}}{\text{Total Records Checked}} \times 100$).
4. **Separation of Concerns:** Distinguish stored defects from blocked near-miss attempts (`QualityEvent` vs `QualitySnapshot`).

---

### 2. Scope and Stakeholders (User Roles & RBAC)

#### 2.1 Project Scope
LibriQ is designed as an **on-premise desktop application** for college and departmental libraries. It provides role-based control across administrative cataloging, front-desk circulation, TQM quality assurance, and patron self-service.
- **In-Scope:** Single-page multi-stakeholder authentication (`scrypt` hashing + verified DB RBAC routing), role-based access control (RBAC), book and physical copy management, patron lifecycle management, issue/return circulation, reservation holds, fine ledger, audit trails, data-quality monitoring (TQM), dynamic PDF/Excel report export, and backup/restore.
- **Out-of-Scope (Future Enhancements):** Multi-tenant cloud web deployment, RFID/hardware barcode scanning, external SMS/email gateway dispatch, and online payment gateway.

#### 2.2 SRS Stakeholders & Responsibilities

LibriQ defines **9 SRS Stakeholders** covering governance, TQM quality auditing, library operations, and all 4 institutional member categories (`Student`, `Faculty`, `Staff`, `Guest`), each with dedicated 1-click login presets and strict module-level Role-Based Access Control (RBAC):

| # | Stakeholder | Preset Username | Role Key | Primary Responsibilities | Accessible Modules |
| :---: | :--- | :--- | :--- | :--- | :--- |
| **1** | **Library Admin** | `admin` | `Admin` | Full governance over library operations, database backup & recovery, policy settings, user/member lifecycle, TQM audits, and reports. Book Issue/Return is restricted unless explicitly delegated Librarian permission. | `Dashboard`, `Books`, `Physical Copies`, `Members`, `Search`, `Data Quality`, `Reports`, `User & Role Management`, `Help` + Backup/Restore & Policy Settings |
| **2** | **Head Librarian** | `head_librarian` | `Librarian` | Single designated operational authority for all Book Issue and Return transactions (tracked with `issued_by_user_id` / `returned_by_user_id`), member search, book search, and daily reports. | `Dashboard` (Librarian Operations), `Search Books`, `Issue / Return`, `Member Search`, `Books`, `Daily Reports`, `Help` |
| **3** | **TQM Auditor** | `meera_auditor` | `Quality Auditor` | Dedicated Total Quality Management oversight: executes 100% database validation audits, reviews Poka-Yoke defect logs, saves baseline snapshots, and exports quality reports. | `Quality Dashboard`, `Reports`, `Inspect Records`, `Help` |
| **4** | **Circulation Staff** | `priya_circulation` | `Circulation Staff` | Front-desk member & inquiry support: verify active patron eligibility, search catalog, view reservations/fines (Book Issue/Return reserved for single authorized Librarian unless explicitly delegated). | `Dashboard` (Circulation Desk), `Members`, `Search`, `Help` |
| **5** | **Catalog Manager** | `rahul_catalog` | `Catalog Manager` | Bibliographic inventory governance: register books, validate ISBN-10/ISBN-13 check digits, manage physical copy barcodes (`BK-XXXXX-CXX`), run TQM audits, and export catalog reports. | `Dashboard` (Catalog & TQM), `Books`, `Search`, `Data Quality`, `Reports`, `Help` |
| **6** | **Student (Kiosk)** | `student_kiosk` | `Student` | Self-service student portal: search live catalog availability, place/cancel holds, track issued books & due dates, inspect fines, read notices, and manage password. | 10-module Student Portal (`Dashboard`, `Browse Books`, `My Issued Books`, `My Reservations`, `Borrowing History`, `My Fines`, `Notifications`, `My Profile`, `Settings`, `Logout`) |
| **7** | **Faculty Member** | `faculty_member` | `Faculty` | Academic patron self-service: browse research & reference inventory, place holds, monitor active loans and borrowing history, review dues, and manage account security. | 10-module Faculty Patron Portal (linked to `Faculty` Member profile) |
| **8** | **Staff Member** | `staff_member` | `Staff` | Institutional non-teaching staff self-service: browse library catalog, reserve items, track loans, borrowing history, fines, and notifications. | 10-module Staff Patron Portal (linked to `Staff` Member profile) |
| **9** | **Guest Visitor** | `guest_visitor` | `Guest` | Visiting scholar / guest patron access: explore available catalog titles, track authorized loans/holds, view fines, and receive library notices. | 10-module Guest Patron Portal (linked to `Guest` Member profile) |

#### 2.3 Stakeholder Security & Poka-Yoke Controls
1. **One-Page Verified Role Routing:** Upon single-page authentication (via credentials or 1-click stakeholder preset), the system verifies the user's database `role` and opens only their authorized dashboard and sidebar modules.
2. **Self-Registration Isolation:** Public registration (`Create Account`) strictly assigns the `Student` role and provisions an active `Member` card; staff/admin roles cannot be self-assigned.
3. **Patron Data Isolation:** `Student`, `Faculty`, `Staff`, and `Guest` stakeholders can query only their own loans, holds, fines, and notifications.

---

### 3. Functional Requirements (FR)

#### Module 1: Catalog Management (Books & Copies)
- **FR-1.1:** The system shall allow the operator to search for existing titles before adding a new book to prevent inadvertent duplicates (*Search-Before-Add*).
- **FR-1.2:** The system shall validate ISBN inputs live using ISBN-10 (mod 11) and ISBN-13 (mod 10) check-digit algorithms.
- **FR-1.3:** The system shall convert valid ISBN-10 inputs into canonical ISBN-13 format to guarantee unified duplicate matching.
- **FR-1.4:** The system shall support 1-to-many physical copy creation (`BK-XXXXX-CXX`) with individual copy statuses (`AVAILABLE`, `ISSUED`, `LOST`, `WITHDRAWN`) and conditions (`New`, `Good`, `Fair`, `Poor`).
- **FR-1.5:** The system shall strictly block deletion of books that possess any historical issue/return transaction records (`ON DELETE RESTRICT`).

#### Module 2: Member Lifecycle Management
- **FR-2.1:** The system shall automatically suggest sequential, formatted member identifiers (`MEM-XXXXX`).
- **FR-2.2:** The system shall enforce input masking and strict formatting for 10-digit Indian mobile numbers (prefixes 6, 7, 8, 9).
- **FR-2.3:** The system shall normalize and lowercase email addresses, rejecting invalid formats via RFC-compliant validation.
- **FR-2.4:** The system shall enforce uniqueness on Member Code, Email, and Phone Number at both service and database levels.
- **FR-2.5:** The system shall prohibit hard-deleting members; members may only be marked `INACTIVE`, preserving transaction history. Members holding active loans cannot be deactivated.

#### Module 3: Circulation (Issue and Return)
- **FR-3.1:** The system shall issue copies only if the copy status is `AVAILABLE` and the patron's status is `ACTIVE`.
- **FR-3.2:** The system shall enforce a maximum borrowing quota (configurable, default: 3 active loans per patron).
- **FR-3.3:** The system shall calculate the due date automatically from the issue date (configurable, default: 14 days). Future issue dates are rejected.
- **FR-3.4:** The system shall compute overdue days and fines deterministically on return ($\text{Fine} = \text{Overdue Days} \times \text{Rate}$, capped at maximum limit).
- **FR-3.5:** The system shall execute loan issue and return as atomic database transactions (`session_scope`). If any step fails, the entire transaction rolls back completely.
- **FR-3.6:** The database shall enforce a partial unique index ensuring that no single physical copy can ever have more than one open loan simultaneously.

#### Module 4: Search and Autocompletion
- **FR-4.1:** The system shall provide real-time autocompletion suggestions as operators type in search and form inputs, queried directly from the database.
- **FR-4.2:** The system shall support multi-parameter filtering (by Category, Type, Availability Status).

#### Module 5: TQM Quality Audit and Monitoring
- **FR-5.1:** The system shall provide an on-demand audit engine executing validation rules against 100% of existing database records.
- **FR-5.2:** The system shall display statistical metric cards: Total Checked, Records Passed, Existing Issues, Pass Rate, and Prevented Attempts.
- **FR-5.3:** The system shall track blocked near-misses in a separate `quality_events` table without corrupting transaction rollbacks.
- **FR-5.4:** The system shall support saving quality snapshots (`QualitySnapshot`) to establish historical baselines and visualize quality trends over time.

#### Module 6: Reports & Exports
- **FR-6.1:** The system shall generate 9 distinct operational reports (Inventory, Categories, Members, History, Overdue Loans, Availability, Quality Summary, Validation Failures, Duplicate Prevention).
- **FR-6.2:** The system shall export any generated report directly to standard PDF (via ReportLab) and Excel `.xlsx` (via OpenPyXL).

---

### 4. Non-Functional Requirements (NFR)

- **NFR-1 (Data Integrity & ACID):** All transactions must maintain ACID properties. Foreign keys must be actively enforced on SQLite via `PRAGMA foreign_keys=ON`.
- **NFR-2 (Poka-Yoke & Usability):** All confirmation dialogs must set "Cancel" as the default focused button so accidental keypresses (Enter/Space) never perform destructive actions.
- **NFR-3 (Performance):** Autocomplete queries and search results must render within 100 milliseconds for databases with up to 10,000 records.
- **NFR-4 (Reliability & Fault Tolerance):** GUI components must catch and gracefully present validation and duplicate errors via friendly modal dialogs without crashing or freezing.
- **NFR-5 (Auditability):** Every significant business operation (create, update, delete, issue, return, export) must write a persistent row to `activity_logs`.
- **NFR-6 (Offline Standalone Operation):** The system shall run entirely offline on Windows without requiring network connectivity, Docker, or external database servers.

---

### 5. System Environment & Hardware Requirements

#### 5.1 Hardware Requirements
- **Processor:** Intel Core i3 / AMD Ryzen 3 or equivalent (1.6 GHz+).
- **Memory (RAM):** Minimum 2 GB (4 GB recommended).
- **Storage:** 200 MB free disk space for application, Python runtime, and SQLite database.
- **Display:** Minimum 1280 × 720 resolution (1920 × 1080 recommended).

#### 5.2 Software Requirements
- **Operating System:** Windows 10 / Windows 11 (64-bit).
- **Language Environment:** Python 3.10, 3.11, or 3.12.
- **GUI Framework:** PySide6 (Qt 6.6+).
- **Database Engine:** SQLite 3 (built-in) via SQLAlchemy 2.0 ORM.
- **Supporting Libraries:** ReportLab 4.x (PDF), OpenPyXL 3.x (Excel), Matplotlib 3.8+ (Charts), Pandas 2.x, Pytest 8.x.

---

### 6. System Constraints and Design Assumptions

1. **Single-User Concurrency:** The application is deployed for single-operator access on a dedicated workstation. High-concurrency client-server locking is not required.
2. **Standardized Mobile Locale:** Mobile number validation specifically implements the 10-digit format prevailing in India (prefixes 6, 7, 8, 9).
3. **Persistent Identity:** The `member_code` and `book_code` are permanent immutable identifiers once assigned.
4. **Preserved History:** In compliance with TQM auditability, no transaction record is ever permanently removed from the database.
