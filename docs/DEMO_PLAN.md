# Demonstration Plan for Faculty (about 12 minutes)

**Preparation:** `python scripts/seed_data.py --reset --with-defects --demo-trend`, then `python main.py`.

| Min | Step | Point to make (TQM link) |
|---|---|---|
| 0-1 | Introduce goal: improve data accuracy; prevention over inspection | Primary quality goal |
| 1-2 | Dashboard: numbers, charts | Fact-based, real database values |
| 2-4 | Books: type "cle" (auto-complete); type bad ISBN (red border); Add -> search-before-add window; add duplicate ISBN -> blocked | Masks, auto-complete, search before add, duplicate prevention |
| 4-5 | Category dropdown; delete a book -> confirmation -> Cancel | Standardization; confirmation |
| 5-6 | Members: register, then try same email/phone | Uniqueness at service and database level |
| 6-8 | Issue/Return: issue a copy, try issuing it again, return an overdue copy and show fine | Consistency, automation |
| 8-10 | Data Quality: metric cards, *Existing issues* (the seeded defects), *Prevented attempts* tab (events from the demo), definitions tab | Existing vs prevented; defined metrics |
| 10-11 | Save snapshot; show trend chart and explain DEMO label honestly | Continuous improvement (PDCA); no invented claims |
| 11-12 | Reports: export PDF and Excel; mention tests and docs | Traceability and verification |

**Fallback:** if the GUI misbehaves, run `python scripts/run_quality_check.py` and `python -m pytest -v` in the terminal.
