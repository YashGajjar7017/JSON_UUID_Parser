"""Modern stylesheet, color themes, and typography for JSON Config Doctor."""

from __future__ import annotations

# Dark Palette (Developer-Tool Dark Slate / Catppuccin Macchiato)
COLOR_BG_DARK = "#11111B"       # Deep dark sidebar / background
COLOR_BG_BASE = "#181825"       # Central main workspace background
COLOR_SURFACE = "#1E1E2E"       # Cards, containers, panels
COLOR_OVERLAY = "#313244"       # Input borders, dividers, subtle hover
COLOR_TEXT_PRIMARY = "#CDD6F4"  # Main high-contrast text
COLOR_TEXT_MUTED = "#A6ADC8"    # Secondary subtle text
COLOR_ACCENT = "#89B4FA"        # Developer electric blue accent
COLOR_ACCENT_HOVER = "#B4BEFE"  # Accent hover
COLOR_SUCCESS = "#A6E3A1"       # Clean emerald green
COLOR_SUCCESS_HOVER = "#94E2D5"
COLOR_WARNING = "#F9E2AF"       # Warm yellow
COLOR_ERROR = "#F38BA8"         # Crimson red
COLOR_ERROR_HOVER = "#EBA0AC"

DARK_THEME_QSS = f"""
/* Global Reset and Defaults */
QWidget {{
    background-color: {COLOR_BG_BASE};
    color: {COLOR_TEXT_PRIMARY};
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    font-size: 13px;
    selection-background-color: {COLOR_ACCENT};
    selection-color: {COLOR_BG_DARK};
}}

/* Main Window */
QMainWindow {{
    background-color: {COLOR_BG_BASE};
}}

/* Sidebar Navigation Frame */
QFrame#SidebarFrame {{
    background-color: {COLOR_BG_DARK};
    border-right: 1px solid {COLOR_OVERLAY};
}}

QLabel#SidebarTitle {{
    color: {COLOR_TEXT_PRIMARY};
    font-size: 16px;
    font-weight: bold;
    padding: 16px 12px 2px 12px;
}}

QLabel#SidebarSubtitle {{
    color: {COLOR_TEXT_MUTED};
    font-size: 11px;
    padding: 0 12px 16px 12px;
}}

/* Sidebar Nav Buttons */
QPushButton.NavButton {{
    background-color: transparent;
    color: {COLOR_TEXT_MUTED};
    border: none;
    border-radius: 6px;
    padding: 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
    margin: 2px 8px;
}}

QPushButton.NavButton:hover {{
    background-color: {COLOR_SURFACE};
    color: {COLOR_TEXT_PRIMARY};
}}

QPushButton.NavButton:checked, QPushButton.NavButton[active="true"] {{
    background-color: {COLOR_OVERLAY};
    color: {COLOR_ACCENT};
    font-weight: bold;
    border-left: 3px solid {COLOR_ACCENT};
}}

/* Primary Action Buttons */
QPushButton.PrimaryButton {{
    background-color: {COLOR_ACCENT};
    color: {COLOR_BG_DARK};
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: bold;
    font-size: 13px;
}}

QPushButton.PrimaryButton:hover {{
    background-color: {COLOR_ACCENT_HOVER};
}}

QPushButton.PrimaryButton:pressed {{
    background-color: #74C7EC;
}}

QPushButton.PrimaryButton:disabled {{
    background-color: #45475A;
    color: #6C7086;
}}

/* Secondary Action Buttons */
QPushButton.SecondaryButton {{
    background-color: {COLOR_SURFACE};
    color: {COLOR_TEXT_PRIMARY};
    border: 1px solid {COLOR_OVERLAY};
    border-radius: 6px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 500;
}}

QPushButton.SecondaryButton:hover {{
    background-color: {COLOR_OVERLAY};
    border-color: #45475A;
}}

QPushButton.SecondaryButton:disabled {{
    background-color: #181825;
    color: #585B70;
    border-color: #313244;
}}

/* Success Action Buttons */
QPushButton.SuccessButton {{
    background-color: {COLOR_SUCCESS};
    color: {COLOR_BG_DARK};
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: bold;
    font-size: 13px;
}}

QPushButton.SuccessButton:hover {{
    background-color: {COLOR_SUCCESS_HOVER};
}}

/* Danger Action Buttons */
QPushButton.DangerButton {{
    background-color: {COLOR_ERROR};
    color: {COLOR_BG_DARK};
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: bold;
    font-size: 13px;
}}

QPushButton.DangerButton:hover {{
    background-color: {COLOR_ERROR_HOVER};
}}

/* Stat Cards & Panels */
QFrame.StatCard, QFrame.CardPanel {{
    background-color: {COLOR_SURFACE};
    border: 1px solid {COLOR_OVERLAY};
    border-radius: 8px;
    padding: 16px;
}}

QLabel.StatCardValue {{
    font-size: 26px;
    font-weight: bold;
    color: {COLOR_ACCENT};
}}

QLabel.StatCardLabel {{
    font-size: 11px;
    color: {COLOR_TEXT_MUTED};
    text-transform: uppercase;
    font-weight: 600;
    letter-spacing: 0.5px;
}}

/* Page Headers */
QLabel.PageTitle {{
    font-size: 22px;
    font-weight: bold;
    color: {COLOR_TEXT_PRIMARY};
    margin-bottom: 2px;
}}

QLabel.PageSubtitle {{
    font-size: 13px;
    color: {COLOR_TEXT_MUTED};
    margin-bottom: 12px;
}}

/* Drop Zones & File Selectors */
QFrame.DropZone {{
    background-color: {COLOR_SURFACE};
    border: 2px dashed {COLOR_OVERLAY};
    border-radius: 8px;
    padding: 20px;
}}

QFrame.DropZone:hover {{
    border-color: {COLOR_ACCENT};
    background-color: #24253a;
}}

/* Input Fields and Selectors */
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox {{
    background-color: {COLOR_SURFACE};
    color: {COLOR_TEXT_PRIMARY};
    border: 1px solid {COLOR_OVERLAY};
    border-radius: 6px;
    padding: 8px 10px;
}}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus {{
    border: 1px solid {COLOR_ACCENT};
}}

QComboBox {{
    background-color: {COLOR_SURFACE};
    color: {COLOR_TEXT_PRIMARY};
    border: 1px solid {COLOR_OVERLAY};
    border-radius: 6px;
    padding: 6px 12px;
    min-height: 24px;
}}

QComboBox:hover {{
    border-color: #45475A;
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

QComboBox QAbstractItemView {{
    background-color: {COLOR_SURFACE};
    color: {COLOR_TEXT_PRIMARY};
    border: 1px solid {COLOR_OVERLAY};
    selection-background-color: {COLOR_OVERLAY};
    selection-color: {COLOR_ACCENT};
    padding: 4px;
}}

/* Tables and Tree Views */
QTableWidget, QTableView {{
    background-color: {COLOR_SURFACE};
    color: {COLOR_TEXT_PRIMARY};
    gridline-color: {COLOR_OVERLAY};
    border: 1px solid {COLOR_OVERLAY};
    border-radius: 6px;
    alternate-background-color: #1a1a28;
}}

QTableWidget::item {{
    padding: 6px 8px;
}}

QTableWidget::item:selected {{
    background-color: #313244;
    color: #CDD6F4;
}}

QHeaderView::section {{
    background-color: {COLOR_BG_DARK};
    color: {COLOR_TEXT_MUTED};
    padding: 8px 10px;
    border: none;
    border-right: 1px solid {COLOR_OVERLAY};
    border-bottom: 1px solid {COLOR_OVERLAY};
    font-weight: 600;
    font-size: 11px;
    text-transform: uppercase;
}}

/* Status Bar */
QStatusBar {{
    background-color: {COLOR_BG_DARK};
    color: {COLOR_TEXT_MUTED};
    border-top: 1px solid {COLOR_OVERLAY};
    padding: 4px 8px;
    font-size: 12px;
}}

/* Scrollbars */
QScrollBar:vertical {{
    background: {COLOR_BG_BASE};
    width: 10px;
    margin: 0;
}}

QScrollBar::handle:vertical {{
    background: {COLOR_OVERLAY};
    border-radius: 5px;
    min-height: 20px;
}}

QScrollBar::handle:vertical:hover {{
    background: #45475A;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QScrollBar:horizontal {{
    background: {COLOR_BG_BASE};
    height: 10px;
    margin: 0;
}}

QScrollBar::handle:horizontal {{
    background: {COLOR_OVERLAY};
    border-radius: 5px;
    min-width: 20px;
}}

QScrollBar::handle:horizontal:hover {{
    background: #45475A;
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}
"""

