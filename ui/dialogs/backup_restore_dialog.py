"""Database Backup and Restore Dialog for Administrator management."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from services.container import AppContext
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon, get_pixmap
from ui.styles import set_kind


class BackupRestoreDialog(QDialog):
    """Admin dialog for database backup snapshots and disaster recovery restoration."""

    def __init__(self, parent: QWidget | None, ctx: AppContext):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Database Backup & Disaster Recovery • LibriQ")
        self.resize(650, 480)
        self.setMinimumSize(520, 380)

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        # Header Banner
        header = QFrame()
        header.setStyleSheet("background-color: #0f172a; border-radius: 8px; padding: 12px 16px;")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(0, 0, 0, 0)
        h_layout.setSpacing(12)

        icon_lbl = QLabel()
        icon_lbl.setPixmap(get_pixmap("quality", color="#14b8a6", size=32))
        h_layout.addWidget(icon_lbl)

        t_col = QVBoxLayout()
        t_col.setSpacing(2)
        h_title = QLabel("Database Backup & Recovery")
        h_title.setStyleSheet("color: #ffffff; font-size: 11pt; font-weight: 700;")
        h_sub = QLabel("Create safe, point-in-time SQLite snapshots or restore from an archive")
        h_sub.setStyleSheet("color: #94a3b8; font-size: 8.5pt;")
        t_col.addWidget(h_title)
        t_col.addWidget(h_sub)
        h_layout.addLayout(t_col, 1)

        layout.addWidget(header)

        # Action Buttons
        btn_bar = QHBoxLayout()
        btn_bar.setSpacing(10)

        self.btn_backup = QPushButton("Create Instant Backup")
        set_kind(self.btn_backup, "primary")
        self.btn_backup.setIcon(get_icon("check", color="#ffffff", size=15))
        self.btn_backup.clicked.connect(self.create_backup)
        btn_bar.addWidget(self.btn_backup)

        self.btn_restore = QPushButton("Restore Selected Backup")
        set_kind(self.btn_restore, "danger")
        self.btn_restore.setIcon(get_icon("refresh", color="#ffffff", size=15))
        self.btn_restore.clicked.connect(self.restore_selected)
        btn_bar.addWidget(self.btn_restore)

        btn_browse_restore = QPushButton("Choose File to Restore...")
        set_kind(btn_browse_restore, "secondary")
        btn_browse_restore.setIcon(get_icon("search", color="#1e293b", size=15))
        btn_browse_restore.clicked.connect(self.browse_restore)
        btn_bar.addWidget(btn_browse_restore)

        btn_bar.addStretch()
        layout.addLayout(btn_bar)

        # Backups List Table
        lbl_list = QLabel("Available Backups Archive")
        lbl_list.setStyleSheet("font-weight: 700; color: #0f172a; font-size: 9.5pt;")
        layout.addWidget(lbl_list)

        self.table = QTableWidget()
        headers = ["Backup File", "Size", "Created Date & Time"]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        hv = self.table.horizontalHeader()
        hv.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hv.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hv.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.table, 1)

        # Footer
        footer = QHBoxLayout()
        footer.addStretch()
        btn_close = QPushButton("Close")
        set_kind(btn_close, "secondary")
        btn_close.clicked.connect(self.accept)
        footer.addWidget(btn_close)
        layout.addLayout(footer)

    def refresh(self) -> None:
        backups = self.ctx.backup.list_backups()
        self.backups_data = backups
        self.table.setRowCount(len(backups))
        for row, b in enumerate(backups):
            self.table.setItem(row, 0, QTableWidgetItem(b["filename"]))
            self.table.setItem(row, 1, QTableWidgetItem(b["size_kb"]))
            self.table.setItem(row, 2, QTableWidgetItem(b["modified"]))

    def create_backup(self) -> None:
        try:
            path = self.ctx.backup.create_backup()
            show_info(self, "Backup Succeeded", f"Database backup created successfully:\n{path}")
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def restore_selected(self) -> None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self.backups_data):
            show_warning(self, "No Selection", "Please select a backup file from the list to restore.")
            return

        b = self.backups_data[row]
        if not confirm(self, "Confirm Database Restoration",
                       f"Are you sure you want to restore from '{b['filename']}'?",
                       "A safety copy of the current database will be saved before restoring.",
                       yes_text="Yes, Restore", dangerous=True):
            return

        try:
            self.ctx.backup.restore_backup(b["filepath"])
            show_info(self, "Database Restored", f"Database successfully restored from:\n{b['filename']}")
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def browse_restore(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select SQLite Database to Restore", "", "SQLite Database (*.db);;All Files (*)"
        )
        if not file_path:
            return

        if not confirm(self, "Confirm Database Restoration",
                       f"Restore database from selected file?\n{file_path}",
                       "A safety copy of current records will be created before restoring.",
                       yes_text="Yes, Restore", dangerous=True):
            return

        try:
            self.ctx.backup.restore_backup(file_path)
            show_info(self, "Database Restored", "Database restored successfully from chosen file.")
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

