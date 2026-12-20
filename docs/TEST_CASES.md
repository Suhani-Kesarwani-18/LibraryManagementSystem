# Test Cases

## A. Automated tests (`python -m pytest -v`)
| Area | Test file | Examples of what is verified |
|---|---|---|
| ISBN | `test_isbn.py` | valid ISBN-10/13, X check digit, ISBN-10 -> ISBN-13, bad check digit message |
| Validators | `test_validators.py` | valid book cleaned; invalid ISBN/copy count/email/phone/name/member ID rejected; dropdown enforced; date rules |
| Fines | `test_fines.py` | overdue days, due-date return = 0, fine = days x rate, cap, disabled |
| Books | `test_book_service.py` | add valid book; invalid ISBN rejected; duplicate ISBN (also ISBN-10) blocked; same title+author warning; DB rejects duplicate ISBN when service bypassed; delete blocked with history |
| Members | `test_member_service.py` | duplicate ID/email/phone blocked; DB UNIQUE; deactivate rules; history kept |
| Circulation | `test_circulation_service.py` | unavailable copy rejected; unknown member; loan limit; future dates; invalid/double return; fine calculation; **failed transaction leaves no partial update**; one open loan per copy at DB level; FK RESTRICT |
| Quality | `test_quality_metrics.py`, `test_quality_service.py` | pass-rate formula, empty dataset = n/a, record counted once; defects detected; prevented vs existing separate; snapshots |
| Search/Reports | `test_search_and_reports.py` | ISBN-10 finds ISBN-13, phone formats, suggestions; report data equals database; Excel/PDF export |
| Exports/Charts | `test_exporters.py`, `test_charts.py` | valid files, empty data handled |

Cancellation: a cancelled confirmation never calls a service (see manual tests M12-M14); failed validation/duplicate
attempts are tested to leave the database unchanged.

## B. Manual GUI tests
| ID | Steps | Expected |
|---|---|---|
| M1 | Start app on empty DB | All screens open; empty-state messages shown; pass rate "n/a" |
| M2 | Members: register valid member | Success message; appears in table; ID suggestion increments |
| M3 | Register with phone typed `12345` | Mask/validator blocks; clear message |
| M4 | Register same email again | Search-before-add shows match; duplicate blocked |
| M5 | Books: type ISBN with wrong last digit | Red border; tooltip gives correct digit; Add refuses |
| M6 | Add book with valid ISBN, 3 copies | Appears with 3 copies / 3 available |
| M7 | Add same ISBN again | Duplicate dialog; nothing added |
| M8 | Type "cle" in Title | Suggestions from existing books |
| M9 | Category dropdown | Only listed values selectable |
| M10 | Issue a copy | Confirm dialog; availability 2; loan in Active tab |
| M11 | Issue same copy again | Not offered / rejected with message |
| M12 | Click Issue, then Cancel | No change anywhere |
| M13 | Delete book, then Cancel | Book remains |
| M14 | Return, Cancel | Loan remains active |
| M15 | Return an overdue loan | Preview and result show overdue days and fine |
| M16 | Delete a book with history | Blocked with explanation |
| M17 | Data Quality: Run check, Save snapshot | Cards update; snapshot appears in trend |
| M18 | After rejected attempts, open Prevented attempts tab | Events listed; counts increased |
| M19 | Seed with `--with-defects`, run check | Existing issues listed (invalid ISBN, email, phone, category, copy status) |
| M20 | Reports: export PDF and Excel | Files open; rows match preview |
| M21 | Close and reopen app | Data still present |
