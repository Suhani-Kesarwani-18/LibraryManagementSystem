"""Database Backup and Restore service using SQLite Online Backup API."""
from __future__ import annotations

import logging
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from config import settings
from database.connection import Database
from services.audit_service import AuditService
from services.permissions import PERM_BACKUP_DB, PERM_RESTORE_DB, PERM_VIEW_DB_HEALTH, enforce_permission
from validators.errors import BusinessRuleError

logger = logging.getLogger(__name__)


class BackupService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit
        self.backup_dir = Path("data/backups")
        self.backup_dir.mkdir(parents=True, exist_ok=True)

    def _get_live_db_path(self) -> Path:
        raw = str(self.db.engine.url.database or settings.DB_PATH)
        return Path(raw)

    def create_backup(self, custom_dest_dir: Path | str | None = None) -> str:
        """Create a consistent, timestamped online backup of the SQLite database."""
        enforce_permission(self.audit, PERM_BACKUP_DB, "create_backup")
        dest_dir = Path(custom_dest_dir) if custom_dest_dir else self.backup_dir
        dest_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = dest_dir / f"library_backup_{timestamp}.db"
        source_path = self._get_live_db_path()

        if not source_path.exists():
            raise BusinessRuleError(f"Source database file '{source_path}' does not exist.", "DB_NOT_FOUND")

        # Use SQLite Online Backup API to ensure consistency even under active read locks
        src_conn = sqlite3.connect(str(source_path))
        try:
            # Check source integrity first
            cur = src_conn.cursor()
            cur.execute("PRAGMA integrity_check")
            status = cur.fetchone()[0]
            if status.lower() != "ok":
                raise BusinessRuleError(f"Database integrity check failed: {status}", "INTEGRITY_FAILED")

            dst_conn = sqlite3.connect(str(backup_file))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
        finally:
            src_conn.close()

        # Verify destination integrity
        v_conn = sqlite3.connect(str(backup_file))
        try:
            cur = v_conn.cursor()
            cur.execute("PRAGMA integrity_check")
            v_status = cur.fetchone()[0]
            if v_status.lower() != "ok":
                backup_file.unlink(missing_ok=True)
                raise BusinessRuleError("Created backup failed post-write integrity check.", "BACKUP_CORRUPT")
        finally:
            v_conn.close()

        with self.db.session_scope() as session:
            AuditService.add_activity(
                session,
                "BACKUP_CREATED",
                f"Full database backup created at '{backup_file.name}'",
                "Database",
                backup_file.name,
            )

        logger.info("Database backup created successfully: %s", backup_file)
        return str(backup_file)

    def restore_backup(self, backup_path: Path | str) -> bool:
        """Restore database from a backup file with automatic pre-restore safety copy."""
        enforce_permission(self.audit, PERM_RESTORE_DB, "restore_backup")
        backup = Path(backup_path)
        if not backup.exists() or not backup.is_file():
            raise BusinessRuleError(f"Backup file '{backup}' does not exist.", "FILE_NOT_FOUND")

        # Verify integrity of backup before touching live database
        conn = sqlite3.connect(str(backup))
        try:
            cur = conn.cursor()
            cur.execute("PRAGMA integrity_check")
            status = cur.fetchone()[0]
            if status.lower() != "ok":
                raise BusinessRuleError(f"Selected backup failed integrity check: {status}", "INVALID_BACKUP")
        finally:
            conn.close()

        live_db = self._get_live_db_path()

        # Step 1: Pre-restore safety backup of currently active database
        if live_db.exists():
            safety_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            safety_path = self.backup_dir / f"pre_restore_safety_{safety_ts}.db"
            shutil.copy2(live_db, safety_path)
            logger.info("Created pre-restore safety copy at %s", safety_path)

        # Step 2: Dispose current SQLAlchemy pool connections
        self.db.dispose()

        # Step 3: Atomic copy over live database
        shutil.copy2(backup, live_db)

        # Step 4: Re-initialize schema and record activity
        self.db.create_schema()
        with self.db.session_scope() as session:
            AuditService.add_activity(
                session,
                "BACKUP_RESTORED",
                f"Database successfully restored from '{backup.name}'",
                "Database",
                backup.name,
            )
        logger.info("Database restored successfully from: %s", backup)
        return True

    def list_backups(self) -> list[dict]:
        """List all available database backup files ordered newest first."""
        if not self.backup_dir.exists():
            return []

        backups = []
        for file in sorted(self.backup_dir.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True):
            stat = file.stat()
            size_kb = stat.st_size / 1024.0
            dt = datetime.fromtimestamp(stat.st_mtime).strftime("%d-%b-%Y %H:%M:%S")
            backups.append({
                "filename": file.name,
                "filepath": str(file.resolve()),
                "size_kb": f"{size_kb:.1f} KB",
                "modified": dt,
            })
        return backups

    def verify_backup(self, backup_path: str | Path) -> dict:
        """Run non-destructive SQLite integrity & FK verification on an existing backup file."""
        enforce_permission(self.audit, PERM_VIEW_DB_HEALTH, "verify_backup")
        target = Path(backup_path)
        if not target.exists():
            raise BusinessRuleError(f"Backup file '{target}' does not exist.", "BACKUP_NOT_FOUND")

        conn = sqlite3.connect(str(target))
        try:
            cur = conn.cursor()
            integrity = str(cur.execute("PRAGMA integrity_check").fetchone()[0]).upper()
            fk_violations = cur.execute("PRAGMA foreign_key_check").fetchall()
            table_count = len(
                cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            )
        except sqlite3.DatabaseError as exc:
            raise BusinessRuleError(f"Backup archive is unreadable or corrupted: {exc}", "BACKUP_CORRUPT") from exc
        finally:
            conn.close()

        ok = integrity == "OK" and len(fk_violations) == 0
        size_kb = round(target.stat().st_size / 1024.0, 1)
        with self.db.session_scope() as session:
            AuditService.add_activity(
                session,
                "BACKUP_VERIFIED",
                f"Verified backup '{target.name}': integrity={integrity}, fk_violations={len(fk_violations)}, tables={table_count}.",
                "Database",
                target.name,
            )
        return {
            "ok": ok,
            "filename": target.name,
            "filepath": str(target.resolve()),
            "size_kb": size_kb,
            "integrity": integrity,
            "fk_violations": len(fk_violations),
            "table_count": table_count,
        }


