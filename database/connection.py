"""Database engine, sessions and schema creation.

``Database`` wraps an engine + session factory. The application creates one
``Database`` for the real file; tests create one for a temporary file or memory.
"""
from __future__ import annotations

import logging
import warnings
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SAWarning
from sqlalchemy.orm import Session, sessionmaker

import models  # noqa: F401  (registers all tables)
from config import settings
from models.base import Base

logger = logging.getLogger(__name__)

# SQLite stores money as floating point; amounts are rounded to 2 decimals in code, so this notice is harmless.
warnings.filterwarnings("ignore", message=".*does \\*not\\* support Decimal.*", category=SAWarning)


class Database:
    def __init__(self, path: str | Path | None = None):
        """``path`` may be a file path, or ':memory:' for a throw-away database."""
        target = str(settings.DB_PATH if path is None else path)
        if target != ":memory:":
            Path(target).parent.mkdir(parents=True, exist_ok=True)
        url = "sqlite://" if target == ":memory:" else f"sqlite:///{target}"
        self.engine: Engine = create_engine(url)
        # SQLite does NOT enforce foreign keys unless this is switched on for each connection.
        event.listen(self.engine, "connect", self._enable_foreign_keys)
        self._factory = sessionmaker(bind=self.engine, expire_on_commit=False)

    @staticmethod
    def _enable_foreign_keys(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    def create_schema(self) -> None:
        """Create all tables if they do not exist (existing data is preserved)."""
        Base.metadata.create_all(self.engine)
        self._safe_migrate()
        logger.info("Database schema ready")

    def _safe_migrate(self) -> None:
        """Apply non-destructive schema migrations to existing databases."""
        try:
            with self.engine.connect() as conn:
                # 1. activity_logs table
                res = conn.exec_driver_sql("PRAGMA table_info(activity_logs)").fetchall()
                cols = {row[1] for row in res}
                if cols:
                    if "user_id" not in cols:
                        conn.exec_driver_sql("ALTER TABLE activity_logs ADD COLUMN user_id VARCHAR(50)")
                        conn.commit()
                        logger.info("Migrated activity_logs: added user_id column")
                    if "result" not in cols:
                        conn.exec_driver_sql("ALTER TABLE activity_logs ADD COLUMN result VARCHAR(20) DEFAULT 'SUCCESS'")
                        conn.commit()
                        logger.info("Migrated activity_logs: added result column")

                # 2. members table (user_id FK linkage, optional course_branch & semester)
                res_members = conn.exec_driver_sql("PRAGMA table_info(members)").fetchall()
                cols_members = {row[1] for row in res_members}
                if cols_members:
                    if "user_id" not in cols_members:
                        conn.exec_driver_sql("ALTER TABLE members ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE SET NULL")
                        conn.commit()
                        logger.info("Migrated members: added user_id column")
                    if "course_branch" not in cols_members:
                        conn.exec_driver_sql("ALTER TABLE members ADD COLUMN course_branch VARCHAR(80)")
                        conn.commit()
                        logger.info("Migrated members: added course_branch column")
                    if "semester" not in cols_members:
                        conn.exec_driver_sql("ALTER TABLE members ADD COLUMN semester VARCHAR(30)")
                        conn.commit()
                        logger.info("Migrated members: added semester column")

                # 3. issue_transactions table (fine_status, paid_date, librarian user tracking)
                res_txns = conn.exec_driver_sql("PRAGMA table_info(issue_transactions)").fetchall()
                cols_txns = {row[1] for row in res_txns}
                if cols_txns:
                    if "fine_status" not in cols_txns:
                        conn.exec_driver_sql("ALTER TABLE issue_transactions ADD COLUMN fine_status VARCHAR(20) DEFAULT 'UNPAID'")
                        conn.commit()
                        logger.info("Migrated issue_transactions: added fine_status column")
                    if "paid_date" not in cols_txns:
                        conn.exec_driver_sql("ALTER TABLE issue_transactions ADD COLUMN paid_date DATE")
                        conn.commit()
                        logger.info("Migrated issue_transactions: added paid_date column")
                    if "issued_by_user_id" not in cols_txns:
                        conn.exec_driver_sql(
                            "ALTER TABLE issue_transactions ADD COLUMN issued_by_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL"
                        )
                        conn.commit()
                        logger.info("Migrated issue_transactions: added issued_by_user_id column")
                    if "returned_by_user_id" not in cols_txns:
                        conn.exec_driver_sql(
                            "ALTER TABLE issue_transactions ADD COLUMN returned_by_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL"
                        )
                        conn.commit()
                        logger.info("Migrated issue_transactions: added returned_by_user_id column")
                    if "return_condition" not in cols_txns:
                        conn.exec_driver_sql(
                            "ALTER TABLE issue_transactions ADD COLUMN return_condition VARCHAR(20)"
                        )
                        conn.commit()
                        logger.info("Migrated issue_transactions: added return_condition column")

                # 4. books table (language, rack_number, book_status)
                res_books = conn.exec_driver_sql("PRAGMA table_info(books)").fetchall()
                cols_books = {row[1] for row in res_books}
                if cols_books:
                    if "language" not in cols_books:
                        conn.exec_driver_sql("ALTER TABLE books ADD COLUMN language VARCHAR(40) DEFAULT 'English'")
                        conn.commit()
                        logger.info("Migrated books: added language column")
                    if "rack_number" not in cols_books:
                        conn.exec_driver_sql("ALTER TABLE books ADD COLUMN rack_number VARCHAR(50)")
                        conn.commit()
                        logger.info("Migrated books: added rack_number column")
                    if "book_status" not in cols_books:
                        conn.exec_driver_sql("ALTER TABLE books ADD COLUMN book_status VARCHAR(20) DEFAULT 'ACTIVE'")
                        conn.commit()
                        logger.info("Migrated books: added book_status column")

                # 4. books table (shelf_location and description)
                res_books = conn.exec_driver_sql("PRAGMA table_info(books)").fetchall()
                cols_books = {row[1] for row in res_books}
                if cols_books:
                    if "shelf_location" not in cols_books:
                        conn.exec_driver_sql("ALTER TABLE books ADD COLUMN shelf_location VARCHAR(50)")
                        conn.commit()
                        logger.info("Migrated books: added shelf_location column")
                    if "description" not in cols_books:
                        conn.exec_driver_sql("ALTER TABLE books ADD COLUMN description TEXT")
                        conn.commit()
                        logger.info("Migrated books: added description column")
        except Exception:
            logger.exception("Could not run schema migration")

    @contextmanager
    def session_scope(self) -> Iterator[Session]:
        """Commit when the block succeeds, roll back everything when it raises.

        This guarantees an operation is all-or-nothing (no partial updates).
        """
        session = self._factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def dispose(self) -> None:
        self.engine.dispose()
