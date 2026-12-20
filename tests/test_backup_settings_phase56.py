"""Tests for Phase 5 & 6: Backup & Disaster Recovery, Dynamic Settings, and Reports & Exports."""
from __future__ import annotations

from pathlib import Path

import pytest

from reports.report_data import REPORT_TITLES
from ui.dialogs.backup_restore_dialog import BackupRestoreDialog
from ui.dialogs.settings_dialog import SettingsDialog
from ui.windows.reports_window import ReportsWindow


def test_backup_and_restore_lifecycle(ctx, tmp_path):
    """Verify consistent database backups, archive listing, and safe restoration."""
    dest_dir = tmp_path / "backups"
    ctx.backup.backup_dir = dest_dir

    # Add data to backup
    book = ctx.books.add_book("Site Reliability Engineering", "Betsy Beyer", "Computer Science", copies=2)

    # Create backup
    backup_path = ctx.backup.create_backup()
    assert Path(backup_path).exists()
    assert Path(backup_path).stat().st_size > 0

    # List backups
    backups = ctx.backup.list_backups()
    assert len(backups) >= 1
    assert backups[0]["filename"].startswith("library_backup_")

    # Restore backup
    ok = ctx.backup.restore_backup(backup_path)
    assert ok is True

    # Data is present after restore
    restored_book = ctx.books.get_book(book["id"])
    assert restored_book is not None
    assert restored_book["title"] == "Site Reliability Engineering"


def test_library_settings_service(ctx):
    """Verify dynamic policy settings storage, retrieval, and runtime synchronization."""
    # Default values
    assert ctx.settings_svc.get_int("LOAN_PERIOD_DAYS") == 14
    assert ctx.settings_svc.get_float("FINE_PER_DAY") == 2.0
    assert ctx.settings_svc.get_int("MAX_ACTIVE_LOANS_PER_MEMBER") == 3

    # Update settings
    ctx.settings_svc.set("LOAN_PERIOD_DAYS", "21")
    ctx.settings_svc.set("FINE_PER_DAY", "10.00")
    ctx.settings_svc.set("MAX_ACTIVE_LOANS_PER_MEMBER", "5")
    ctx.settings_svc.set("LIBRARY_NAME", "Global Knowledge Library")

    assert ctx.settings_svc.get_int("LOAN_PERIOD_DAYS") == 21
    assert ctx.settings_svc.get_float("FINE_PER_DAY") == 10.0
    assert ctx.settings_svc.get_int("MAX_ACTIVE_LOANS_PER_MEMBER") == 5
    assert ctx.settings_svc.get("LIBRARY_NAME") == "Global Knowledge Library"

    # Verify list of all settings
    all_settings = ctx.settings_svc.get_all()
    assert len(all_settings) >= 5
    keys = [s["key"] for s in all_settings]
    assert "LOAN_PERIOD_DAYS" in keys
    assert "FINE_PER_DAY" in keys

    # Reset defaults so subsequent tests have standard loan period
    ctx.settings_svc.set("LOAN_PERIOD_DAYS", "14")
    ctx.settings_svc.set("FINE_PER_DAY", "2.00")
    ctx.settings_svc.set("MAX_ACTIVE_LOANS_PER_MEMBER", "3")


def test_all_10_reports_generation(ctx):
    """Verify all configured reports compile cleanly into DataFrames."""
    assert len(REPORT_TITLES) == 12
    assert "supplies" in REPORT_TITLES
    assert "user_activity" in REPORT_TITLES

    for key, title in REPORT_TITLES.items():
        report = ctx.report_data.build(key)
        assert report.key == key
        assert report.title == title
        assert report.data is not None


def test_export_service_pdf_excel_csv(ctx, tmp_path):
    """Verify exporting reports to PDF, Excel, and CSV file formats."""
    # Export Inventory report to CSV
    csv_target = tmp_path / "inventory.csv"
    res_csv = ctx.exports.export("inventory", "csv", csv_target)
    assert res_csv.exists()
    assert res_csv.stat().st_size > 0

    # Export Inventory report to Excel
    xlsx_target = tmp_path / "inventory.xlsx"
    res_xlsx = ctx.exports.export("inventory", "excel", xlsx_target)
    assert res_xlsx.exists()
    assert res_xlsx.stat().st_size > 0

    # Export Inventory report to PDF
    pdf_target = tmp_path / "inventory.pdf"
    res_pdf = ctx.exports.export("inventory", "pdf", pdf_target)
    assert res_pdf.exists()
    assert res_pdf.stat().st_size > 0


def test_backup_restore_dialog(ctx, app, tmp_path):
    """Verify BackupRestoreDialog renders backup table and triggers backup."""
    ctx.backup.backup_dir = tmp_path / "backups"
    dlg = BackupRestoreDialog(None, ctx)
    assert dlg.windowTitle().startswith("Database Backup")
    dlg.create_backup()
    assert dlg.table.rowCount() >= 1
    dlg.close()


def test_settings_dialog(ctx, app):
    """Verify SettingsDialog loads and updates library policies."""
    dlg = SettingsDialog(None, ctx)
    dlg.spin_loan_days.setValue(28)
    dlg.spin_fine_rate.setValue(8.00)
    dlg._save_settings()

    assert ctx.settings_svc.get_int("LOAN_PERIOD_DAYS") == 28
    assert ctx.settings_svc.get_float("FINE_PER_DAY") == 8.00
    # Reset defaults
    ctx.settings_svc.set("LOAN_PERIOD_DAYS", "14")
    ctx.settings_svc.set("FINE_PER_DAY", "2.00")
    dlg.close()


def test_reports_window_ui_integration(ctx, app):
    """Verify ReportsWindow combo contains all reports and updates preview."""
    win = ReportsWindow(ctx)
    assert win.combo.count() == len(REPORT_TITLES) == 12
    win.combo.setCurrentIndex(0)
    win.refresh()
    assert win.table is not None
    win.close()
