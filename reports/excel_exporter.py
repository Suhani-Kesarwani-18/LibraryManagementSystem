"""Excel (.xlsx) export of a report using OpenPyXL."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter


def export_excel(df: pd.DataFrame, path: str | Path, title: str, summary: list[str] | None = None) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = (title[:28] or "Report")
    ws["A1"] = title
    ws["A1"].font = Font(size=14, bold=True)
    row = 2
    for line in summary or []:
        ws.cell(row=row, column=1, value=line)
        row += 1
    row += 1
    header_row = row
    columns = list(df.columns)
    for col, name in enumerate(columns, start=1):
        cell = ws.cell(row=header_row, column=col, value=str(name))
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1E3A8A")
        cell.alignment = Alignment(horizontal="center")
    if df.empty:
        ws.cell(row=header_row + 1, column=1, value="No records found for this report.")
    for r, values in enumerate(df.itertuples(index=False), start=header_row + 1):
        for c, value in enumerate(values, start=1):
            ws.cell(row=r, column=c, value=None if pd.isna(value) else value if isinstance(value, (int, float, str)) else str(value))
    for col, name in enumerate(columns, start=1):
        longest = max([len(str(name))] + [len(str(v)) for v in df.iloc[:, col - 1]] if len(df) else [len(str(name))])
        ws.column_dimensions[get_column_letter(col)].width = min(max(12, longest + 2), 50)
    if columns:
        ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
    wb.save(path)
    return path
