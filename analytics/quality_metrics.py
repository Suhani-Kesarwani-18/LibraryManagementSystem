"""Definitions and pure calculations for the data-quality metrics.

No database code lives here, so every formula can be unit-tested directly.

DEFINITIONS (shown to the user on the Data Quality screen)
-----------------------------------------------------------
Record            One row in books, members, book_copies or issue_transactions.
Total checked     Number of records of all four kinds that exist at the moment of the check.
Rule              A named data-quality check (see RULES). Each record is tested against
                  every rule that applies to its kind.
Record with issue A record that FAILS at least one rule (counted once, however many rules fail).
Records passed    Total checked - records with issues.
Pass rate         records passed / total checked x 100.   If total checked is 0 the rate is
                  undefined and shown as 'n/a' (never as 100 % or 0 %).
Prevented attempt An attempt that was REJECTED before reaching the database (duplicate,
                  validation failure, invalid operation, constraint violation). These are
                  counted separately; they are NOT existing bad records.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

RULES: dict[str, str] = {
    "BOOK_REQUIRED_MISSING": "Book has a blank title or author",
    "BOOK_ISBN_INVALID": "Book ISBN fails the check-digit rule",
    "BOOK_CATEGORY_INVALID": "Book category is not in the controlled list",
    "BOOK_YEAR_INVALID": "Publication year is outside the allowed range",
    "BOOK_NO_COPIES": "Book has no physical copies",
    "BOOK_POSSIBLE_DUPLICATE": "Several books share the same title, author and edition",
    "MEMBER_CODE_INVALID": "Member ID does not follow the MEM-00000 format",
    "MEMBER_NAME_INVALID": "Member name has invalid characters or length",
    "MEMBER_EMAIL_INVALID": "Member email address is invalid",
    "MEMBER_PHONE_INVALID": "Member phone number is invalid",
    "MEMBER_TYPE_INVALID": "Member type or status is not in the controlled list",
    "COPY_AVAILABILITY_MISMATCH": "Copy status disagrees with its open loan records",
    "TXN_DATE_INVALID": "Transaction dates are inconsistent (due/return before issue, or future issue date)",
    "TXN_FINE_INCONSISTENT": "Fine amount is inconsistent with the transaction state",
}

METRIC_DEFINITIONS: list[tuple[str, str]] = [
    ("Total records checked", "Books + members + physical copies + transactions that exist when the check runs."),
    ("Records with issues", "Records failing at least one rule in RULES; each record counted once."),
    ("Records passed", "Total records checked minus records with issues."),
    ("Data quality pass rate",
     "Records passed / Total records checked x 100. Shown as 'n/a' when no records exist (empty dataset)."),
    ("Duplicate attempts prevented", "Count of DUPLICATE_PREVENTED quality events (attempts blocked before saving)."),
    ("Validation failures", "Count of VALIDATION_FAILURE quality events (invalid input rejected by the validators)."),
    ("Invalid operations", "Count of INVALID_OPERATION events (e.g. issuing an unavailable copy)."),
    ("Integrity violations", "Count of INTEGRITY_VIOLATION events (a database constraint stopped a bad write)."),
    ("Trend", "Pass rates of saved snapshots over time. Snapshots marked DEMO are sample data, not measurements."),
]


@dataclass(frozen=True)
class QualityIssue:
    entity_type: str      # Book / Member / Copy / Transaction
    entity_ref: str       # BK-00001, MEM-00001, BK-00001-C01, TXN-12
    rule_code: str
    message: str


@dataclass
class QualityReport:
    generated_at: datetime
    checked_by_entity: dict[str, int]
    total_checked: int
    records_with_issues: int
    records_passed: int
    pass_rate: float | None
    issues: list[QualityIssue] = field(default_factory=list)
    issues_by_type: dict[str, int] = field(default_factory=dict)


def compute_pass_rate(records_passed: int, total_checked: int) -> float | None:
    """Pass rate in percent (2 decimals), or None when nothing was checked."""
    if total_checked <= 0:
        return None
    return round(records_passed / total_checked * 100, 2)


def build_report(checked_by_entity: dict[str, int], issues: list[QualityIssue],
                 generated_at: datetime | None = None) -> QualityReport:
    total = sum(checked_by_entity.values())
    failing = {(i.entity_type, i.entity_ref) for i in issues}
    with_issues = len(failing)
    passed = total - with_issues
    by_type: dict[str, int] = {}
    for issue in issues:
        by_type[issue.rule_code] = by_type.get(issue.rule_code, 0) + 1
    return QualityReport(generated_at or datetime.now().replace(microsecond=0), dict(checked_by_entity), total,
                         with_issues, passed, compute_pass_rate(passed, total), list(issues), by_type)


def format_pass_rate(rate: float | None) -> str:
    return "n/a" if rate is None else f"{rate:.2f}%"
