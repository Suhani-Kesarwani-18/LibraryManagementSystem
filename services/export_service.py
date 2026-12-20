"""Builds a report and writes it to PDF or Excel, logging the export."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from config import settings
from reports.excel_exporter import export_excel
from reports.pdf_exporter import export_pdf
from reports.report_data import REPORT_TITLES, Report, ReportData
from services.audit_service import AuditService
from services.permissions import PERM_EXPORT_REPORTS, enforce_permission


class ExportError(Exception):
    """Raised with a user-friendly message when a file cannot be written."""


class ExportService:
    def __init__(self, report_data: ReportData, audit: AuditService):
        self.report_data = report_data
        self.audit = audit

    @staticmethod
    def default_filename(key: str, fmt: str) -> Path:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        ext = {"pdf": "pdf", "excel": "xlsx", "csv": "csv"}.get(fmt, "dat")
        return settings.EXPORT_DIR / f"{key}_{stamp}.{ext}"

    def preview(self, key: str) -> Report:
        return self.report_data.build(key)

    def export(self, key: str, fmt: str, path: str | Path | None = None) -> Path:
        enforce_permission(self.audit, PERM_EXPORT_REPORTS, "export_report")
        if fmt not in ("pdf", "excel", "csv"):
            raise ExportError("Export format must be 'pdf', 'excel', or 'csv'.")
        if key not in REPORT_TITLES:
            raise ExportError(f"Unknown report '{key}'.")
        target = Path(path) if path else self.default_filename(key, fmt)
        try:
            report = self.report_data.build(key)
            if fmt == "csv":
                report.data.to_csv(target, index=False)
            elif fmt == "pdf":
                export_pdf(report.data, target, report.title, report.summary)
            else:
                export_excel(report.data, target, report.title, report.summary)
        except PermissionError as exc:
            raise ExportError(f"Cannot write '{target}'. Close the file if it is open, or choose another folder.") from exc
        except OSError as exc:
            raise ExportError(f"The file could not be written: {exc}") from exc
        self.audit.log_activity("REPORT_EXPORTED", f"{report.title} exported as {fmt.upper()} ({len(report.data)} rows)",
                                "Report", key)
        return target