LIGHT_THEME_QSS = """
/* Clean Light Theme for High-Contrast Daytime Usage */
QWidget {
    background-color: #F8F9FA;
    color: #212529;
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    font-size: 13px;
    selection-background-color: #0D6EFD;
    selection-color: #FFFFFF;
}

QMainWindow {
    background-color: #F8F9FA;
}

QFrame#SidebarFrame {
    background-color: #E9ECEF;
    border-right: 1px solid #CED4DA;
}

QLabel#SidebarTitle {
    color: #212529;
    font-size: 16px;
    font-weight: bold;
    padding: 16px 12px 2px 12px;
}

QLabel#SidebarSubtitle {
    color: #6C757D;
    font-size: 11px;
    padding: 0 12px 16px 12px;
}

QPushButton.NavButton {
    background-color: transparent;
    color: #495057;
    border: none;
    border-radius: 6px;
    padding: 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
    margin: 2px 8px;
}

QPushButton.NavButton:hover {
    background-color: #DEE2E6;
    color: #212529;
}

QPushButton.NavButton:checked, QPushButton.NavButton[active="true"] {
    background-color: #CED4DA;
    color: #0D6EFD;
    font-weight: bold;
    border-left: 3px solid #0D6EFD;
}

QPushButton.PrimaryButton {
    background-color: #0D6EFD;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: bold;
}

QPushButton.PrimaryButton:hover {
    background-color: #0B5ED7;
}

QPushButton.SecondaryButton {
    background-color: #FFFFFF;
    color: #212529;
    border: 1px solid #CED4DA;
    border-radius: 6px;
    padding: 8px 16px;
}

QPushButton.SecondaryButton:hover {
    background-color: #E9ECEF;
}

QFrame.StatCard, QFrame.CardPanel {
    background-color: #FFFFFF;
    border: 1px solid #DEE2E6;
    border-radius: 8px;
    padding: 16px;
}

QLabel.PageTitle {
    font-size: 22px;
    font-weight: bold;
    color: #212529;
}

QLabel.PageSubtitle {
    font-size: 13px;
    color: #6C757D;
    margin-bottom: 12px;
}

QTableWidget, QTableView {
    background-color: #FFFFFF;
    color: #212529;
    gridline-color: #DEE2E6;
    border: 1px solid #DEE2E6;
    border-radius: 6px;
    alternate-background-color: #F8F9FA;
}

QHeaderView::section {
    background-color: #E9ECEF;
    color: #495057;
    padding: 8px 10px;
    border: none;
    border-right: 1px solid #DEE2E6;
    border-bottom: 1px solid #DEE2E6;
    font-weight: 600;
    font-size: 11px;
}
"""
