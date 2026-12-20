"""Search results and report data must match what is stored in the database."""
from datetime import date

import pandas as pd
from openpyxl import load_workbook

from reports.report_data import REPORT_TITLES


def test_search_by_isbn10_title_author_and_code(ctx, book):
    assert len(ctx.search.search_books("0132350882")) == 1          # ISBN-10 typed, ISBN-13 stored
    assert len(ctx.search.search_books("978-0-13-235088-4")) == 1
    assert len(ctx.search.search_books("martin")) == 1
    assert len(ctx.search.search_books("BK-00001")) == 1
    assert ctx.search.search_books("no such book") == []


def test_availability_filter(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    ctx.circulation.issue_book("BK-00001-C02", "MEM-00001")
    assert ctx.search.search_books("", availability="Available") == []
    assert len(ctx.search.search_books("", availability="Not available")) == 1


def test_member_search_by_phone_email_name_and_id(ctx, member):
    for text in ("9876543210", "+91 98765 43210", "asha@example", "rawat", "MEM-00001"):
        assert len(ctx.search.search_members(text)) == 1, text


def test_autocomplete_suggestions_come_from_database(ctx, book, member):
    assert ctx.search.suggest_titles("clea") == ["Clean Code"]
    assert ctx.search.suggest_authors("mart") == ["Robert C. Martin"]
    assert ctx.search.suggest_book_labels("clean") == ["BK-00001 - Clean Code"]
    assert ctx.search.suggest_member_labels("asha") == ["MEM-00001 - Asha Rawat"]


def test_inventory_report_matches_database(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    df = ctx.report_data.build("inventory").data
    row = df.iloc[0]
    assert (row["Book ID"], row["Total Copies"], row["Available"], row["Issued"]) == ("BK-00001", 2, 1, 1)


def test_every_report_builds_even_when_database_is_empty(ctx):
    for key in REPORT_TITLES:
        report = ctx.report_data.build(key)
        assert isinstance(report.data, pd.DataFrame) and len(report.data.columns) > 0


def test_overdue_report_and_excel_export_round_trip(ctx, book, member, tmp_path):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001", date(2026, 9, 1), today=date(2026, 10, 14))
    report = ctx.report_data.build("overdue", today=date(2026, 10, 14))
    assert len(report.data) == 1 and report.data.iloc[0]["Overdue Days"] == 29
    path = ctx.exports.export("inventory", "excel", tmp_path / "inventory.xlsx")
    cells = [c.value for row in load_workbook(path).active.iter_rows() for c in row]
    assert "Clean Code" in cells
    pdf = ctx.exports.export("members", "pdf", tmp_path / "members.pdf")
    assert pdf.read_bytes().startswith(b"%PDF")


def test_export_is_written_to_activity_log(ctx, book, tmp_path):
    ctx.exports.export("inventory", "excel", tmp_path / "x.xlsx")
    assert any(a["event_type"] == "REPORT_EXPORTED" for a in ctx.audit.recent_activities())
