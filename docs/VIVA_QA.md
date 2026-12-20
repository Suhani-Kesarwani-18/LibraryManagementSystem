# Viva Questions and Answers

**1. What is the aim of your project?** To build a library system whose main quality goal is data accuracy, using TQM ideas: prevent errors at entry, standardize data, and measure quality.

**2. How does it apply TQM?** Error prevention (masks, dropdowns, validators, constraints), standardization (one rule set), consistency, process automation (due dates, fines, availability), fact-based decisions (quality metrics) and continuous improvement (snapshots, PDCA).

**3. Prevention vs inspection?** Prevention stops defects before saving (validators, constraints); inspection finds them later (the quality check). Prevention is cheaper; we do both and report them separately.

**4. What is input masking and why is it not enough?** A mask restricts what can be typed (e.g. 10 digits). It cannot check meaning (phone starting with 5, a wrong ISBN check digit), so validation also happens in validators, services and the database.

**5. How do you validate an ISBN?** ISBN-10: sum of digit x weight (10..1) must be divisible by 11 (last may be X). ISBN-13: alternating weights 1 and 3, sum divisible by 10. ISBN-10 is converted to ISBN-13 so both forms are the same book.

**6. How do you detect duplicates?** Hard rules: same ISBN, member ID, email, phone are blocked. Soft rule: same normalized title+author triggers a review dialog, because editions may differ.

**7. Why both service checks and database constraints?** Services give friendly messages; constraints guarantee integrity even if code or scripts bypass the GUI.

**8. Book vs book copy?** A book is the title (bibliographic record); a copy is a physical item with its own status. One title can have many copies; loans refer to copies.

**9. How is availability kept consistent?** Issue/return update the loan row, copy status and log in one transaction; a partial unique index allows only one open loan per copy; the quality check flags mismatches.

**10. What is a database transaction?** A group of operations that is saved completely or not at all. `session_scope()` commits on success and rolls back on any error.

**11. Why can books/members with history not be deleted?** History must be preserved; foreign keys use RESTRICT and the services refuse the action. Members are deactivated.

**12. How is the pass rate calculated?** Records passed / total records checked x 100, over books, members, copies and transactions; each failing record counts once; empty data gives "n/a".

**13. Difference between existing issues and prevented attempts?** Existing issues are bad records stored in the database; prevented attempts are rejected inputs (events). They answer different questions.

**14. How do you prove improvement?** Save a baseline snapshot, fix issues/tighten rules, save another; compare measured pass rates. DEMO snapshots are labelled sample data and are not evidence.

**15. How are fines calculated?** Overdue days = return - due (min 0); fine = days x rate, capped; configurable in settings.py.

**16. What is auto-complete doing technically?** A QCompleter whose list is refreshed from the database as the user types, so users pick existing values.

**17. What is the role of the ORM?** SQLAlchemy maps tables to Python classes, avoids hand-written SQL strings and supports constraints and relationships.

**18. How is the code organized?** Layers: ui -> services -> repositories -> models; shared validators, analytics, reports, utils and config.

**19. How did you test?** pytest suite with an isolated temporary database per test, plus a manual GUI checklist (docs/TEST_CASES.md).

**20. What are the limitations and future work?** Single user, no login, assumes Indian phone format, no fine payments; future: roles, barcode, e-mail reminders, backups.

**21. What is PDCA in your project?** Plan the rules, Do controlled data entry, Check with quality snapshots, Act on listed issues, repeat.

**22. Why SQLite?** Zero-setup, file-based, works offline, supports constraints and foreign keys (enabled with PRAGMA).
