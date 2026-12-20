"""Load OPTIONAL sample data (books, members, loans) through the real services.

    python scripts/seed_data.py                 add sample data
    python scripts/seed_data.py --reset         delete the database first, then add sample data
    python scripts/seed_data.py --with-defects  also insert a few INTENTIONALLY bad legacy records
                                                so the Data Quality screen has something to detect
    python scripts/seed_data.py --demo-trend    also add clearly labelled DEMO quality snapshots

Because the data goes through the services, every sample record is validated exactly like real input.
"""
import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import settings  # noqa: E402
from models import Book, BookCopy, Member  # noqa: E402
from services.container import AppContext  # noqa: E402
from utils.text import normalize_for_match  # noqa: E402
from validators.errors import BusinessRuleError, DuplicateError, ValidationError  # noqa: E402
from validators.isbn import isbn13_check_digit  # noqa: E402


def isbn_from_prefix(nine_digits: str) -> str:
    body = "978" + nine_digits
    return body + isbn13_check_digit(body)


BOOKS = [
    ("The C Programming Language", "Brian W. Kernighan, Dennis M. Ritchie", "Computer Science", "9780131103627", "Prentice Hall", 1988, 3),
    ("Clean Code", "Robert C. Martin", "Computer Science", "9780132350884", "Prentice Hall", 2008, 2),
    ("Design Patterns", "Erich Gamma et al.", "Computer Science", "9780201633610", "Addison-Wesley", 1994, 2),
    ("The Pragmatic Programmer", "Andrew Hunt, David Thomas", "Computer Science", "9780135957059", "Addison-Wesley", 2019, 2),
    ("Introduction to Algorithms", "Thomas H. Cormen et al.", "Computer Science", "9780262033848", "MIT Press", 2009, 3),
    ("Database System Concepts", "Abraham Silberschatz et al.", "Computer Science", isbn_from_prefix("007352332"), "McGraw-Hill", 2010, 2),
    ("Advanced Engineering Mathematics", "Erwin Kreyszig", "Mathematics", isbn_from_prefix("047008484"), "Wiley", 2011, 2),
    ("Total Quality Management", "Dale H. Besterfield", "Management", isbn_from_prefix("013611184"), "Pearson", 2011, 3),
    ("Concepts of Physics", "H. C. Verma", "Science", None, "Bharati Bhawan", 1992, 2),
    ("Wings of Fire", "A. P. J. Abdul Kalam", "Biography", isbn_from_prefix("817371146"), "Universities Press", 1999, 2),
    ("Discovery of India", "Jawaharlal Nehru", "History", None, "Oxford University Press", 1946, 1),
    ("Strength of Materials", "R. K. Bansal", "Engineering", isbn_from_prefix("817008252"), "Laxmi Publications", 2010, 2),
]

MEMBERS = [
    ("Asha Rawat", "asha.rawat@example.com", "9876543210", "Student"),
    ("Ravi Kumar", "ravi.kumar@example.com", "9812345678", "Student"),
    ("Neha Sharma", "neha.sharma@example.com", "9123456780", "Student"),
    ("Dr. Anil Verma", "anil.verma@example.com", "9988776655", "Faculty"),
    ("Priya Singh", "priya.singh@example.com", "8899001122", "Student"),
    ("Mohit Gupta", "mohit.gupta@example.com", "7001234567", "Staff"),
    ("Sana Khan", "sana.khan@example.com", "9090909090", "Student"),
    ("Vikram Joshi", "vikram.joshi@example.com", "8123456789", "Guest"),
]


def seed(ctx: AppContext) -> None:
    added_books = added_members = skipped = 0
    for title, author, category, isbn, publisher, year, copies in BOOKS:
        try:
            ctx.books.add_book(title, author, category, copies, isbn, publisher, year)
            added_books += 1
        except (DuplicateError, ValidationError) as exc:
            skipped += 1
            print(f"  skipped book '{title}': {exc}")
    for name, email, phone, member_type in MEMBERS:
        try:
            ctx.members.register_member(ctx.members.next_member_code(), name, email, phone, member_type)
            added_members += 1
        except (DuplicateError, ValidationError) as exc:
            skipped += 1
            print(f"  skipped member '{name}': {exc}")

    # sample loans: one open, one overdue, one returned late, one returned on time
    today = date.today()
    loans = [("BK-00001-C01", "MEM-00001", 5, None), ("BK-00002-C01", "MEM-00002", 30, None),
             ("BK-00003-C01", "MEM-00003", 40, 20), ("BK-00004-C01", "MEM-00004", 10, 4)]
    for copy_code, member_code, days_ago, returned_days_ago in loans:
        try:
            ctx.circulation.issue_book(copy_code, member_code, today - timedelta(days=days_ago))
            if returned_days_ago is not None:
                ctx.circulation.return_book(copy_code, today - timedelta(days=returned_days_ago))
        except (BusinessRuleError, ValidationError) as exc:
            skipped += 1
            print(f"  skipped loan {copy_code}: {exc}")
    print(f"Added {added_books} books, {added_members} members, sample loans. Skipped: {skipped}")
    provisioned = ctx.auth.ensure_stakeholder_presets()
    if provisioned:
        print(f"Provisioned SRS stakeholder presets: {', '.join(provisioned)}")


def add_defects(ctx: AppContext) -> None:
    """Insert bad 'legacy import' rows directly (bypassing the services) for the quality demo."""
    with ctx.db.session_scope() as s:
        existing_book = s.query(Book).filter((Book.book_code == "BK-90001") | (Book.isbn == "9780131103620")).first()
        if not existing_book:
            book = Book(book_code="BK-90001", isbn="9780131103620", title="Legacy Import Book", author="Unknown",
                        title_norm=normalize_for_match("Legacy Import Book"), author_norm="unknown", category="Cooking")
            s.add(book)
            s.flush()
            s.add(BookCopy(book_id=book.id, copy_code="BK-90001-C01"))
        
        existing_member = s.query(Member).filter((Member.member_code == "MEM-90001") | (Member.email == "legacy@gmail") | (Member.phone == "5876543210")).first()
        if not existing_member:
            s.add(Member(member_code="MEM-90001", full_name="Legacy Member", name_norm="legacy member",
                         email="legacy@gmail", phone="5876543210", member_type="Student", status="ACTIVE"))
        
        first = s.query(BookCopy).filter(BookCopy.status == "AVAILABLE", BookCopy.copy_code.like("BK-00005%")).first()
        if first:
            first.status = "ISSUED"          # ISSUED without any open loan
    print("Inserted intentional legacy defects (invalid ISBN, category, email, phone, copy status).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Load sample data")
    parser.add_argument("--reset", action="store_true", help="delete the existing database first")
    parser.add_argument("--with-defects", action="store_true", help="add intentionally bad legacy records")
    parser.add_argument("--demo-trend", action="store_true", help="add labelled DEMO quality snapshots")
    args = parser.parse_args()

    if args.reset and settings.DB_PATH.exists():
        settings.DB_PATH.unlink()
        print("Existing database deleted.")
    ctx = AppContext()
    seed(ctx)
    if args.with_defects:
        add_defects(ctx)
    if args.demo_trend:
        print(f"Added {ctx.quality.add_demo_history()} DEMO snapshots (sample data, not measurements).")
    report = ctx.quality.run_checks()
    print(f"Quality check: {report.records_with_issues} record(s) with issues out of {report.total_checked}.")
    ctx.close()


if __name__ == "__main__":
    main()
