# LibriQ – Complete User Manual & Operating Guide

Welcome to **LibriQ**, an enterprise-grade desktop Library Management System engineered with Total Quality Management (TQM) principles.

This manual provides comprehensive instructions for all **9 LibriQ Stakeholder Roles**: Administrators, Librarians, Students, Faculty (and Researchers), College Management, IT Support, Database Administrators, QA / Auditors, and Catalog Managers.

---

## 1. System Requirements & Launch

### Requirements
- **Operating System**: Windows 10 / 11, macOS 11+, or modern Linux.
- **Python**: Python 3.10 or higher.
- **Display Resolution**: 1280 × 800 or higher recommended (minimum 1024 × 650).

### Launching the Application
1. Open PowerShell or Command Prompt in the project directory:
   ```powershell
   cd c:\Users\kesar\Downloads\library_management_system
   ```
2. Activate your virtual environment and start LibriQ:
   ```powershell
   .\venv\Scripts\Activate.ps1
   python main.py
   ```

---

## 2. Single-Page Authentication & Account Creation

LibriQ uses a streamlined single-page sign-in flow: **Login Page → Verified Role-Based Dashboard**.

### Step 1: Sign In (or 1-Click Stakeholder Login)
1. On the **Sign In** screen, enter your registered **Username** or **Email Address** and password (or click any of the **9 SRS Stakeholder Preset** buttons for 1-click sign-in).
2. Optionally check **Remember username** to save your login ID on this computer.
3. Click **Sign In to Portal**. Upon credential verification, the system verifies your database role and launches your authorized stakeholder dashboard directly.

### Open Student Registration (Public Sign-Up)
Anyone can create a new student patron account without administrator intervention:
1. At the bottom of the sign-in card, click **"Create Account"**.
2. Complete the registration form:
   - **Full Name**: Enter your full legal name (minimum 2 characters).
   - **Email Address**: Enter a valid email address (must be unique).
   - **Password**: Enter a secure password (minimum 6 characters).
   - **Confirm Password**: Must match your password exactly.
   - **Phone Number (Optional)**: If provided, must be a valid 10-digit mobile number.
3. Click **"Create Account"**.
4. The system automatically creates your login user account, links an official Library Card ID (e.g. `MEM-00012`), and assigns you the **Student** role.
5. You can now immediately sign in with your new credentials.

---

## 3. Administrator Operating Guide

### A. Navigation & Layout
The dark navy sidebar provides one-click access to all administrative modules. The top of the sidebar displays your initials avatar, full name, and role badge (`ADMIN`).

### B. Dashboard
- **Top KPI Cards**: Real-time counts of Total Book Titles, Physical Copies, Available Copies, Issued Books, Registered Patrons, and Overdue Loans.
- **Circulation Status**: Live visual breakdown of available vs borrowed copies.
- **Audit Ledger**: Chronological feed of the 10 most recent library transactions.
- **Quality Indicator**: Live data quality pass rate calculated directly from the database.

### C. Book Management
1. **Search & Filter**: Search books by title, author, category, or ISBN. Sort by Title, Author, Year, Copies, or Book Code.
2. **Adding a New Book**:
   - Fill in the book metadata on the right panel (Title, Author, and Category are required).
   - Click **Add Book**.
   - **Poka-Yoke Duplicate Prevention**: A search modal checks existing titles. If found, you can cancel and add copies to the existing record instead. If duplicate ISBN is entered, the system blocks the operation.
3. **Physical Copies**:
   - Select a book in the table and click **Manage Copies** to inspect individual barcode copies (`BK-00001-C01`), mark condition, or report lost/withdrawn copies.
4. **View Book Details**:
   - Double-click any book row or click **View Details** to open the comprehensive bibliographic card showing ISBN, category, publisher, edition, shelf location, and complete physical copy inventory.
5. **Deleting Books**:
   - Books with historical circulation records cannot be deleted (`ON DELETE RESTRICT`) to preserve audit trails.

### D. Member Management
1. **Patron Registry**: Search members by name, code, email, or mobile. Filter by status (`ACTIVE`, `INACTIVE`, `SUSPENDED`) or type (`Student`, `Faculty`, `Staff`).
2. **Registering a Member**: Fill in the form. The system auto-generates the next sequential ID (`MEM-00001`). Unique constraints prevent duplicate emails or phone numbers.
3. **Patron Inspection Modal**: Double-click any member row or click **View Details** to open the Patron Card showing active borrowings, overdue counts, outstanding fines, and borrowing ledger.
4. **Deactivating / Activating Accounts**:
   - Click **Deactivate Selected** to prevent borrowing while preserving history. (Deactivation is blocked if the patron currently holds unreturned books).
   - Click **Activate Selected** to restore borrowing privileges.

### E. Circulation Counter (Issue & Return — Authorized Librarian Only)
> **Single Authorized Person Rule:** Only the designated active **Librarian** account (`head_librarian`) can access and operate the **Issue / Return** counter by default. Administrators manage books, members, users, settings, and reports, and are blocked from issuing or returning books unless explicitly delegated circulation permission in **User & Role Management**. Every issue and return records the Librarian's user ID in transaction history and audit logs.

