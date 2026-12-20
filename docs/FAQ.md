# FAQ

**Why can I not add a book that I know is new?** Its ISBN may already exist (ISBN-10 and ISBN-13 forms of the same
book count as one). Search the ISBN; if found, use *Add Copies*.

**What does "Possible duplicate" mean?** Another book has the same title and author. Different editions are allowed
after you confirm.

**Why was my phone number rejected?** It must be a 10-digit mobile number starting with 6-9 (optionally +91).

**Why is the ISBN border red?** The check digit is wrong; hover for the digit that would be correct.

**Can I delete a member?** No - deactivate. Deleting would destroy loan history.

**Why can't I delete a book?** It has issue/return history. Mark copies Withdrawn instead.

**How is the data-quality percentage calculated?** Records passed / total records checked x 100, where records are
books, members, copies and transactions. With no records it shows "n/a".

**Difference between existing issues and prevented attempts?** Existing = stored bad data. Prevented = rejected input.

**Why does the trend chart show DEMO?** Those snapshots are sample data added for demonstration.

**Where is data stored?** `data/library.db`; logs in `logs/library.log`; exports in `exports/`.

**How do I reset everything?** Close the app, delete `data/library.db`, run `python scripts/init_db.py`.
