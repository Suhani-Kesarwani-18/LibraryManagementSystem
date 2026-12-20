"""About dialog."""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

from config import settings


def show_about(parent) -> None:
    html = f"""
    <div style="font-family: 'Segoe UI', Arial, sans-serif; line-height: 1.5; color: #1e293b;">
        <h2 style="color: #0f172a; margin-top: 0; margin-bottom: 4px;">{settings.APP_NAME}</h2>
        <p style="color: #0d9488; font-weight: 600; font-size: 10pt; margin-top: 0;">Version {settings.APP_VERSION} (TQM Edition)</p>
        <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 12px 0;">
        <p>A desktop management system engineered for <b>Total Quality Management (TQM)</b>.</p>
        <p style="background-color: #f0fdfa; border-left: 3px solid #0d9488; padding: 6px 10px; color: #0f766e; font-weight: 500;">
            <b>Primary Quality Objective:</b><br>
            Data Accuracy and Defect Prevention at the Source (Poka-Yoke).
        </p>
        <p style="font-size: 9pt; color: #64748b;">
            <b>Quality Mechanisms:</b> Input masks, controlled vocabularies, auto-complete, default-safe confirmations,
            search-before-add, dual-layer duplicate prevention, and automated trend snapshots.
        </p>
        <p style="font-size: 8.5pt; color: #94a3b8; margin-bottom: 0;">
            Python 3 • PySide6 (Qt) • SQLite • SQLAlchemy 2.0 • Pandas • Matplotlib • ReportLab • OpenPyXL
        </p>
    </div>
    """
    QMessageBox.about(parent, f"About {settings.APP_NAME}", html)