1. **Issue a Book**:
   - In the **Issue a Book** panel, start typing the member name or ID (auto-completes active members).
   - Type the book title or barcode (auto-completes titles).
   - Select an available copy from the dropdown.
   - The system automatically computes the due date based on the configured loan period (e.g. 14 days).
   - Click **Confirm & Issue Book**.
2. **Return a Book**:
   - In the **Return a Book** panel, select the copy barcode.
   - The system previews the loan status: if overdue, it highlights the overdue days and computes the fine.
   - Click **Confirm & Return Book**. The physical copy is restored to `AVAILABLE` status.
3. **Fine Management Tab**:
   - View all incurred fines filtered by `UNPAID`, `PAID`, or `WAIVED`.
   - **Collect Payment**: Select an unpaid fine and click **Record Payment** to mark it as `PAID` with payment date.
   - **Waive Fine**: Select a fine and click **Waive Fine**. Enter the justification reason for the audit log.
4. **Reservations Queue Tab**:
   - View active patron hold requests (`PENDING`, `NOTIFIED`, `FULFILLED`, `CANCELLED`).
   - Click **Notify Patron (Ready)** when a reserved title is returned.
   - Click **Mark Fulfilled** when the patron checks out the held book.

### F. Data Quality Monitoring (TQM)
1. Click **Run Quality Check** to inspect 100% of live database records against formal quality rules.
2. Review the 8 quality stat cards and the list of existing defects vs blocked entry attempts.
3. Click **Save Snapshot (Baseline)** to record a measurement for historical trend analysis.
4. Inspect the Pareto defect charts and historical compliance trendline.

### G. Reports & Multi-Format Exports
1. Choose from 10 live operational and compliance reports:
   - Inventory Report
   - Book Category Breakdown
   - Member Roster
   - Issue and Return History
   - Overdue Books Report
   - Available vs Issued Copies
   - Data Quality Audit Report
   - Validation Failure Summary
   - Duplicate Prevention Statistics
   - Fine Collection & Financial Summary
2. Click **Preview** to view live data.
3. Click **Export PDF**, **Export Excel**, or **Export CSV** for one-click publishing.

### H. Database Backup & System Settings
1. From the top menu bar, click **Tools → Database Backup and Recovery...**:
   - Click **Create Instant Backup** to generate a verified, timestamped SQLite snapshot in `data/backups/`.
   - Select any previous backup and click **Restore Selected Backup** to recover data with automatic pre-restore safety copies.
2. From the top menu bar, click **Tools → Library Policy Settings...**:
   - Adjust Standard Loan Duration (days).
   - Adjust Daily Overdue Fine Rate (₹).
   - Adjust Maximum Fine Cap (₹).
   - Adjust Maximum Active Books per Patron.
   - Change Institutional Library Name.
   - Click **Save Settings** to synchronize across the database and active runtime.

---

## 4. Student Portal Operating Guide

Students enjoy a dedicated, private, self-service library experience with **backend data privacy isolation**.

### 1. Dashboard
- **Welcome Banner**: Displays your name, student card number, and current date.
- **KPI Metrics**: At-a-glance status of your currently borrowed books, overdue alerts, active holds, and outstanding dues.
- **Active Borrowings Card**: Lists your borrowed titles with remaining days countdown and overdue warnings.
- **Borrowing Rules**: Quick reference to institutional library policies.

### 2. Browse Books
- Search the entire catalog by title, author, category, or ISBN.
- Filter by category or shelf availability.
- Click **View Details** to read book summaries, publisher info, and shelf rack locations.
- Click **Reserve Book / Place Hold** to request a hold on any book title. You will receive an in-app notice when it arrives at the desk.

### 3. My Issued Books
- Displays all books currently in your possession.
- Shows Barcode, Title, Issue Date, Due Date, Overdue Days, and Accrued Fine.
- Green status indicates an active on-time loan; red status indicates an overdue loan requiring return.

### 4. My Reservations
- Lists all your hold requests and their current status (`PENDING`, `NOTIFIED`, `FULFILLED`, `CANCELLED`).
- Click **Cancel Selected Hold** if you no longer need the reserved book.

### 5. Borrowing History
- Complete historical ledger of every book you have borrowed and returned in the past.
- Track your reading accomplishments and past return dates.

### 6. My Fines
- Summary cards detailing your Outstanding Dues, Total Fines Incurred, and Total Paid.
- Itemized list of fine transactions with due dates, returned dates, and status.
- Payment instructions for clearing dues at the library desk.

### 7. Notifications
- Personal notice inbox for due-date reminder alerts, hold availability notices, and library announcements.
- Double-click any notice to view full details.
- Use **Mark Selected as Read** or **Mark All as Read** to manage your inbox.

### 8. My Profile
- **Membership Information**: Official institutional library card details (Name, Email, Phone, Member ID, Account Status, Join Date).
- **Change Password**: Self-service security update. Enter your current password, enter a new password (minimum 6 characters), confirm, and click **Update Password**.

