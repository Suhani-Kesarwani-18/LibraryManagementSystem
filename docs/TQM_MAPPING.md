# TQM Feature-to-Quality-Objective Mapping

Primary goal: **improve data accuracy**.

| Feature | TQM principle | Defect it prevents | Where |
|---|---|---|---|
| Input masks (phone, member ID, year) | Error prevention | Letters/garbage in numeric fields | `ui/widgets/masked_inputs.py` |
| ISBN live check + check-digit validation | Error prevention, accuracy | Mistyped or fake ISBNs | `validators/isbn.py` |
| Dropdown lists (category, type, status) | Standardization | Spelling variants, invalid values | `config/settings.py`, forms |
| Auto-complete from database | Customer focus, consistency | Re-typing an existing title/author differently | `ui/widgets/autocomplete.py`, `search_service.py` |
| Confirmation dialogs | Error prevention | Accidental delete/issue/return | `ui/dialogs/confirm_dialog.py` |
| Search before add | Prevention at source | Duplicate books/members | `search_before_add_dialog.py` |
| Duplicate detection (ISBN, title+author, ID, email, phone) | Consistency | Duplicate records | services + DB UNIQUE |
| Normalized storage (ISBN-13, 10-digit phone, lower-case email) | Standardization | Same value stored in many formats | validators |
| Centralized validation | Consistency | Different rules on different screens | `validators/` |
| Database constraints | Reliability | Bad data from bypassed code | `models/` |
| One open loan per copy, atomic issue/return | Reliability, process automation | Inconsistent availability | `circulation_service.py` |
| Automatic due date and fine | Process automation | Manual calculation errors | `utils/fines.py` |
| History-safe delete / deactivate | Reliability | Lost transaction history | services + FK RESTRICT |
| Activity log | Traceability | Unexplained changes | `audit_service.py` |
| Quality rules on existing data | Fact-based decisions | Hidden bad records | `quality_service.py` |
| Quality events | Monitoring | Unmeasured near-misses | `QualityEvent` |
| Snapshots and trend | Continuous improvement (PDCA) | Improvement claims without evidence | `QualitySnapshot` |
| Reports | Fact-based decisions | Decisions on guesses | `reports/` |

## Metric definitions
* **Total records checked** = books + members + copies + transactions.
* **Records with issues** = records failing >= 1 rule (each counted once).
* **Pass rate** = records passed / total records checked x 100; "n/a" if nothing is checked.
* **Duplicates prevented / validation failures / invalid operations / integrity violations** = counts of quality events by type.
* Improvement is claimed only when two **measured** snapshots show it. DEMO snapshots are sample data.

## PDCA cycle
Plan: define rules. Do: enter data through controlled forms. Check: run quality check, save snapshot. Act: fix listed
issues or tighten a rule, then compare the next snapshot.
