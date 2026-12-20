"""Design system and stylesheet for LibriQ - Library Management System.

Deep Navy (#0f172a), Crisp White (#ffffff), and Teal (#0d9488) accents.
Clean, modern typography, subtle borders, soft shadows, and accessible contrast.
"""
from __future__ import annotations

APP_STYLESHEET = """
/* === Global Base & Typography === */
* {
    font-family: 'Segoe UI Variable Text', 'Segoe UI', -apple-system, BlinkMacSystemFont, 'Roboto', 'Arial', sans-serif;
    font-size: 10pt;
    color: #1e293b;
}

QMainWindow {
    background-color: #f8fafc;
}

QWidget#page {
    background-color: #f8fafc;
}

/* === Scroll Areas === */
QScrollArea#pageScroll {
    background-color: #f8fafc;
    border: none;
}

QScrollArea#pageScroll > QWidget > QWidget {
    background-color: #f8fafc;
}

/* === Sidebar Navigation === */
QListWidget#sidebar {
    background-color: #0f172a;
    color: #cbd5e1;
    border: none;
    border-right: 1px solid #1e293b;
    padding: 6px 8px;
    outline: 0;
}

QListWidget#sidebar::item {
    padding: 7px 12px;
    margin: 1px 0;
    border-radius: 6px;
    border-left: 3px solid transparent;
    font-weight: 500;
    font-size: 9.5pt;
    color: #cbd5e1;
    min-height: 22px;
}

QListWidget#sidebar::item:hover {
    background-color: #1e293b;
    color: #ffffff;
}

QListWidget#sidebar::item:selected {
    background-color: #1e293b;
    color: #ffffff;
    font-weight: 600;
    border-left: 3px solid #14b8a6;
}

/* Sleek dark scrollbar for sidebar */
QListWidget#sidebar QScrollBar:vertical {
    border: none;
    background-color: #0f172a;
    width: 6px;
    margin: 0px;
}

QListWidget#sidebar QScrollBar::handle:vertical {
    background-color: #334155;
    min-height: 20px;
    border-radius: 3px;
}

QListWidget#sidebar QScrollBar::handle:vertical:hover {
    background-color: #475569;
}

QListWidget#sidebar QScrollBar::add-line:vertical, QListWidget#sidebar QScrollBar::sub-line:vertical {
    height: 0px;
}

/* === Headings & Labels === */
QLabel#pageTitle {
    font-size: 18pt;
    font-weight: 700;
    color: #0f172a;
    letter-spacing: -0.4px;
}

QLabel#pageSubtitle {
    font-size: 10pt;
    color: #475569;
    margin-bottom: 2px;
}

QLabel#sectionTitle {
    font-size: 11pt;
    font-weight: 700;
    color: #0f172a;
}

QLabel#hint {
    color: #475569;
    font-size: 9.5pt;
}

QLabel#emptyState {
    color: #475569;
    font-size: 10.5pt;
    padding: 36px 20px;
}

/* === Cards & Panels === */
QFrame#card {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 8px;
}

QFrame#card:hover {
    border-color: #cbd5e1;
}

QLabel#cardValue {
    font-size: 22pt;
    font-weight: 700;
    color: #0f172a;
}

QLabel#cardTitle {
    color: #475569;
    font-size: 9pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

/* === Group Boxes === */
QGroupBox {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    margin-top: 14px;
    padding: 16px;
    font-weight: 600;
    font-size: 10.5pt;
    color: #0f172a;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 8px;
    color: #0f766e;
    font-weight: 600;
}

/* === Input Controls === */
QLineEdit, QComboBox, QDateEdit, QSpinBox, QTextBrowser {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 7px 10px;
    color: #0f172a;
    selection-background-color: #0d9488;
    selection-color: #ffffff;
}

QLineEdit:hover, QComboBox:hover, QDateEdit:hover, QSpinBox:hover {
    border-color: #94a3b8;
}

QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus {
    border: 2px solid #0d9488;
    background-color: #ffffff;
}

QLineEdit:disabled, QComboBox:disabled, QDateEdit:disabled, QSpinBox:disabled {
    background-color: #f1f5f9;
    color: #94a3b8;
    border-color: #e2e8f0;
}

/* Live validation states (Poka-Yoke) */
QLineEdit[state="bad"] {
    border: 2px solid #dc2626;
    background-color: #fef2f2;
}

QLineEdit[state="good"] {
    border: 2px solid #059669;
    background-color: #f0fdf4;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid #e2e8f0;
    border-top-right-radius: 6px;
    border-bottom-right-radius: 6px;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 4px;
    selection-background-color: #f0fdfa;
    selection-color: #0f766e;
}

/* === Buttons === */
QPushButton, QPushButton[kind="primary"], QPushButton#btnPrimary {
    background-color: #0d9488;
    color: #ffffff;
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: 600;
    font-size: 9.5pt;
}

QPushButton:hover, QPushButton[kind="primary"]:hover, QPushButton#btnPrimary:hover {
    background-color: #0f766e;
    color: #ffffff;
}

QPushButton:pressed, QPushButton[kind="primary"]:pressed, QPushButton#btnPrimary:pressed {
    background-color: #115e59;
    color: #ffffff;
}

QPushButton:disabled, QPushButton[kind="primary"]:disabled, QPushButton#btnPrimary:disabled {
    background-color: #cbd5e1;
    color: #64748b;
}

QPushButton[kind="secondary"] {
    background-color: #f1f5f9;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    font-weight: 600;
}

QPushButton[kind="secondary"]:hover {
    background-color: #e2e8f0;
    border-color: #94a3b8;
    color: #0f172a;
}

QPushButton[kind="secondary"]:pressed {
    background-color: #cbd5e1;
}

QPushButton[kind="navy"] {
    background-color: #1e293b;
    color: #ffffff;
}

QPushButton[kind="navy"]:hover {
    background-color: #0f172a;
}

QPushButton[kind="danger"] {
    background-color: #dc2626;
    color: #ffffff;
}

QPushButton[kind="danger"]:hover {
    background-color: #b91c1c;
}

QPushButton[kind="danger"]:pressed {
    background-color: #991b1b;
}

QPushButton[kind="success"] {
    background-color: #059669;
    color: #ffffff;
}

QPushButton[kind="success"]:hover {
    background-color: #047857;
}

QPushButton[kind="success"]:pressed {
    background-color: #065f46;
}

QPushButton[kind="link"] {
    background-color: transparent;
    color: #0d9488;
    border: none;
    padding: 2px 4px;
    font-weight: 600;
    font-size: 9pt;
}

QPushButton[kind="link"]:hover {
    color: #0f766e;
    text-decoration: underline;
    background-color: transparent;
}

QPushButton[kind="link"]:pressed {
    color: #115e59;
}

QPushButton[kind="ghost"] {
    background-color: transparent;
    color: #64748b;
    border: none;
    padding: 4px;
    border-radius: 4px;
}

QPushButton[kind="ghost"]:hover {
    background-color: #f1f5f9;
    color: #0f172a;
}

/* === Checkboxes === */
QCheckBox {
    spacing: 8px;
    font-size: 9.5pt;
    color: #475569;
}

QCheckBox::indicator {
    width: 17px;
    height: 17px;
    border: 1.5px solid #cbd5e1;
    border-radius: 4px;
    background-color: #ffffff;
}

QCheckBox::indicator:hover {
    border-color: #0d9488;
}

QCheckBox::indicator:checked {
    border-color: #0d9488;
    background-color: #0d9488;
}

/* === Authentication & Login Card === */
QWidget#loginWindow {
    background-color: #f8fafc;
}

QFrame#loginCard {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
}

QLabel#loginTitle {
    font-size: 18pt;
    font-weight: 700;
    color: #0f172a;
    letter-spacing: -0.3px;
}

QLabel#loginSubtitle {
    font-size: 10pt;
    color: #64748b;
}

QFrame#loginBanner {
    border-radius: 8px;
    padding: 8px 12px;
}

QFrame#loginBanner[severity="error"] {
    background-color: #fef2f2;
    border: 1px solid #fecaca;
}

QFrame#loginBanner[severity="info"] {
    background-color: #f0fdfa;
    border: 1px solid #99f6e4;
}

QWidget#loginBody {
    background-color: #ffffff;
    border-bottom-left-radius: 13px;
    border-bottom-right-radius: 13px;
}

QPushButton#btnSignIn {
    background-color: #0d9488;
    color: #ffffff;
    border: none;
    border-radius: 8px;
    padding: 10px 16px;
    font-weight: 600;
    font-size: 10.5pt;
}

QPushButton#btnSignIn:hover {
    background-color: #0f766e;
}

QPushButton#btnSignIn:pressed {
    background-color: #115e59;
}

QPushButton#btnSignIn:disabled {
    background-color: #cbd5e1;
    color: #64748b;
}

/* === Tables === */
QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    gridline-color: #f1f5f9;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    selection-background-color: #e0f2fe;
    selection-color: #0f172a;
    outline: 0;
}

QTableWidget::item {
    padding: 6px 10px;
    border-bottom: 1px solid #f1f5f9;
}

QTableWidget::item:selected {
    background-color: #ccfbf1;
    color: #0f172a;
}

QHeaderView::section {
    background-color: #f8fafc;
    color: #475569;
    padding: 8px 10px;
    border: none;
    border-bottom: 2px solid #e2e8f0;
    border-right: 1px solid #f1f5f9;
    font-weight: 600;
    font-size: 9pt;
    text-transform: uppercase;
    letter-spacing: 0.3px;
}

/* === Tabs === */
QTabWidget::pane {
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    background-color: #ffffff;
    top: -1px;
}

QTabBar::tab {
    padding: 8px 18px;
    background-color: #f1f5f9;
    color: #64748b;
    border: 1px solid #e2e8f0;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 4px;
    font-weight: 500;
}

QTabBar::tab:hover {
    background-color: #e2e8f0;
    color: #0f172a;
}

QTabBar::tab:selected {
    background-color: #ffffff;
    color: #0d9488;
    font-weight: 600;
    border-top: 2px solid #0d9488;
}

/* === Scrollbars === */
QScrollBar:vertical {
    border: none;
    background-color: transparent;
    width: 8px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background-color: #cbd5e1;
    min-height: 24px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background-color: #94a3b8;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    border: none;
    background-color: transparent;
    height: 8px;
    margin: 0;
}

QScrollBar::handle:horizontal {
    background-color: #cbd5e1;
    min-width: 24px;
    border-radius: 4px;
}

QScrollBar::handle:horizontal:hover {
    background-color: #94a3b8;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}

/* === Status Bar & Menu Bar === */
QStatusBar {
    background-color: #ffffff;
    border-top: 1px solid #e2e8f0;
    color: #64748b;
    font-size: 9pt;
    padding: 3px 12px;
}

QMenuBar {
    background-color: #ffffff;
    border-bottom: 1px solid #e2e8f0;
    color: #0f172a;
    padding: 2px;
}

QMenuBar::item {
    background-color: transparent;
    padding: 5px 12px;
    border-radius: 4px;
}

QMenuBar::item:selected {
    background-color: #f1f5f9;
}

QMenu {
    background-color: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 4px;
}

QMenu::item {
    padding: 6px 20px;
    border-radius: 4px;
    color: #1e293b;
}

QMenu::item:selected {
    background-color: #f0fdfa;
    color: #0f766e;
}

/* === Splitter === */
QSplitter::handle {
    background-color: #e2e8f0;
}

QSplitter::handle:horizontal {
    width: 2px;
}

QSplitter::handle:vertical {
    height: 2px;
}

/* === Tooltips === */
QToolTip {
    background-color: #0f172a;
    color: #ffffff;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 9pt;
}
"""


def set_kind(button, kind: str) -> None:
    """Give a QPushButton one of the styles: secondary, danger, success, navy."""
    button.setProperty("kind", kind)
    button.style().unpolish(button)
    button.style().polish(button)


def set_state(widget, state: str) -> None:
    """Mark an input as 'good', 'bad' or '' (neutral) for live-validation colouring."""
    widget.setProperty("state", state)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
