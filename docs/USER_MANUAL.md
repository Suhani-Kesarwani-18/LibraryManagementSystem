# User Manual

## Starting
Run `python main.py`. The left sidebar switches between screens. After any change every screen refreshes itself.

## Colour hints
Red input border = the value breaks a rule (hover to read how to fix it). Green = valid. Cancel is always the
default button in confirmation dialogs.

## Dashboard
Shows titles, physical copies, available, issued, members, overdue loans, records checked, quality pass rate, two
charts and the ten latest activities. Numbers come from the database.

## Books
1. **Search:** type ISBN, title, author or book ID (suggestions appear); filter by category/availability.
2. **Add a book:** fill the form (Title, Author, Category are required; ISBN optional but checked), set "Copies",
   click **Add New Book**. A *search window* opens first - if the book exists, click *Found it - cancel adding* and
   use **Add Copies** instead. If not, click *Not found - continue adding*.
3. **Possible duplicate:** same ISBN is always blocked. Same title+author shows the matches; confirm only if it is a
   different edition/book.
4. **Update:** select a row, edit, **Update Selected**, confirm.
5. **Delete:** select a row, **Delete Selected**, confirm. Books with issue history cannot be deleted.
6. **Copies:** **Add Copies** adds more; **Manage Copies** marks copies Lost / Withdrawn / Available or sets condition
   (Issued is controlled by Issue/Return).

## Members
Register with the next suggested ID (format MEM-00001), name, email, 10-digit phone, type, status. Search before
register works like books. **Update Selected** edits details (the ID never changes). **Deactivate** stops borrowing
but keeps history; not allowed while the member holds books.

## Issue / Return
*Issue:* choose member (type name or ID), book (title or ID), pick an available copy, issue date (not in future);
due date is automatic ({loan period} days). Confirm. Rules: copy must be available, member ACTIVE, max 3 books each.
*Return:* choose the issued copy, return date; the screen previews overdue days and fine. Confirm.
Tabs list active loans, overdue loans and full history.

**Fine rule:** overdue days = return date - due date (never negative); fine = days x rate (default 2.00 per day) up to
a maximum (default 500). Change values in `config/settings.py`.

## Search
Choose Books or Members, type a term, apply filters. "No results" messages explain what to try.

## Data Quality
* **Run Quality Check** recalculates metrics from the data that exists.
* **Save Snapshot** stores the measurement (first one = baseline). Save regularly to see the trend.
* **Existing issues** = bad records in the database. **Prevented attempts** = bad input blocked before saving.
* **Add DEMO Trend Data** inserts labelled sample snapshots for demonstration only.
* *Metric definitions* tab explains every number and denominator.

## Reports
Pick a report, **Preview**, then **Export PDF** or **Export Excel**. Reports: inventory, categories, members,
issue/return history, overdue, available vs issued, data quality, validation failures, duplicate prevention.

## Help
Quick start, FAQ, TQM principles, accuracy features and About.