### 9. Settings
- Customize your personal notification preferences:
  - Toggle due-date reminder alerts.
  - Toggle hold availability pickup notifications.
- Set your personal **Academic Reading Goal** (e.g. 10 books / semester).

### 10. Logout
- Click **Log Out** in the sidebar footer or select **File → Log Out** to safely end your session and return to the sign-in screen.

---

## 5. Additional Stakeholder Portals

- **Catalog Manager Portal (`rahul_catalog`)**: Full operational portal for inventory governance, external book supply receipts, and routine Book Issue & Return:
  1. **Dashboard**: Displays 8 live database KPIs (`Total Book Titles`, `Total Book Copies`, `Available Books`, `Issued Books`, `Books Received`, `Overdue Books`, `Pending Returns`, `Records Requiring Verification`), TQM Verification summary, category/availability charts, 6 quick actions, and recent supply/circulation activity.
  2. **Book Supply**: Register external suppliers, search supplier history, record incoming deliveries (`DRAFT` receipts never add stock prematurely), and confirm/verify deliveries to atomically create catalogue records & physical copies (`SUPP-XXXXX`) with PDF/Excel supply reports.
  3. **Book Catalogue**: Add/edit/archive titles (including `Language`, `Shelf`, `Rack`, and merging additional copies onto an existing ISBN instead of creating duplicates), browse Categories/Authors/Publishers/Racks, run the Catalogue Data Quality Audit, and export catalogue reports.
  4. **Issue & Return Books (Combined 2-Tab Desk)**: Inside the single **Issue & Return Books** sidebar page, switch cleanly between the **Issue Book** tab (search student, check eligibility & stock, detect/select matching active **Reservation Hold** to mark `FULFILLED` upon issue, compute due date, issue atomically with `issued_by_user_id`) and the **Return Book** tab (view active loans, compute overdue days & fines, record condition `Good`/`Damaged`/`Lost`, update inventory cleanly, and block duplicate returns).
  5. **Circulation History & Overdue Books**: Search/filter issue & return history, track overdue student contacts & fines, record verified payments, and export PDF/Excel reports.
- **Librarian Portal (`head_librarian`)**: Focuses on Student Search, Book Search (including Publisher & copy availability), Reservations Management, Fine Management, Circulation History, Notifications, role-authorized **Reports**, and **Help**. Routine Book Issue & Return permissions are assigned to the Catalog Manager unless explicitly delegated by an Administrator.
- **Faculty & Researcher Portal (`faculty_member`)**: Connects to existing `Faculty` Member accounts (linked automatically with `Member` cards), highlights available academic titles, includes **Academic / Research** filtering, **Settings**, and **Help**.
- **College Management Portal (`college_mgmt`)**: Read-only executive dashboard displaying registered users, available/issued copies, monthly issues/returns chart, category chart, inventory availability pie chart, collection utilization rate, overdue rate, fine summary, most/least borrowed books, and exportable reports.
- **IT Support Console (`it_support`)**: Technical monitoring of application health, database connectivity, error logs, backup inventory, and masked security events without exposing credentials or password hashes; plus interactive **Support Tickets** (`OPEN` / `IN_PROGRESS` / `RESOLVED`) and **Diagnostics & Maintenance** (`Run System & DB Diagnostics` and PDF/CSV diagnostic report export).
- **Database Administrator Console (`db_admin`)**: Live SQLite `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, per-table row statistics, **Verify Backup File** integrity validation, **Data Maintenance & Diagnostics** anomaly scan & CSV report export, and confirmed backup/restore operations.
- **QA / Auditor Console (`meera_auditor`)**: Dedicated TQM Poka-Yoke audit center, baseline quality snapshots, **Audit Logs (Read-Only)** with stakeholder roles, live **PDCA Improvement Cycle** analysis, and quality reports.
- **Single Logout**: All 9 stakeholder dashboards display exactly **one `Log Out` button** at the bottom of the sidebar, clearing session context immediately on sign-out.

---

## 6. Frequently Asked Questions (FAQ)

**Q: Can I register as an Administrator through public sign-up?**  
A: No. By design (Poka-Yoke security), the public registration dialog strictly assigns the `Student` role. Administrative accounts can only be provisioned through secure initialization.

**Q: Why does the system refuse to delete a book or member?**  
A: LibriQ enforces strict audit compliance. If a book or member has any past borrowing records in the database, foreign key constraints (`ON DELETE RESTRICT`) prevent deletion so audit trails are never broken. Instead of deleting, deactivate the member or mark copies withdrawn.

**Q: How does duplicate prevention work?**  
A: Duplicate ISBNs, member codes, emails, and phone numbers are strictly blocked with clear error alerts. If a book title and author match an existing title, a confirmation warning dialog asks whether it is a distinct edition before proceeding.

**Q: Are my passwords stored securely?**  
A: Yes. LibriQ uses the industry-standard `scrypt` key derivation function with 16-byte cryptographically secure random salts. Plaintext passwords are never saved in the database or logs.

