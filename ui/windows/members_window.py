"""Member management screen: register (with search-before-add), update, deactivate."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QFormLayout, QFrame, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QSplitter, QVBoxLayout, QWidget)

from config import settings
from services.container import AppContext
from ui.dialogs.confirm_dialog import confirm
from ui.dialogs.duplicate_dialog import ADD_ANYWAY, DuplicateDialog
from ui.dialogs.member_details_dialog import MemberDetailsDialog
from ui.dialogs.message import handle_exception, show_info, show_warning
from ui.dialogs.search_before_add_dialog import SearchBeforeAddDialog
from ui.icons import get_icon
from ui.styles import set_kind
from ui.widgets.autocomplete import AutoCompleteLineEdit
from ui.widgets.data_table import DataTable
from ui.widgets.masked_inputs import make_email_edit, make_member_code_edit, make_phone_edit
from ui.windows.base_page import BasePage
from validators.errors import DuplicateError

COLUMNS = [("member_code", "Member ID"), ("full_name", "Name"), ("email", "Email"), ("phone", "Phone"),
           ("member_type", "Type"), ("status", "Status"), ("joined_date", "Joined")]


class MembersWindow(BasePage):
    def __init__(self, ctx: AppContext):
        super().__init__(
            "Member Management",
            "Patron registry and account lifecycle. Members are deactivated (never deleted) to preserve loan audit history.",
            scrollable=False
        )
        self.ctx = ctx
        self.selected_id: int | None = None

        # ---- search & filter bar ----
        search_card = QFrame()
        search_card.setObjectName("card")
        bar = QHBoxLayout(search_card)
        bar.setContentsMargins(12, 10, 12, 10)
        bar.setSpacing(10)

        self.search_edit = AutoCompleteLineEdit(
            ctx.search.suggest_member_terms,
            placeholder="Search members by ID, name, email, or mobile..."
        )
        self.search_edit.returnPressed.connect(self.refresh)

        type_label = QLabel("Type:")
        type_label.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.type_filter = QComboBox()
        self.type_filter.addItems(["All"] + settings.MEMBER_TYPES)

        status_label = QLabel("Status:")
        status_label.setStyleSheet("color: #475569; font-size: 9pt; font-weight: 600;")
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All"] + settings.MEMBERSHIP_STATUSES)

        search_btn = QPushButton("Search")
        search_btn.setIcon(get_icon("search", color="#ffffff", size=15))
        search_btn.clicked.connect(self.refresh)

        reset_btn = QPushButton("Reset")
        set_kind(reset_btn, "secondary")
        reset_btn.setIcon(get_icon("reset", color="#1e293b", size=15))
        reset_btn.clicked.connect(self._reset_filters)

        bar.addWidget(self.search_edit, 1)
        bar.addWidget(type_label)
        bar.addWidget(self.type_filter)
        bar.addWidget(status_label)
        bar.addWidget(self.status_filter)
        bar.addWidget(search_btn)
        bar.addWidget(reset_btn)
        self.root.addWidget(search_card)

        # ---- table + form split view ----
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        table_container = QWidget()
        table_layout = QVBoxLayout(table_container)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.setSpacing(8)

        self.table = DataTable(COLUMNS, "No members match. Register a member using the form on the right.")
        self.table.selection_changed.connect(self._load_selected)
        self.table.table.doubleClicked.connect(lambda _: self.view_details())
        table_layout.addWidget(self.table, 1)

        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #475569; font-size: 9.5pt; font-weight: 500;")
        table_layout.addWidget(self.count_label)

        split.addWidget(table_container)
        split.addWidget(self._build_form())
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        self.root.addWidget(split, 1)

        self.clear_form()

    def _build_form(self) -> QWidget:
        box = QGroupBox("Member Registration && Profile")
        outer = QVBoxLayout(box)
        outer.setSpacing(12)

        hint = QLabel("Fields marked with * are required. Unique constraints protect IDs, email, and mobile.")
        hint.setStyleSheet("color: #475569; font-size: 9pt; margin-bottom: 4px;")
        outer.addWidget(hint)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setFormAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)

        self.code = make_member_code_edit()
        self.name = AutoCompleteLineEdit(self.ctx.search.suggest_member_terms, placeholder="Full legal name")
        self.email = make_email_edit()
        self.phone = make_phone_edit()
        self.member_type = QComboBox()
        self.member_type.addItems(settings.MEMBER_TYPES)
        self.status = QComboBox()
        self.status.addItems(settings.MEMBERSHIP_STATUSES)

        for label, widget in (("Member ID *", self.code), ("Full name *", self.name), ("Email *", self.email),
                              ("Phone *", self.phone), ("Member type *", self.member_type), ("Status *", self.status)):
            form.addRow(label, widget)
        outer.addLayout(form)

        # Action Buttons Layout
        btn_layout = QVBoxLayout()
        btn_layout.setSpacing(8)

        row1 = QHBoxLayout()
        row1.setSpacing(8)
        register = QPushButton("Register New Member")
        set_kind(register, "success")
        register.setIcon(get_icon("user_check", color="#ffffff", size=15))
        register.clicked.connect(self.register_member)

        update = QPushButton("Update Selected")
        set_kind(update, "navy")
        update.setIcon(get_icon("edit", color="#ffffff", size=15))
        update.clicked.connect(self.update_member)
        row1.addWidget(register)
        row1.addWidget(update)
        btn_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.btn_view_details = QPushButton("View Details")
        set_kind(self.btn_view_details, "secondary")
        self.btn_view_details.setIcon(get_icon("info", color="#1e293b", size=15))
        self.btn_view_details.clicked.connect(self.view_details)

        clear = QPushButton("Clear / Next ID")
        set_kind(clear, "secondary")
        clear.setIcon(get_icon("refresh", color="#1e293b", size=15))
        clear.clicked.connect(self.clear_form)
        row2.addWidget(self.btn_view_details)
        row2.addWidget(clear)
        btn_layout.addLayout(row2)

        row3 = QHBoxLayout()
        self.btn_toggle_status = QPushButton("Deactivate Selected")
        set_kind(self.btn_toggle_status, "danger")
        self.btn_toggle_status.setIcon(get_icon("delete", color="#ffffff", size=15))
        self.btn_toggle_status.clicked.connect(self.toggle_member_status)
        row3.addWidget(self.btn_toggle_status)
        btn_layout.addLayout(row3)

        outer.addLayout(btn_layout)
        outer.addStretch()
        return box

    def _values(self) -> dict:
        return dict(full_name=self.name.text(), email=self.email.text(), phone=self.phone.text(),
                    member_type=self.member_type.currentText(), status=self.status.currentText())

    def clear_form(self) -> None:
        self.selected_id = None
        self.code.setReadOnly(False)
        self.code.setText(self.ctx.members.next_member_code())     # suggested next free ID
        for edit in (self.name, self.email, self.phone):
            edit.clear()
        self.member_type.setCurrentIndex(0)
        self.status.setCurrentText("ACTIVE")
        self.table.table.clearSelection()

    def _load_selected(self) -> None:
        row = self.table.selected_row()
        if not row:
            return
        self.selected_id = row["id"]
        self.code.setReadOnly(True)            # the identifier never changes
        self.code.setText(row["member_code"])
        self.name.setText(row["full_name"])
        self.email.setText(row["email"])
        self.phone.setText(row["phone"])
        self.member_type.setCurrentText(row["member_type"])
        self.status.setCurrentText(row["status"])

        if row.get("status") == "ACTIVE":
            self.btn_toggle_status.setText("Deactivate Selected")
            set_kind(self.btn_toggle_status, "danger")
            self.btn_toggle_status.setIcon(get_icon("delete", color="#ffffff", size=15))
        else:
            self.btn_toggle_status.setText("Activate Selected")
            set_kind(self.btn_toggle_status, "success")
            self.btn_toggle_status.setIcon(get_icon("user_check", color="#ffffff", size=15))

    def _reset_filters(self) -> None:
        self.search_edit.clear()
        self.type_filter.setCurrentIndex(0)
        self.status_filter.setCurrentIndex(0)
        self.refresh()

    def refresh(self) -> None:
        try:
            rows = self.ctx.search.search_members(self.search_edit.text(), self.type_filter.currentText(),
                                                  self.status_filter.currentText())
        except Exception as exc:
            handle_exception(self, exc)
            return
        filtered = bool(self.search_edit.text().strip()) or self.type_filter.currentIndex() > 0 \
            or self.status_filter.currentIndex() > 0
        self.table.set_rows(rows, "No members match your search or filters." if filtered
                            else "No members are registered yet. Register the first member using the form.")
        self.count_label.setText(f"{len(rows)} member(s) shown")

    # ---- actions -----------------------------------------------------------------
    def register_member(self) -> None:
        hint = "Before registering, search by ID, email, phone or name. If the person is already a member, cancel."
        dialog = SearchBeforeAddDialog(
            self, "Search before registering a member", hint, lambda t: self.ctx.search.search_members(t),
            self.ctx.search.suggest_member_terms, COLUMNS,
            initial_text=self.email.text().strip() or self.phone.text().strip() or self.name.text().strip())
        if dialog.exec():
            self._register(confirmed=False)

    def _register(self, confirmed: bool) -> None:
        try:
            member = self.ctx.members.register_member(member_code=self.code.text(), confirmed_not_duplicate=confirmed,
                                                      **self._values())
        except DuplicateError as exc:
            if not exc.matches:
                handle_exception(self, exc)
                return
            soft = exc.field == "full_name"
            rows = [dict(m, reason=("Same name" if soft else f"Same {exc.field}")) for m in exc.matches]
            dlg = DuplicateDialog(self, "Possible duplicate member", str(exc), COLUMNS, rows, allow_override=soft)
            if dlg.exec() and dlg.choice == ADD_ANYWAY:
                self._register(confirmed=True)
            return
        except Exception as exc:
            handle_exception(self, exc)
            return
        show_info(self, "Member registered", f"{member['full_name']} registered as {member['member_code']}.")
        self.clear_form()
        self.refresh()
        self.data_changed.emit()

    def _need_selection(self) -> bool:
        if self.selected_id is None:
            show_warning(self, "No member selected", "Please select a member in the table first.")
            return False
        return True

    def update_member(self) -> None:
        if not self._need_selection() or not confirm(self, "Update member", "Save the changes to the selected member?"):
            return
        try:
            self.ctx.members.update_member(self.selected_id, **self._values())
        except Exception as exc:
            handle_exception(self, exc)
            return
        show_info(self, "Member updated", "The member record was updated.")
        self.refresh()
        self.data_changed.emit()

    def view_details(self) -> None:
        if not self._need_selection():
            return
        try:
            summary = self.ctx.members.get_member_summary(self.selected_id)
        except Exception as exc:
            handle_exception(self, exc)
            return
        dialog = MemberDetailsDialog(self, summary)
        dialog.exec()

    def toggle_member_status(self) -> None:
        if not self._need_selection():
            return
        row = self.table.selected_row()
        if not row:
            return
        if row.get("status") == "ACTIVE":
            self.deactivate_member()
        else:
            self.activate_member()

    def activate_member(self) -> None:
        if not self._need_selection():
            return
        if not confirm(self, "Activate member", f"Activate {self.name.text()}?",
                       "The member will be able to borrow books again.",
                       yes_text="Yes, activate"):
            return
        try:
            self.ctx.members.activate_member(self.selected_id)
        except Exception as exc:
            handle_exception(self, exc)
            return
        show_info(self, "Member activated", "The member is now ACTIVE.")
        self.refresh()
        self.data_changed.emit()

    def deactivate_member(self) -> None:
        if not self._need_selection():
            return
        if not confirm(self, "Deactivate member", f"Deactivate {self.name.text()}?",
                       "The member can no longer borrow books. Their history is kept.",
                       yes_text="Yes, deactivate", dangerous=True):
            return
        try:
            self.ctx.members.deactivate_member(self.selected_id)
        except Exception as exc:
            handle_exception(self, exc)
            return
        show_info(self, "Member deactivated", "The member is now INACTIVE.")
        self.refresh()
        self.data_changed.emit()
