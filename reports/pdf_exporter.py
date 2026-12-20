"""PDF export of a report using ReportLab."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import settings


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.drawString(15 * mm, 8 * mm, f"{settings.APP_NAME} - generated {datetime.now():%d-%b-%Y %H:%M}")
    canvas.drawRightString(landscape(A4)[0] - 15 * mm, 8 * mm, f"Page {doc.page}")
    canvas.restoreState()


def export_pdf(df: pd.DataFrame, path: str | Path, title: str, summary: list[str] | None = None) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    cell_style = ParagraphStyle("cell", parent=styles["BodyText"], fontSize=7.5, leading=9)
    head_style = ParagraphStyle("head", parent=cell_style, textColor=colors.white, fontName="Helvetica-Bold")

    doc = SimpleDocTemplate(str(path), pagesize=landscape(A4), leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=15 * mm, title=title)
    story = [Paragraph(escape(title), styles["Title"])]
    for line in summary or []:
        story.append(Paragraph(escape(line), styles["BodyText"]))
    story.append(Spacer(1, 6 * mm))

    columns = [str(c) for c in df.columns]
    if df.empty or not columns:
        story.append(Paragraph("No records found for this report.", styles["Italic"]))
    else:
        table_data = [[Paragraph(escape(c), head_style) for c in columns]]
        for values in df.itertuples(index=False):
            table_data.append([Paragraph(escape("" if pd.isna(v) else str(v)), cell_style) for v in values])
        width = landscape(A4)[0] - 30 * mm
        weights = [max(6, min(40, max(len(c), *(len(str(v)) for v in df.iloc[:, i])))) for i, c in enumerate(columns)]
        col_widths = [width * w / sum(weights) for w in weights]
        table = Table(table_data, colWidths=col_widths, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#9CA3AF")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F4F6")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        story.append(table)
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return path
