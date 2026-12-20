"""Technical support ticket tracking and system diagnostics for IT Support & Administrators."""
from __future__ import annotations

import csv
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func, select

from config import settings
from database.connection import Database
from models.support_ticket import TICKET_SEVERITIES, TICKET_STATUSES, SupportTicket
from services.audit_service import AuditService
from services.permissions import PERM_MANAGE_SUPPORT, PERM_VIEW_LOGS, enforce_permission
from validators.errors import BusinessRuleError, ValidationError


class SupportService:
    """Manages technical support tickets, file/DB diagnostics, and safe report exports."""

    REQUIRED_PATHS = (
        "main.py",
        "config/settings.py",
        "database/connection.py",
        "services/container.py",
        "services/permissions.py",
        "ui/windows/main_window.py",
    )

    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    def list_tickets(self, status_filter: str | None = None) -> list[dict]:
        """List recorded technical support issues ordered newest first."""
        enforce_permission(self.audit, PERM_VIEW_LOGS, "list_support_tickets")
        with self.db.session_scope() as session:
            stmt = select(SupportTicket).order_by(SupportTicket.id.desc())
            if status_filter and status_filter != "ALL":
                stmt = stmt.where(SupportTicket.status == status_filter)
            rows = session.scalars(stmt).all()
            return [
                {
                    "id": t.id,
                    "ticket_code": t.ticket_code,
                    "title": t.title,
                    "description": t.description,
                    "severity": t.severity,
                    "status": t.status,
                    "resolution_notes": t.resolution_notes,
                    "reported_by": t.reported_by,
                    "created_at": t.created_at,
                    "updated_at": t.updated_at,
                }
                for t in rows
            ]

    def create_ticket(
        self,
        title: str,
        description: str,
        severity: str = "MEDIUM",
        reported_by: str | None = None,
    ) -> dict:
        """Record a new technical support issue with strict validation."""
        enforce_permission(self.audit, PERM_MANAGE_SUPPORT, "create_support_ticket")
        clean_title = (title or "").strip()
        clean_desc = (description or "").strip()
        clean_sev = (severity or "MEDIUM").strip().upper()
        errors: dict[str, str] = {}
        if len(clean_title) < 3:
            errors["title"] = "Issue title must be at least 3 characters."
        if len(clean_desc) < 5:
            errors["description"] = "Issue description must be at least 5 characters."
        if clean_sev not in TICKET_SEVERITIES:
            errors["severity"] = f"Severity must be one of {', '.join(TICKET_SEVERITIES)}."
        if errors:
            raise ValidationError(errors)

        reporter = (reported_by or self.audit.current_user or "IT Support").strip()
        with self.db.session_scope() as session:
            next_seq = int(session.scalar(select(func.coalesce(func.max(SupportTicket.id), 0))) or 0) + 1
            code = f"TKT-{next_seq:04d}"
            ticket = SupportTicket(
                ticket_code=code,
                title=clean_title,
                description=clean_desc,
                severity=clean_sev,
                status="OPEN",
                resolution_notes="",
                reported_by=reporter,
            )
            session.add(ticket)
            session.flush()
            self.audit.add_activity(
                session,
                event_type="SUPPORT_TICKET_CREATED",
                description=f"Technical ticket {ticket.ticket_code} [{clean_sev}] created: {clean_title}",
                entity_type="SupportTicket",
                entity_ref=ticket.ticket_code,
            )
            return {
                "id": ticket.id,
                "ticket_code": ticket.ticket_code,
                "title": ticket.title,
                "severity": ticket.severity,
                "status": ticket.status,
                "reported_by": ticket.reported_by,
            }

    def update_ticket_status(self, ticket_id: int, new_status: str, resolution_notes: str = "") -> dict:
        """Update support ticket status and attach resolution notes."""
        enforce_permission(self.audit, PERM_MANAGE_SUPPORT, "update_support_ticket")
        clean_status = (new_status or "").strip().upper()
        if clean_status not in TICKET_STATUSES:
            raise ValidationError({"status": f"Status must be one of {', '.join(TICKET_STATUSES)}."})
        clean_notes = (resolution_notes or "").strip()
        if clean_status == "RESOLVED" and not clean_notes:
            raise ValidationError({"resolution_notes": "Please provide resolution notes before marking RESOLVED."})

        with self.db.session_scope() as session:
            ticket = session.get(SupportTicket, ticket_id)
            if ticket is None:
                raise BusinessRuleError("Support ticket not found.", "TICKET_NOT_FOUND")
            old_status = ticket.status
            ticket.status = clean_status
            if clean_notes:
                ticket.resolution_notes = clean_notes
            ticket.updated_at = datetime.now().replace(microsecond=0)
            session.flush()
            self.audit.add_activity(
                session,
                event_type="SUPPORT_TICKET_UPDATED",
                description=f"Ticket {ticket.ticket_code} status {old_status} -> {clean_status}.",
                entity_type="SupportTicket",
                entity_ref=ticket.ticket_code,
            )
            return {
                "id": ticket.id,
                "ticket_code": ticket.ticket_code,
                "status": ticket.status,
                "resolution_notes": ticket.resolution_notes,
            }

    def run_diagnostics(self, root_dir: str | Path | None = None) -> dict:
        """Run safe read-only file, connectivity, integrity, and environment diagnostics (zero secrets)."""
        enforce_permission(self.audit, PERM_VIEW_LOGS, "run_diagnostics")
        base_dir = Path(root_dir) if root_dir else Path(".")
        file_checks: list[dict] = []
        missing_count = 0
        for rel in self.REQUIRED_PATHS:
            p = base_dir / rel
            exists = p.exists()
            if not exists:
                missing_count += 1
            file_checks.append({
                "path": rel,
                "status": "OK" if exists else "MISSING",
                "size_bytes": p.stat().st_size if exists else 0,
            })

        raw_db = str(self.db.engine.url.database or settings.DB_PATH)
        db_file = Path(raw_db)
        db_connected = db_file.exists()
        integrity = "Unknown"
        fk_count = 0
        if db_connected:
            conn = sqlite3.connect(str(db_file))
            try:
                cur = conn.cursor()
                integrity = str(cur.execute("PRAGMA integrity_check").fetchone()[0]).upper()
                fk_count = len(cur.execute("PRAGMA foreign_key_check").fetchall())
            finally:
                conn.close()

        log_dir = settings.LOG_DIR
        log_files = list(log_dir.glob("*.log")) if log_dir.exists() else []
        overall = "HEALTHY" if (missing_count == 0 and db_connected and integrity == "OK" and fk_count == 0) else "ATTENTION NEEDED"

        with self.db.session_scope() as session:
            self.audit.add_activity(
                session,
                event_type="SYSTEM_DIAGNOSTICS_RUN",
                description=f"Technical diagnostics completed ({overall}; integrity={integrity}, fk={fk_count}).",
                entity_type="System",
                entity_ref=overall,
            )

        return {
            "checked_at": datetime.now().strftime("%d-%b-%Y %H:%M:%S"),
            "overall_status": overall,
            "app_version": settings.APP_VERSION,
            "python_version": sys.version.split()[0],
            "db_connected": db_connected,
            "db_path": str(db_file),
            "db_size_kb": round(db_file.stat().st_size / 1024, 1) if db_connected else 0.0,
            "integrity_status": integrity,
            "fk_violations": fk_count,
            "required_files": file_checks,
            "missing_files_count": missing_count,
            "log_files_count": len(log_files),
        }

    def export_diagnostic_report(self, path: str | Path, diagnostics: dict | None = None) -> Path:
        """Export sanitized system diagnostics report to PDF or CSV."""
        enforce_permission(self.audit, PERM_VIEW_LOGS, "export_diagnostic_report")
        diag = diagnostics or self.run_diagnostics()
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        rows = [
            ["Overall Status", diag["overall_status"]],
            ["Checked At", diag["checked_at"]],
            ["Application Version", diag["app_version"]],
            ["Python Version", diag["python_version"]],
            ["Database Connected", "Yes" if diag["db_connected"] else "No"],
            ["Database Size", f"{diag['db_size_kb']} KB"],
            ["SQLite Integrity", diag["integrity_status"]],
            ["FK Violations", str(diag["fk_violations"])],
            ["Missing Core Files", str(diag["missing_files_count"])],
            ["Active Log Files", str(diag["log_files_count"])],
        ]
        for fc in diag.get("required_files", []):
            rows.append([f"File: {fc['path']}", f"{fc['status']} ({fc['size_bytes']} B)"])

        if out.suffix.lower() == ".csv":
            with out.open("w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["Diagnostic Check", "Result"])
                w.writerows(rows)
            return out

        styles = getSampleStyleSheet()
        doc = SimpleDocTemplate(str(out), pagesize=A4)
        story = [
            Paragraph(f"{settings.APP_NAME} — Technical Diagnostic Report", styles["Title"]),
            Paragraph(f"Generated: {diag['checked_at']}", styles["Normal"]),
            Spacer(1, 12),
        ]
        tbl = Table([["Diagnostic Check", "Result"], *rows], colWidths=[220, 260])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ]))
        story.append(tbl)
        doc.build(story)
        return out
