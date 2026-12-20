# Architecture and Module-wise Explanation

## Layers and how modules connect
All imports start at the project root (run `python main.py` from that folder), e.g. `from services.book_service import BookService`.

```
main.py -> ui.windows.MainWindow(ctx)
ctx = services.container.AppContext   (creates Database, wires every service)
ui  -> services -> repositories -> models -> SQLite
        services -> validators (shared rules)      services -> utils, config
reports/, analytics/ are used by services and ui (pure functions + exporters)
```
Rules: UI never queries the database; repositories contain only queries; services contain business rules and
transactions; validators know nothing about the database; services return plain dicts (no detached ORM objects).

## Module-wise explanation
| Folder / file | Responsibility |
|---|---|
| `config/settings.py` | Loan period, fine rule, dropdown vocabularies, limits, paths (one place = standardization) |
| `config/logging_config.py` | Rotating log file `logs/library.log` |
| `models/` | SQLAlchemy tables: Book, BookCopy, Member, IssueTransaction, ActivityLog, QualityEvent, QualitySnapshot |
| `database/connection.py` | Engine, `PRAGMA foreign_keys=ON`, `session_scope()` (commit or full rollback) |
| `validators/` | `isbn.py` (ISBN-10/13, canonical ISBN-13), `rules.py` (single-field rules), `book_validator.py`, `member_validator.py`, `transaction_validator.py`, `errors.py` |
| `repositories/` | Queries: books/copies, members, transactions, logs |
| `services/book_service.py` | Add (duplicate checks), update, delete (history-safe), copies |
| `services/member_service.py` | Register, update, deactivate, duplicate search |
| `services/circulation_service.py` | Issue, return, overdue, fines, atomic transactions |
| `services/search_service.py` | Search + auto-complete suggestions |
| `services/quality_service.py` | Rule checks on existing data, prevented-attempt summary, snapshots |
| `services/audit_service.py` | Activity log (same transaction) and quality events (own transaction) |
| `services/dashboard_service.py`, `export_service.py`, `container.py` | Dashboard numbers, report export, wiring |
| `analytics/quality_metrics.py` | Metric definitions and formulas (pure, testable) |
| `analytics/charts.py` | Matplotlib figures with empty-state messages |
| `reports/` | `report_data.py` (DataFrames), `pdf_exporter.py`, `excel_exporter.py` |
| `ui/windows/` | Dashboard, Books, Members, Issue/Return, Search, Quality, Reports, Help, Main window |
| `ui/dialogs/`, `ui/widgets/` | Confirm, duplicate, search-before-add, copies, about; auto-complete, masked inputs, table, charts |
| `scripts/` | init_db, seed_data, run_quality_check, generate_reports |
| `tests/` | pytest suite |

## Validation layers (defence in depth)
1. GUI: input masks, dropdowns, regex filters, live ISBN colour.
2. Validators: full rules with fix-it messages (used by every entry point).
3. Services: uniqueness and business rules inside one transaction.
4. Database: UNIQUE, CHECK, FOREIGN KEY RESTRICT, partial unique index.

## Why database constraints support TQM
Even if a bug or a script bypasses the GUI, SQLite refuses duplicate ISBNs/IDs/emails/phones, two open loans for one
copy, due dates before issue dates and deletion of records that have history. Defects are prevented at the source.

## Transactions
`session_scope()` commits only if the whole block succeeds. Issue = loan row + copy status + activity log in one
transaction, so a failure leaves no partial update.

## Prevented attempts vs existing issues
`QualityEvent` rows record rejected attempts (written in their own transaction after rollback). `QualitySnapshot`
rows store measurements of data that exists. They are reported separately.
