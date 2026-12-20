"""Database Administrator (DBA) Dashboard: integrity checks, table metrics, safe backup & recovery."""
from __future__ import annotations

import csv
from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from analytics.quality_metrics import format_pass_rate
from services.container import AppContext
from ui.dialogs.backup_restore_dialog import BackupRestoreDialog
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.widgets.stat_card import StatCard
from ui.windows.base_page import BasePage

TABLE_COLS = [
    ("table", "Database Table"),
    ("rows", "Record Count"),
]

BACKUP_COLS = [
    ("filename", "Backup Archive"),
    ("size_kb", "Size (KB)"),
    ("created_at", "Created Timestamp"),
]

DB_LOG_COLS = [
    ("timestamp", "Timestamp"),
    ("event_type", "Event"),
    ("entity_ref", "Reference"),
    ("description", "Details"),
]

ANOMALY_COLS = [
    ("entity_type", "Entity / Scope"),
    ("entity_ref", "Reference"),
    ("rule_code", "Check / Rule"),
    ("message", "Diagnostic Finding"),
]


class DBADashboardWindow(BasePage):
    """Database reliability, PRAGMA integrity diagnostics, and safe disaster recovery console."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "Database Administration Dashboard",
            "Verify SQLite structural integrity, inspect foreign-key consistency, and perform confirmed backups/recovery.",
            scrollable=True,
        )
        self.ctx = ctx

        # Action Control Bar
        bar = QFrame()
        bar.setObjectName("card")
        b_layout = QHBoxLayout(bar)
        b_layout.setContentsMargins(14, 10, 14, 10)
        b_layout.setSpacing(10)

        lbl = QLabel("DBA Operations:")
        lbl.setStyleSheet("color: #475569; font-weight: 600; font-size: 9.5pt;")
        b_layout.addWidget(lbl)

        btn_check = QPushButton("Run Integrity && FK Check")
        set_kind(btn_check, "navy")
        btn_check.setIcon(get_icon("database", color="#ffffff", size=14))
        btn_check.clicked.connect(self._run_integrity_check)

        btn_backup = QPushButton("Create Verified Backup")
        set_kind(btn_backup, "success")
        btn_backup.setIcon(get_icon("snapshot", color="#ffffff", size=14))
        btn_backup.clicked.connect(self._create_backup)

        btn_verify = QPushButton("Verify Backup File")
        set_kind(btn_verify, "secondary")
        btn_verify.setIcon(get_icon("shield", color="#1e293b", size=14))
        btn_verify.clicked.connect(self._verify_selected_backup)

        btn_mgr = QPushButton("Backup && Restore Manager...")
        set_kind(btn_mgr, "primary")
        btn_mgr.setIcon(get_icon("refresh", color="#ffffff", size=14))
        btn_mgr.clicked.connect(self._open_backup_manager)

        b_layout.addWidget(btn_check)
        b_layout.addWidget(btn_backup)
        b_layout.addWidget(btn_verify)
        b_layout.addWidget(btn_mgr)
        b_layout.addStretch()
        self.root.addWidget(bar)

        # 8 DBA KPI Cards
        names = [
            "Database health",
            "Total records",
            "Database file size",
            "Foreign key violations",
            "Backup archives",
            "Last backup",
            "Data quality pass rate",
            "Database status",
        ]
        self.cards = {n: StatCard(n) for n in names}
        grid = QGridLayout()
        grid.setSpacing(12)
        for i, card in enumerate(self.cards.values()):
            grid.addWidget(card, i // 4, i % 4)
        self.root.addLayout(grid)

        # Tabs: Table Row Counts | Backup Archives | Database Event Logs
        self.tabs = QTabWidget()
        self.tables_table = DataTable(TABLE_COLS, "No SQLite tables found.")
        self.tables_table.setMinimumHeight(280)
        self.backups_table = DataTable(BACKUP_COLS, "No backups created yet.")
        self.backups_table.setMinimumHeight(280)
        self.logs_table = DataTable(DB_LOG_COLS, "No database/backup audit logs yet.")
        self.logs_table.setMinimumHeight(280)

        # Data Maintenance & Diagnostics Tab
        maint_tab = QWidget()
        maint_l = QVBoxLayout(maint_tab)
        maint_l.setContentsMargins(10, 10, 10, 10)
        maint_l.setSpacing(10)

        maint_bar = QHBoxLayout()
        btn_scan = QPushButton("Run Anomaly Scan")
        set_kind(btn_scan, "navy")
        btn_scan.setIcon(get_icon("quality", color="#ffffff", size=14))
        btn_scan.clicked.connect(self.refresh)

        btn_export_db = QPushButton("Export DB Diagnostic Report")
        set_kind(btn_export_db, "secondary")
        btn_export_db.setIcon(get_icon("export", color="#1e293b", size=14))
        btn_export_db.clicked.connect(self._export_db_diagnostics)

        self.lbl_maint_summary = QLabel("Non-destructive consistency scan active.")
        self.lbl_maint_summary.setStyleSheet("color: #334155; font-weight: 600;")

        maint_bar.addWidget(btn_scan)
        maint_bar.addWidget(btn_export_db)
        maint_bar.addStretch()
        maint_l.addLayout(maint_bar)
        maint_l.addWidget(self.lbl_maint_summary)

        self.maintenance_table = DataTable(ANOMALY_COLS, "No duplicates, FK mismatches, or missing reference anomalies detected.")
        self.maintenance_table.setMinimumHeight(240)
        maint_l.addWidget(self.maintenance_table, 1)
        self._last_anomalies: list[dict] = []

        self.tabs.addTab(self.tables_table, get_icon("database", color="#0d9488", size=15), "Table Statistics")
        self.tabs.addTab(self.backups_table, get_icon("snapshot", color="#0284c7", size=15), "Backup History")
        self.tabs.addTab(self.logs_table, get_icon("reports", color="#64748b", size=15), "Database Logs")
        self.tabs.addTab(maint_tab, get_icon("shield", color="#d97706", size=15), "Data Maintenance && Diagnostics")
        self.root.addWidget(self.tabs, 1)

        self.refresh()

    def refresh(self) -> None:
        try:
            h = self.ctx.dashboard.technical_health_stats(self.ctx.backup.backup_dir)
            q = self.ctx.quality.run_checks()
            activities = self.ctx.audit.recent_activities(100)
        except Exception as exc:
            handle_exception(self, exc)
            return

        self.cards["Database health"].set_value(h["integrity_status"])
        self.cards["Total records"].set_value(h["total_records"])
        self.cards["Database file size"].set_value(f"{h['db_size_kb']} KB")
        self.cards["Foreign key violations"].set_value(h["fk_violations_count"])
        self.cards["Backup archives"].set_value(h["backup_count"])
        self.cards["Last backup"].set_value(h["last_backup_time"])
        self.cards["Data quality pass rate"].set_value(format_pass_rate(q.pass_rate))
        self.cards["Database status"].set_value(h["db_status"])

        table_rows = [{"table": t, "rows": cnt} for t, cnt in h["table_counts"].items()]
        self.tables_table.set_rows(table_rows)
        self.backups_table.set_rows(h["backups"])

        db_logs = [
            a for a in activities
            if a.get("event_type") in ("BACKUP_CREATED", "BACKUP_RESTORED", "BACKUP_VERIFIED", "AUTH_INITIALIZED", "STAKEHOLDER_PROVISIONED")
            or a.get("entity_type") == "Database"
        ]
        self.logs_table.set_rows(db_logs)

        anomalies: list[dict] = []
        for v in h["fk_violations"]:
            anomalies.append({
                "entity_type": "Foreign Key",
                "entity_ref": "SQLite Schema",
                "rule_code": "PRAGMA_FOREIGN_KEY_CHECK",
                "message": str(v),
            })
        for issue in q.issues:
            anomalies.append({
                "entity_type": issue.entity_type,
                "entity_ref": issue.entity_ref,
                "rule_code": issue.rule_code,
                "message": issue.message,
            })
        self._last_anomalies = anomalies
        self.maintenance_table.set_rows(anomalies)
        self.lbl_maint_summary.setText(
            f"Consistency Scan: {len(anomalies)} anomaly/anomalies found across {h['total_records']} records "
            f"(SQLite Integrity: {h['integrity_status']}, FK Violations: {h['fk_violations_count']})."
        )

    def _run_integrity_check(self) -> None:
        self.refresh()
        try:
            h = self.ctx.dashboard.technical_health_stats(self.ctx.backup.backup_dir)
            if h["integrity_status"] == "OK" and h["fk_violations_count"] == 0:
                show_info(
                    self,
                    "SQLite Integrity Verified",
                    f"PRAGMA integrity_check: {h['integrity_status']}\n"
                    f"Foreign Key Violations: 0\n"
                    f"Total Records Audited: {h['total_records']} across {len(h['table_counts'])} tables.",
                )
            else:
                show_warning(
                    self,
                    "Integrity Warning",
                    f"Integrity: {h['integrity_status']}\nFK violations: {h['fk_violations_count']}",
                )
        except Exception as exc:
            handle_exception(self, exc)

    def _create_backup(self) -> None:
        try:
            path = self.ctx.backup.create_backup()
            show_info(self, "Backup Created", f"Verified SQLite backup saved:\n{path}")
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def _open_backup_manager(self) -> None:
        dlg = BackupRestoreDialog(self, self.ctx)
        dlg.exec()
        self.refresh()
        self.data_changed.emit()

    def _verify_selected_backup(self) -> None:
        row = self.backups_table.selected_row()
        if not row:
            backups = self.ctx.backup.list_backups()
            if not backups:
                show_warning(self, "No Backups Found", "Create a backup first before verifying archives.")
                return
            target = backups[0]["filepath"]
        else:
            target = str(Path(self.ctx.backup.backup_dir) / row["filename"])
        try:
            res = self.ctx.backup.verify_backup(target)
            msg = (
                f"Archive: {res['filename']} ({res['size_kb']} KB)\n"
                f"PRAGMA integrity_check: {res['integrity']}\n"
                f"Foreign Key Violations: {res['fk_violations']}\n"
                f"Tables Present: {res['table_count']}"
            )
            if res["ok"]:
                show_info(self, "Backup Archive Verified", msg)
            else:
                show_warning(self, "Backup Archive Issue", msg)
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def _export_db_diagnostics(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Database Diagnostic Report",
            "libriq_dba_diagnostics.csv",
            "CSV Files (*.csv)",
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(["Entity / Scope", "Reference", "Check / Rule", "Diagnostic Finding"])
                if not self._last_anomalies:
                    writer.writerow(["Database", "SQLite", "INTEGRITY_OK", "No duplicates, FK mismatches, or data anomalies found."])
                else:
                    for item in self._last_anomalies:
                        writer.writerow([item["entity_type"], item["entity_ref"], item["rule_code"], item["message"]])
            show_info(self, "Diagnostic Report Exported", f"Database diagnostic report saved to:\n{path}")
        except Exception as exc:
            handle_exception(self, exc)
