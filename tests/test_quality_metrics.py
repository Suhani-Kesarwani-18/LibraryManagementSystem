"""Tests for the data-quality metric formulas (pure calculations)."""
from analytics.quality_metrics import QualityIssue, build_report, compute_pass_rate, format_pass_rate


def test_pass_rate_formula():
    assert compute_pass_rate(90, 100) == 90.0
    assert compute_pass_rate(1, 3) == 33.33


def test_empty_dataset_has_no_pass_rate():
    assert compute_pass_rate(0, 0) is None
    assert format_pass_rate(None) == "n/a"
    report = build_report({"Book": 0, "Member": 0}, [])
    assert report.total_checked == 0 and report.pass_rate is None


def test_all_clean_records_give_100_percent():
    report = build_report({"Book": 4, "Member": 6}, [])
    assert report.pass_rate == 100.0 and report.records_passed == 10


def test_record_with_several_issues_is_counted_once():
    issues = [
        QualityIssue("Book", "BK-00001", "BOOK_ISBN_INVALID", "bad isbn"),
        QualityIssue("Book", "BK-00001", "BOOK_NO_COPIES", "no copies"),
        QualityIssue("Member", "MEM-00001", "MEMBER_EMAIL_INVALID", "bad email"),
    ]
    report = build_report({"Book": 5, "Member": 5}, issues)
    assert report.total_checked == 10
    assert report.records_with_issues == 2          # BK-00001 counted once
    assert report.records_passed == 8
    assert report.pass_rate == 80.0
    assert report.issues_by_type["BOOK_ISBN_INVALID"] == 1
    assert len(report.issues) == 3                  # but all three problems are listed
