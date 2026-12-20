"""Quality monitoring computed from the real database."""
from datetime import date

from models import Book, BookCopy, Member
from utils.text import normalize_for_match


def test_empty_database_has_no_pass_rate(ctx):
    report = ctx.quality.run_checks()
    assert report.total_checked == 0 and report.pass_rate is None


def test_clean_data_scores_100_percent(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    report = ctx.quality.run_checks()
    # 1 book + 1 member + 2 copies + 1 transaction = 5 records
    assert report.total_checked == 5
    assert report.records_with_issues == 0 and report.pass_rate == 100.0


def test_bad_existing_records_are_detected(ctx, book, member):
    with ctx.db.session_scope() as s:                       # bypass services = a 'legacy import'
        bad = Book(book_code="BK-90001", isbn="9780131103620", title="Legacy", author="Unknown",
                   title_norm=normalize_for_match("Legacy"), author_norm="unknown", category="Cooking")
        s.add(bad)
        s.flush()
        s.add(BookCopy(book_id=bad.id, copy_code="BK-90001-C01"))
        s.add(Member(member_code="MEM-90001", full_name="Legacy Member", name_norm="legacy member",
                     email="legacy@gmail", phone="5876543210", member_type="Student"))
    report = ctx.quality.run_checks()
    assert {"BOOK_ISBN_INVALID", "BOOK_CATEGORY_INVALID", "MEMBER_EMAIL_INVALID",
            "MEMBER_PHONE_INVALID"} <= set(report.issues_by_type)
    # total = 2 books + 2 members + 3 copies = 7; failing records = 1 book + 1 member = 2
    assert report.total_checked == 7 and report.records_with_issues == 2
    assert report.pass_rate == round(5 / 7 * 100, 2)


def test_copy_availability_mismatch_is_detected(ctx, book):
    with ctx.db.session_scope() as s:
        s.query(BookCopy).filter(BookCopy.copy_code == "BK-00001-C01").one().status = "ISSUED"
    assert "COPY_AVAILABILITY_MISMATCH" in ctx.quality.run_checks().issues_by_type


def test_possible_duplicate_books_are_flagged(ctx, book):
    ctx.books.add_book("Clean Code", "Robert C. Martin", "Computer Science", confirmed_not_duplicate=True)
    assert ctx.quality.run_checks().issues_by_type.get("BOOK_POSSIBLE_DUPLICATE") == 2


def test_prevented_attempts_are_counted_separately_from_existing_issues(ctx, book):
    try:
        ctx.books.add_book("X", "Y", "Other", isbn="123")
    except Exception:
        pass
    assert ctx.quality.prevented_summary()["validation_failures"] == 1
    assert ctx.quality.run_checks().records_with_issues == 0    # nothing bad reached the database


def test_snapshot_history_and_demo_label(ctx, book, member):
    ctx.quality.save_snapshot()
    ctx.quality.add_demo_history()
    history = ctx.quality.snapshot_history()
    assert len(history) == 5
    assert sum(1 for h in history if h["is_demo"]) == 4
    assert [h for h in history if not h["is_demo"]][0]["pass_rate"] == 100.0


def test_dashboard_numbers_come_from_database(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    stats = ctx.dashboard.stats(today=date.today())
    assert (stats["titles"], stats["copies"], stats["available"], stats["issued"], stats["members"]) == (1, 2, 1, 1, 1)
