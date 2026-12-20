"""IT Support System Monitoring Dashboard: technical health, logs, backups, security alerts."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from models.support_ticket import TICKET_SEVERITIES, TICKET_STATUSES
from services.container import AppContext
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.widgets.stat_card import StatCard
from ui.windows.base_page import BasePage

ACTIVITY_COLS = [
    ("timestamp", "Timestamp"),
    ("event_type", "Event Type"),
    ("user_id", "Actor"),
    ("result", "Result"),
    ("description", "Details (Masked)"),
]

ERROR_COLS = [
    ("file", "Log File"),
    ("entry", "Error / Exception Entry"),
]

BACKUP_COLS = [
    ("filename", "Backup Archive"),
    ("size_kb", "Size (KB)"),
    ("created_at", "Created Timestamp"),
]

TICKET_COLS = [
    ("ticket_code", "Ticket ID"),
    ("severity", "Severity"),
    ("status", "Status"),
    ("title", "Issue Title"),
    ("reported_by", "Reported By"),
    ("resolution_notes", "Resolution Notes"),
]

DIAG_COLS = [
    ("path", "Core Application Component"),
    ("status", "Status"),
    ("size_bytes", "Size (Bytes)"),
]


class ITSupportDashboardWindow(BasePage):
    """Read-only technical monitoring screen for IT Support (zero authentication secrets exposed)."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "IT Support & System Monitoring",
            "Monitor runtime health, database connectivity, error logs, backup status, and masked security events.",
            scrollable=True,
        )
        self.ctx = ctx

        # Notice & Refresh Bar
        bar = QFrame()
        bar.setObjectName("card")
        b_layout = QHBoxLayout(bar)
        b_layout.setContentsMargins(14, 10, 14, 10)
        b_layout.setSpacing(10)

        s_icon = QLabel()
        s_icon.setPixmap(get_pixmap("shield", color="#0891b2", size=18))
        b_layout.addWidget(s_icon)
        s_txt = QLabel(
            "Privacy & Zero-Secret Policy: Authentication hashes and plaintext credentials are never exposed."
        )
        s_txt.setStyleSheet("color: #155e75; font-size: 9pt; font-weight: 600;")
        b_layout.addWidget(s_txt, 1)

        btn_refresh = QPushButton("Refresh Telemetry")
        set_kind(btn_refresh, "primary")
        btn_refresh.setIcon(get_icon("refresh", color="#ffffff", size=14))
        btn_refresh.clicked.connect(self.refresh)
        b_layout.addWidget(btn_refresh)
        self.root.addWidget(bar)

        # 7+1 KPI Stat Cards
        names = [
            "Application status",
            "Database status",
            "Last backup",
            "Application errors",
            "System activity",
            "Security alerts",
            "App version",
            "Database file size",
        ]
        self.cards = {n: StatCard(n) for n in names}
        grid = QGridLayout()
        grid.setSpacing(12)
        for i, card in enumerate(self.cards.values()):
            grid.addWidget(card, i // 4, i % 4)
        self.root.addLayout(grid)

        # Tabs: Security & Activity Logs | Error Logs | Backup Status
        self.tabs = QTabWidget()

        self.activity_table = DataTable(ACTIVITY_COLS, "No activity events recorded.")
        self.activity_table.setMinimumHeight(300)

        self.security_table = DataTable(ACTIVITY_COLS, "No failed login or unauthorized access alerts.")
        self.security_table.setMinimumHeight(300)

        self.error_table = DataTable(ERROR_COLS, "No application errors or exceptions logged.")
        self.error_table.setMinimumHeight(300)

        self.backup_table = DataTable(BACKUP_COLS, "No backup files created yet.")
        self.backup_table.setMinimumHeight(300)

        # Support Management Tab
        support_tab = QWidget()
        sup_l = QVBoxLayout(support_tab)
        sup_l.setContentsMargins(10, 10, 10, 10)
        sup_l.setSpacing(10)

        sup_bar = QHBoxLayout()
        btn_new_tkt = QPushButton("Record Technical Issue")
        set_kind(btn_new_tkt, "primary")
        btn_new_tkt.setIcon(get_icon("add", color="#ffffff", size=14))
        btn_new_tkt.clicked.connect(self._create_ticket)

        btn_upd_tkt = QPushButton("Update Status / Resolution")
        set_kind(btn_upd_tkt, "secondary")
        btn_upd_tkt.setIcon(get_icon("edit", color="#1e293b", size=14))
        btn_upd_tkt.clicked.connect(self._update_ticket)

        self.cmb_ticket_filter = QComboBox()
        self.cmb_ticket_filter.addItems(["ALL", *TICKET_STATUSES])
        self.cmb_ticket_filter.currentTextChanged.connect(self._reload_tickets)

        sup_bar.addWidget(btn_new_tkt)
        sup_bar.addWidget(btn_upd_tkt)
        sup_bar.addStretch()
        sup_bar.addWidget(QLabel("Status:"))
        sup_bar.addWidget(self.cmb_ticket_filter)
        sup_l.addLayout(sup_bar)

        self.ticket_table = DataTable(TICKET_COLS, "No technical support issues recorded yet.")
        self.ticket_table.setMinimumHeight(260)
        sup_l.addWidget(self.ticket_table, 1)

        # Maintenance & Diagnostics Tab
        diag_tab = QWidget()
        diag_l = QVBoxLayout(diag_tab)
        diag_l.setContentsMargins(10, 10, 10, 10)
        diag_l.setSpacing(10)

        diag_bar = QHBoxLayout()
        btn_run_diag = QPushButton("Run System & DB Diagnostics")
        set_kind(btn_run_diag, "navy")
        btn_run_diag.setIcon(get_icon("database", color="#ffffff", size=14))
        btn_run_diag.clicked.connect(self._run_diagnostics)

        btn_export_diag = QPushButton("Export Diagnostic Report")
        set_kind(btn_export_diag, "secondary")
        btn_export_diag.setIcon(get_icon("export", color="#1e293b", size=14))
        btn_export_diag.clicked.connect(self._export_diagnostics)

        self.lbl_diag_summary = QLabel("Run diagnostics to verify application modules, SQLite connectivity, and integrity.")
        self.lbl_diag_summary.setStyleSheet("color: #334155; font-weight: 600;")

        diag_bar.addWidget(btn_run_diag)
        diag_bar.addWidget(btn_export_diag)
        diag_bar.addStretch()
        diag_l.addLayout(diag_bar)
        diag_l.addWidget(self.lbl_diag_summary)

        self.diag_table = DataTable(DIAG_COLS, "Diagnostics not run yet.")
        self.diag_table.setMinimumHeight(250)
        diag_l.addWidget(self.diag_table, 1)
        self._last_diagnostics: dict | None = None

        self.tabs.addTab(self.security_table, get_icon("shield", color="#d97706", size=15), "Security Alerts")
        self.tabs.addTab(self.activity_table, get_icon("reports", color="#0284c7", size=15), "System Activity Logs")
        self.tabs.addTab(self.error_table, get_icon("alert", color="#dc2626", size=15), "Application Errors")
        self.tabs.addTab(self.backup_table, get_icon("snapshot", color="#059669", size=15), "Backup Status (Read-Only)")
        self.tabs.addTab(support_tab, get_icon("help", color="#0d9488", size=15), "Support Tickets")
        self.tabs.addTab(diag_tab, get_icon("settings", color="#475569", size=15), "Diagnostics && Maintenance")
        self.root.addWidget(self.tabs, 1)

        self.refresh()

    def refresh(self) -> None:
        try:
            h = self.ctx.dashboard.technical_health_stats(self.ctx.backup.backup_dir)
            activities = self.ctx.audit.recent_activities(100)
        except Exception as exc:
            handle_exception(self, exc)
            return

        self.cards["Application status"].set_value(h["app_status"])
        self.cards["Database status"].set_value(h["db_status"])
        self.cards["Last backup"].set_value(h["last_backup_time"])
        self.cards["Application errors"].set_value(h["error_count"])
        self.cards["System activity"].set_value(h["activity_count"])
        self.cards["Security alerts"].set_value(h["security_alerts"])
        self.cards["App version"].set_value(f"v{h['app_version']}")
        self.cards["Database file size"].set_value(f"{h['db_size_kb']} KB")

        security_rows = [
            a for a in activities
            if a.get("event_type") in ("AUTH_FAILED", "UNAUTHORIZED_ACCESS", "AUTH_PASSWORD_RESET", "AUTH_LOGIN")
        ]
        self.security_table.set_rows(security_rows)
        self.activity_table.set_rows(activities)
        self.error_table.set_rows(h["log_errors"])
        self.backup_table.set_rows(h["backups"])
        self._reload_tickets()

    def _reload_tickets(self) -> None:
        try:
            flt = self.cmb_ticket_filter.currentText()
            self.ticket_table.set_rows(self.ctx.support.list_tickets(flt))
        except Exception as exc:
            handle_exception(self, exc)

    def _create_ticket(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Record Technical Support Issue")
        dlg.setMinimumWidth(420)
        form = QFormLayout(dlg)
        txt_title = QLineEdit()
        txt_title.setPlaceholderText("Brief technical issue summary")
        cmb_sev = QComboBox()
        cmb_sev.addItems(TICKET_SEVERITIES)
        cmb_sev.setCurrentText("MEDIUM")
        txt_desc = QTextEdit()
        txt_desc.setPlaceholderText("Describe symptoms, error codes, or environment observations...")
        txt_desc.setMinimumHeight(90)
        form.addRow("Issue Title *:", txt_title)
        form.addRow("Severity *:", cmb_sev)
        form.addRow("Description *:", txt_desc)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        form.addRow(btns)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            tkt = self.ctx.support.create_ticket(txt_title.text(), txt_desc.toPlainText(), cmb_sev.currentText())
            show_info(self, "Ticket Recorded", f"Support ticket {tkt['ticket_code']} created.")
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def _update_ticket(self) -> None:
        row = self.ticket_table.selected_row()
        if not row:
            show_warning(self, "No Selection", "Select a support ticket first.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Update Ticket — {row['ticket_code']}")
        dlg.setMinimumWidth(420)
        form = QFormLayout(dlg)
        cmb_status = QComboBox()
        cmb_status.addItems(TICKET_STATUSES)
        cmb_status.setCurrentText(row.get("status", "OPEN"))
        txt_notes = QTextEdit(str(row.get("resolution_notes", "")))
        txt_notes.setPlaceholderText("Enter investigation steps or resolution notes...")
        txt_notes.setMinimumHeight(90)
        form.addRow("New Status *:", cmb_status)
        form.addRow("Resolution Notes:", txt_notes)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        form.addRow(btns)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.ctx.support.update_ticket_status(row["id"], cmb_status.currentText(), txt_notes.toPlainText())
            show_info(self, "Ticket Updated", f"Ticket {row['ticket_code']} updated to {cmb_status.currentText()}.")
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def _run_diagnostics(self) -> None:
        try:
            diag = self.ctx.support.run_diagnostics()
            self._last_diagnostics = diag
            self.lbl_diag_summary.setText(
                f"Status: {diag['overall_status']} | DB Connected: {'Yes' if diag['db_connected'] else 'No'} | "
                f"SQLite Integrity: {diag['integrity_status']} | FK Violations: {diag['fk_violations']} | "
                f"Python {diag['python_version']} | Checked: {diag['checked_at']}"
            )
            self.diag_table.set_rows(diag["required_files"])
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def _export_diagnostics(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Diagnostic Report",
            "libriq_diagnostics.pdf",
            "PDF Files (*.pdf);;CSV Files (*.csv)",
        )
        if not path:
            return
        try:
            out = self.ctx.support.export_diagnostic_report(path, self._last_diagnostics)
            show_info(self, "Report Exported", f"Diagnostic report saved to:\n{out}")
        except Exception as exc:
            handle_exception(self, exc)
