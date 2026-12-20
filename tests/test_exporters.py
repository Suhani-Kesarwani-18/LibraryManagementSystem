"""Tests for PDF and Excel export (they work on DataFrames, so no database is needed)."""
import tempfile
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

from reports.excel_exporter import export_excel
from reports.pdf_exporter import export_pdf

SAMPLE = pd.DataFrame({"Title": ["The C Programming Language", "Data & <Structures>"],
                       "Copies": [3, 2], "Available": [2, 2]})


def test_excel_export_matches_dataframe():
    with tempfile.TemporaryDirectory() as tmp:
        path = export_excel(SAMPLE, Path(tmp) / "inventory.xlsx", "Inventory Report", ["Titles: 2"])
        ws = load_workbook(path).active
        values = [[c.value for c in row] for row in ws.iter_rows()]
        assert ["Title", "Copies", "Available"] in values
        assert ["The C Programming Language", 3, 2] in values
        assert ["Data & <Structures>", 2, 2] in values


def test_excel_export_of_empty_report_is_graceful():
    with tempfile.TemporaryDirectory() as tmp:
        path = export_excel(pd.DataFrame(columns=["Title"]), Path(tmp) / "empty.xlsx", "Empty")
        ws = load_workbook(path).active
        assert any(c.value == "No records found for this report." for row in ws.iter_rows() for c in row)


def test_pdf_export_creates_valid_pdf_even_with_special_characters():
    with tempfile.TemporaryDirectory() as tmp:
        path = export_pdf(SAMPLE, Path(tmp) / "inventory.pdf", "Inventory Report", ["Titles: 2"])
        assert path.read_bytes().startswith(b"%PDF")


def test_pdf_export_of_empty_report_is_graceful():
    with tempfile.TemporaryDirectory() as tmp:
        path = export_pdf(pd.DataFrame(columns=["Title", "Copies"]), Path(tmp) / "empty.pdf", "Empty Report")
        assert path.stat().st_size > 500
