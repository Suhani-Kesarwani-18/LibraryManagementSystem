"""Quality monitoring dashboard (the central TQM screen)."""
from __future__ import annotations

from html import escape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QTabWidget, QTextBrowser, QVBoxLayout, QWidget)

from analytics import charts
from analytics.quality_metrics import METRIC_DEFINITIONS, RULES, format_pass_rate
from services.container import AppContext
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception, show_info
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.chart_canvas import ChartCanvas
from ui.widgets.data_table import DataTable
from ui.widgets.stat_card import StatCard
from ui.windows.base_page import BasePage


class QualityWindow(BasePage):
    def __init__(self, ctx: AppContext, read_only: bool = False):
        super().__init__(
            "Data Quality Monitoring",
            "Total Quality Management (TQM) audit center. Differentiates existing database defects from blocked attempts at entry.",
            scrollable=True
        )
        self.ctx = ctx
        self.read_only = read_only
        self._report = None

        # Top Control Bar in Card Container
        bar_card = QFrame()
        bar_card.setObjectName("card")
        bar = QHBoxLayout(bar_card)
        bar.setContentsMargins(14, 10, 14, 10)
        bar.setSpacing(10)

        tqm_label = QLabel("Audit Actions:")
        tqm_label.setStyleSheet("color: #475569; font-weight: 600; font-size: 9.5pt;")
        bar.addWidget(tqm_label)

        run = QPushButton("Run Quality Check")
        set_kind(run, "navy")
        run.setIcon(get_icon("refresh", color="#ffffff", size=15))
        run.clicked.connect(self.refresh)

        snap = QPushButton("Save Snapshot (Baseline)")
        set_kind(snap, "success")
        snap.setIcon(get_icon("snapshot", color="#ffffff", size=15))
        snap.clicked.connect(self.save_snapshot)

        demo = QPushButton("Add DEMO Trend Data")
        set_kind(demo, "secondary")
        demo.setIcon(get_icon("trend", color="#1e293b", size=15))
        demo.clicked.connect(self.add_demo)

        for b in (run, snap, demo):
            bar.addWidget(b)
        if self.read_only:
            snap.setVisible(False)
            demo.setVisible(False)
        bar.addStretch()
        self.root.addWidget(bar_card)

        # 8 Quality Stat Cards Grid
        grid = QGridLayout()
        grid.setSpacing(12)
        self.cards = {name: StatCard(name) for name in (
            "Records checked", "Records passed", "Existing issues", "Pass rate",
            "Duplicates prevented", "Validation failures", "Invalid operations", "Integrity violations")}
        for i, card in enumerate(self.cards.values()):
            grid.addWidget(card, i // 4, i % 4)
        self.root.addLayout(grid)

        # Tabs for Issues, Events, Charts, and Definitions
        self.tabs = QTabWidget()

        self.issue_table = DataTable([
            ("entity_type", "Entity"),
            ("entity_ref", "Reference"),
            ("rule_code", "Rule"),
            ("message", "Problem Details")
        ], "No existing data-quality issues were found in the database. 100% compliance!")

        self.event_table = DataTable([
            ("timestamp", "Time"),
            ("event_type", "Type"),
            ("entity_type", "Entity"),
            ("field_name", "Field"),
            ("message", "Prevention Message")
        ], "No prevented attempts have been recorded yet.")

        # Charts Tab with Card Frames
        self.chart_issues, self.chart_prevented, self.chart_trend = ChartCanvas(), ChartCanvas(), ChartCanvas()
        charts_page = QWidget()
        charts_layout = QVBoxLayout(charts_page)
        charts_layout.setContentsMargins(12, 12, 12, 12)
        charts_layout.setSpacing(12)

        row = QHBoxLayout()
        row.setSpacing(12)

        c1_frame = QFrame()
        c1_frame.setObjectName("card")
        c1_layout = QVBoxLayout(c1_frame)
        c1_layout.addWidget(self.chart_issues)
        row.addWidget(c1_frame)

        c2_frame = QFrame()
        c2_frame.setObjectName("card")
        c2_layout = QVBoxLayout(c2_frame)
        c2_layout.addWidget(self.chart_prevented)
        row.addWidget(c2_frame)

        charts_layout.addLayout(row)

        c3_frame = QFrame()
        c3_frame.setObjectName("card")
        c3_layout = QVBoxLayout(c3_frame)
        c3_layout.addWidget(self.chart_trend)
        charts_layout.addWidget(c3_frame)

        definitions = QTextBrowser()
        definitions.setHtml(self._definitions_html())

        self.audit_log_table = DataTable([
            ("id", "Activity ID"),
            ("username", "User"),
            ("role", "Stakeholder Role"),
            ("event_type", "Action Performed"),
            ("entity_ref", "Record Affected"),
            ("result", "Result"),
            ("created_at", "Date & Time"),
        ], "No audit log entries recorded.")

        self.pdca_browser = QTextBrowser()

        self.tabs.addTab(self.issue_table, get_icon("alert", color="#dc2626", size=15), "Existing Issues (In DB)")
        self.tabs.addTab(self.event_table, get_icon("quality", color="#0d9488", size=15), "Prevented Attempts (Poka-Yoke)")
        self.tabs.addTab(charts_page, get_icon("reports", color="#0284c7", size=15), "Charts && Improvement Trend")
        self.tabs.addTab(self.audit_log_table, get_icon("shield", color="#1d4ed8", size=15), "Audit Logs (Read-Only)")
        self.tabs.addTab(self.pdca_browser, get_icon("trend", color="#059669", size=15), "PDCA Improvement Cycle")
        self.tabs.addTab(definitions, get_icon("help", color="#64748b", size=15), "Metric Definitions && Rules")
        self.root.addWidget(self.tabs, 1)

    @staticmethod
    def _definitions_html() -> str:
        metrics = "".join(f"<li style='margin-bottom: 8px;'><b style='color: #0f766e;'>{escape(n)}</b>: "
                          f"<span style='color: #334155;'>{escape(d)}</span></li>" for n, d in METRIC_DEFINITIONS)
        rules = "".join(f"<li style='margin-bottom: 8px;'><code style='background-color: #f1f5f9; padding: 2px 6px; "
                        f"border-radius: 4px; color: #0f172a; font-weight: bold;'>{escape(c)}</code>: "
                        f"<span style='color: #334155;'>{escape(d)}</span></li>" for c, d in RULES.items())
        return f"""
        <div style="font-family: 'Segoe UI', Arial, sans-serif; padding: 16px; line-height: 1.6;">
            <h3 style="color: #0f172a; border-bottom: 2px solid #e2e8f0; padding-bottom: 6px; margin-top: 0;">
                Quality Metric Definitions
            </h3>
            <ul style="padding-left: 20px;">{metrics}</ul>
            <h3 style="color: #0f172a; border-bottom: 2px solid #e2e8f0; padding-bottom: 6px; margin-top: 24px;">
                Poka-Yoke Rules Applied to Every Record
            </h3>
            <ul style="padding-left: 20px;">{rules}</ul>
        </div>
        """

    def refresh(self) -> None:
        try:
            report = self.ctx.quality.run_checks()
            prevented = self.ctx.quality.prevented_summary()
            history = self.ctx.quality.snapshot_history()
            events = self.ctx.audit.recent_quality_events(200)
        except Exception as exc:
            handle_exception(self, exc)
            return
        self._report = report
        c = self.cards
        c["Records checked"].set_value(report.total_checked)
        c["Records passed"].set_value(report.records_passed)
        c["Existing issues"].set_value(report.records_with_issues)
        c["Pass rate"].set_value(format_pass_rate(report.pass_rate))
        c["Duplicates prevented"].set_value(prevented["duplicates_prevented"])
        c["Validation failures"].set_value(prevented["validation_failures"])
        c["Invalid operations"].set_value(prevented["invalid_operations"])
        c["Integrity violations"].set_value(prevented["integrity_violations"])
        self.issue_table.set_rows([vars(i) for i in report.issues])
        self.event_table.set_rows(events)
        self.audit_log_table.set_rows(self.ctx.quality.audit_logs_with_roles(250))
        self.pdca_browser.setHtml(self._pdca_html(report, prevented, history))
        self.chart_issues.show_figure(charts.issues_by_type_bar(report.issues_by_type))
        self.chart_prevented.show_figure(charts.prevented_bar(prevented["by_type"]))
        self.chart_trend.show_figure(charts.quality_trend_line(history))

    @staticmethod
    def _pdca_html(report, prevented: dict, history: list[dict]) -> str:
        top_issue = next(iter(report.issues_by_type.items()), ("None", 0))
        latest_snap = history[-1]["pass_rate"] if history else report.pass_rate
        return f"""
        <div style="font-family: 'Segoe UI', Arial, sans-serif; color: #1e293b; padding: 14px; line-height: 1.55;">
          <h2 style="color:#0f172a; margin-top:0;">Deming PDCA Quality Improvement Cycle (Read-Only Audit)</h2>
          <p><b>Plan:</b> Audit {report.total_checked} library records against {len(RULES)} source-validation rules. Highest defect category: <b>{escape(str(top_issue[0]))}</b> ({top_issue[1]} record(s)).</p>
          <p><b>Do:</b> Enforce Poka-Yoke source guards via Catalog Manager &amp; Admin workflows — blocked <b>{prevented['total']}</b> invalid entry attempt(s) ({prevented['duplicates_prevented']} duplicates, {prevented['validation_failures']} validation errors, {prevented['invalid_operations']} invalid operations).</p>
          <p><b>Check:</b> Measured pass rate is <b>{format_pass_rate(report.pass_rate)}</b> ({report.records_passed}/{report.total_checked} clean); latest recorded baseline pass rate: <b>{format_pass_rate(latest_snap)}</b> ({len(history)} snapshot(s)).</p>
          <p><b>Act:</b> Route unresolved defects ({report.records_with_issues} record(s)) to Catalog Manager / Admin for verified correction and capture a new baseline snapshot to standardize gains.</p>
        </div>
        """

    def save_snapshot(self) -> None:
        if self._report is None:
            self.refresh()
        if not confirm(self, "Save snapshot", "Save the current quality measurement as a snapshot?",
                       "Snapshots form the baseline and the trend line used to show improvement over time."):
            return
        try:
            self.ctx.quality.save_snapshot(self._report)
        except Exception as exc:
            handle_exception(self, exc)
            return
        show_info(self, "Snapshot saved", "The measurement was saved. Save snapshots regularly to see the trend.")
        self.refresh()
        self.data_changed.emit()

    def add_demo(self) -> None:
        if not confirm(self, "Add demonstration data",
                       "Add 4 SAMPLE snapshots so the trend chart can be demonstrated?",
                       "They are labelled DEMO and are not real measurements."):
            return
        try:
            self.ctx.quality.add_demo_history()
        except Exception as exc:
            handle_exception(self, exc)
            return
        self.refresh()
