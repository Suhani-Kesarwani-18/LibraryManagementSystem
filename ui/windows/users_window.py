"""Administrator User & Role Management screen (RBAC account control)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from config import settings
from services.container import AppContext
from services.permissions import normalize_role
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.data_table import DataTable
from ui.windows.base_page import BasePage

COLUMNS = [
    ("id", "ID"),
    ("username", "Username"),
    ("full_name", "Full Name"),
    ("email", "Email"),
    ("role", "Assigned Role"),
    ("member_code", "Member ID"),
    ("status", "Status"),
    ("last_login", "Last Login"),
]


class UsersWindow(BasePage):
    """Manage authorized stakeholder user accounts and RBAC role assignments."""

    def __init__(self, ctx: AppContext):
        super().__init__(
            "User and Role Management",
            "Create authorized stakeholder accounts, assign RBAC roles, and control account activation.",
            scrollable=False,
        )
        self.ctx = ctx

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        # Left pane: Users table + quick role/status controls
        left = QWidget()
        l_layout = QVBoxLayout(left)
        l_layout.setContentsMargins(0, 0, 0, 0)
        l_layout.setSpacing(8)

        action_bar = QFrame()
        action_bar.setObjectName("card")
        ab_layout = QHBoxLayout(action_bar)
        ab_layout.setContentsMargins(12, 8, 12, 8)
        ab_layout.setSpacing(8)

        btn_role = QPushButton("Change Role")
        set_kind(btn_role, "secondary")
        btn_role.setIcon(get_icon("edit", color="#1e293b", size=14))
        btn_role.clicked.connect(self._change_role)

        btn_edit = QPushButton("Edit User")
        set_kind(btn_edit, "secondary")
        btn_edit.setIcon(get_icon("edit", color="#1e293b", size=14))
        btn_edit.clicked.connect(self._edit_user)

        btn_toggle = QPushButton("Activate / Deactivate")
        set_kind(btn_toggle, "secondary")
        btn_toggle.setIcon(get_icon("user_check", color="#1e293b", size=14))
        btn_toggle.clicked.connect(self._toggle_active)

        btn_delegate = QPushButton("Delegate Issue/Return")
        set_kind(btn_delegate, "secondary")
        btn_delegate.setIcon(get_icon("circulation", color="#1e293b", size=14))
        btn_delegate.setToolTip("Explicitly assign or revoke Librarian Book Issue/Return permission")
        btn_delegate.clicked.connect(self._toggle_circulation_delegation)

        btn_refresh = QPushButton("Refresh")
        set_kind(btn_refresh, "secondary")
        btn_refresh.setIcon(get_icon("refresh", color="#1e293b", size=14))
        btn_refresh.clicked.connect(self.refresh)

        ab_layout.addWidget(btn_role)
        ab_layout.addWidget(btn_edit)
        ab_layout.addWidget(btn_toggle)
        ab_layout.addWidget(btn_delegate)
        ab_layout.addStretch()
        ab_layout.addWidget(btn_refresh)
        l_layout.addWidget(action_bar)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Search users by username, full name, email, or role...")
        self.txt_search.textChanged.connect(self._apply_filter)
        search_row.addWidget(self.txt_search, 1)
        l_layout.addLayout(search_row)

        self._all_users: list[dict] = []
        self.table = DataTable(COLUMNS, "No user accounts found.")
        l_layout.addWidget(self.table, 1)

        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 500;")
        l_layout.addWidget(self.count_label)

        # Right pane: Provision new authorized account
        box = QGroupBox("Create Authorized Account")
        outer = QVBoxLayout(box)
        outer.setSpacing(10)

        hint = QLabel("Assign an explicit RBAC role. Passwords are stored using scrypt hashing.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #475569; font-size: 8.5pt;")
        outer.addWidget(hint)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setSpacing(8)

        self.txt_name = QLineEdit()
        self.txt_name.setPlaceholderText("Full legal name")
        self.txt_user = QLineEdit()
        self.txt_user.setPlaceholderText("Unique login username")
        self.txt_email = QLineEdit()
        self.txt_email.setPlaceholderText("user@libriq.local")
        self.txt_pw = QLineEdit()
        self.txt_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.txt_pw.setPlaceholderText("Minimum 6 characters")
        self.cmb_role = QComboBox()
        self.cmb_role.addItems(settings.USER_ROLES)

        form.addRow("Full Name *:", self.txt_name)
        form.addRow("Username *:", self.txt_user)
        form.addRow("Email *:", self.txt_email)
        form.addRow("Password *:", self.txt_pw)
        form.addRow("RBAC Role *:", self.cmb_role)
        outer.addLayout(form)

        btn_create = QPushButton("Create User Account")
        set_kind(btn_create, "primary")
        btn_create.setIcon(get_icon("add", color="#ffffff", size=14))
        btn_create.clicked.connect(self._create_user)
        outer.addWidget(btn_create)
        outer.addStretch()

        split.addWidget(left)
        split.addWidget(box)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        self.root.addWidget(split, 1)

        self.refresh()

    def refresh(self) -> None:
        try:
            rows = self.ctx.auth.list_users_safe()
            self._all_users = rows
            self._apply_filter()
            explicit_uid = self.ctx.auth.get_explicit_circulation_user_id()
            delegate_name = next((r["username"] for r in rows if r["id"] == explicit_uid), None)
            cat_mgrs = [r["username"] for r in rows if normalize_role(r["role"]) == "Catalog Manager" and r["is_active"]]
            cm_label = ", ".join(cat_mgrs) if cat_mgrs else "None"
            extra = f" | Explicit Issue/Return Delegate: {delegate_name}" if delegate_name else ""
            self.count_label.setText(
                f"{len(rows)} registered user account(s) | Circulation Authority (Catalog Manager): {cm_label}{extra}"
            )
        except Exception as exc:
            handle_exception(self, exc)

    def _apply_filter(self) -> None:
        q = self.txt_search.text().strip().lower()
        if not q:
            self.table.set_rows(self._all_users)
            return
        filtered = [
            r for r in self._all_users
            if q in str(r.get("username", "")).lower()
            or q in str(r.get("full_name", "")).lower()
            or q in str(r.get("email", "")).lower()
            or q in str(r.get("role", "")).lower()
        ]
        self.table.set_rows(filtered)

    def _edit_user(self) -> None:
        row = self.table.selected_row()
        if not row:
            show_warning(self, "No Selection", "Select a user account first.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Edit User Details — {row['username']}")
        dlg.setMinimumWidth(380)
        form = QFormLayout(dlg)
        txt_full = QLineEdit(str(row.get("full_name", "")))
        txt_mail = QLineEdit(str(row.get("email", "")))
        form.addRow("Full Name *:", txt_full)
        form.addRow("Email *:", txt_mail)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        form.addRow(btns)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.ctx.auth.update_user_details(row["id"], txt_full.text().strip(), txt_mail.text().strip())
            show_info(self, "User Updated", f"Updated details for '{row['username']}'.")
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def _toggle_circulation_delegation(self) -> None:
        explicit_uid = self.ctx.auth.get_explicit_circulation_user_id()
        row = self.table.selected_row()
        if explicit_uid is not None and (not row or row["id"] == explicit_uid):
            if confirm(
                self,
                "Revoke Explicit Issue/Return Permission",
                "Revoke explicit Book Issue/Return delegation so only the single authorized Librarian holds it?",
            ):
                try:
                    self.ctx.auth.revoke_librarian_permission()
                    show_info(self, "Permission Revoked", "Explicit Book Issue/Return delegation has been revoked.")
                    self.refresh()
                except Exception as exc:
                    handle_exception(self, exc)
            return
        if not row:
            show_warning(self, "No Selection", "Select a user account to assign explicit Issue/Return permission.")
            return
        if confirm(
            self,
            "Assign Issue/Return Permission",
            f"Explicitly grant Book Issue & Return permission to '{row['username']}' ({row['role']})?",
            "Note: By default only the single active Librarian can issue or return books.",
        ):
            try:
                self.ctx.auth.grant_librarian_permission(row["id"])
                show_info(
                    self,
                    "Permission Granted",
                    f"User '{row['username']}' is now explicitly authorized for Book Issue & Return "
                    "(takes full UI effect on next sign-in).",
                )
                self.refresh()
            except Exception as exc:
                handle_exception(self, exc)

    def _create_user(self) -> None:
        name = self.txt_name.text().strip()
        uname = self.txt_user.text().strip()
        email = self.txt_email.text().strip()
        pw = self.txt_pw.text()
        role = self.cmb_role.currentText()
        if not (name and uname and email and pw):
            show_warning(self, "Validation Error", "All fields marked with * are required.")
            return
        if len(pw) < 6:
            show_warning(self, "Validation Error", "Password must be at least 6 characters.")
            return
        try:
            self.ctx.auth.create_user(uname, pw, email, name, role=role)
            show_info(self, "Account Created", f"User '{uname}' created with role '{role}'.")
            self.txt_name.clear()
            self.txt_user.clear()
            self.txt_email.clear()
            self.txt_pw.clear()
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def _change_role(self) -> None:
        row = self.table.selected_row()
        if not row:
            show_warning(self, "No Selection", "Select a user account first.")
            return
        cur_role = row.get("role", "Student")
        norm_cur = normalize_role(cur_role)
        official_norms = [normalize_role(r) for r in settings.USER_ROLES]
        idx = official_norms.index(norm_cur) if norm_cur in official_norms else 0
        new_role, ok = QInputDialog.getItem(
            self, "Assign Role",
            f"Select RBAC role for '{row['username']}':",
            settings.USER_ROLES, idx, False,
        )
        if not ok or normalize_role(new_role) == norm_cur:
            return
        try:
            self.ctx.auth.update_user_role(row["id"], new_role)
            show_info(self, "Role Updated", f"'{row['username']}' assigned role '{new_role}'.")
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)

    def _toggle_active(self) -> None:
        row = self.table.selected_row()
        if not row:
            show_warning(self, "No Selection", "Select a user account first.")
            return
        currently_active = row.get("is_active", True)
        action = "Deactivate" if currently_active else "Activate"
        if not confirm(self, f"{action} User", f"{action} login access for '{row['username']}'?"):
            return
        try:
            self.ctx.auth.set_user_active(row["id"], not currently_active)
            show_info(self, "Status Updated", f"Account '{row['username']}' is now {'ACTIVE' if not currently_active else 'INACTIVE'}.")
            self.refresh()
        except Exception as exc:
            handle_exception(self, exc)
