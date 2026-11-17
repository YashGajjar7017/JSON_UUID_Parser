"""Dashboard view providing system status, live KPI metrics, quick actions, and recent operations."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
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

from config.settings import get_settings
from src.core.session_tracker import SessionTracker
from src.gui.components.stat_card import StatCardWidget


class DashboardPage(QWidget):
    """Main dashboard page displaying real-time metrics, quick actions, and operation history."""

    navigate_requested = Signal(str)  # Emits target page id: "validator", "comparator", "corrector", etc.

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.tracker = SessionTracker.get_instance()
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 24, 32, 24)
        main_layout.setSpacing(18)

        # Header Section
        header_layout = QVBoxLayout()
        header_layout.setSpacing(3)

        lbl_title = QLabel("System Dashboard")
        lbl_title.setProperty("class", "PageTitle")
        header_layout.addWidget(lbl_title)

        lbl_subtitle = QLabel(
            "Central control center: Monitor file validation audits, configuration diffs, and automatic corrections."
        )
        lbl_subtitle.setProperty("class", "PageSubtitle")
        header_layout.addWidget(lbl_subtitle)
        main_layout.addLayout(header_layout)

        # KPI Metrics Cards (Live Session Metrics)
        kpi_layout = QHBoxLayout()
        kpi_layout.setSpacing(16)

        self.card_total = StatCardWidget("Total Processed", "0", "#89B4FA")
        self.card_clean = StatCardWidget("Successful Validations", "0", "#A6E3A1")
        self.card_errors = StatCardWidget("Files with Errors", "0", "#F38BA8")
        self.card_fixed = StatCardWidget("Auto-Corrections Applied", "0", "#F9E2AF")

        kpi_layout.addWidget(self.card_total)
        kpi_layout.addWidget(self.card_clean)
        kpi_layout.addWidget(self.card_errors)
        kpi_layout.addWidget(self.card_fixed)
        main_layout.addLayout(kpi_layout)

        # Quick Actions Frame
        actions_frame = QFrame()
        actions_frame.setProperty("class", "StatCard")
        actions_layout = QVBoxLayout(actions_frame)
        actions_layout.setContentsMargins(20, 16, 20, 16)
        actions_layout.setSpacing(12)

        lbl_quick = QLabel("QUICK OPERATIONS & WORKFLOWS")
        lbl_quick.setProperty("class", "StatCardLabel")
        actions_layout.addWidget(lbl_quick)

        btns_layout = QHBoxLayout()
        btns_layout.setSpacing(12)

        btn_validate = QPushButton("Validate JSON File")
        btn_validate.setProperty("class", "PrimaryButton")
        btn_validate.clicked.connect(lambda: self.navigate_requested.emit("validator"))
        btns_layout.addWidget(btn_validate)

        btn_compare = QPushButton("Compare Two Files")
        btn_compare.setProperty("class", "SecondaryButton")
        btn_compare.clicked.connect(lambda: self.navigate_requested.emit("comparator"))
        btns_layout.addWidget(btn_compare)

        btn_correct = QPushButton("Run Auto-Corrector")
        btn_correct.setProperty("class", "SecondaryButton")
        btn_correct.clicked.connect(lambda: self.navigate_requested.emit("corrector"))
        btns_layout.addWidget(btn_correct)

        btn_rules = QPushButton("Validation Rules & Profiles")
        btn_rules.setProperty("class", "SecondaryButton")
        btn_rules.clicked.connect(lambda: self.navigate_requested.emit("rules"))
        btns_layout.addWidget(btn_rules)

        btn_settings = QPushButton("App Preferences")
        btn_settings.setProperty("class", "SecondaryButton")
        btn_settings.clicked.connect(lambda: self.navigate_requested.emit("settings"))
        btns_layout.addWidget(btn_settings)

        actions_layout.addLayout(btns_layout)
        main_layout.addWidget(actions_frame)

        # Recent Operations Section
        recent_frame = QFrame()
        recent_frame.setProperty("class", "StatCard")
        recent_layout = QVBoxLayout(recent_frame)
        recent_layout.setContentsMargins(20, 16, 20, 16)
        recent_layout.setSpacing(12)

        recent_header = QHBoxLayout()
        lbl_recent = QLabel("RECENT OPERATIONS AUDIT TRAIL")
        lbl_recent.setProperty("class", "StatCardLabel")
        recent_header.addWidget(lbl_recent)
        recent_header.addStretch()

        btn_clear = QPushButton("Clear History")
        btn_clear.setProperty("class", "SecondaryButton")
        btn_clear.setStyleSheet("padding: 4px 10px; font-size: 11px;")
        btn_clear.clicked.connect(self._clear_history)
        recent_header.addWidget(btn_clear)
        recent_layout.addLayout(recent_header)

        self.table_recent = QTableWidget()
        self.table_recent.setColumnCount(5)
        self.table_recent.setHorizontalHeaderLabels([
            "Timestamp",
            "Operation",
            "Target File",
            "Status",
            "Summary & Outcome",
        ])
        header = self.table_recent.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table_recent.setAlternatingRowColors(True)
        self.table_recent.setMinimumHeight(220)
        recent_layout.addWidget(self.table_recent)

        main_layout.addWidget(recent_frame)

        # Refresh with current data
        self.refresh_dashboard()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.refresh_dashboard()

    def refresh_dashboard(self) -> None:
        """Update live KPI metrics and recent operations table."""
        self.card_total.set_value(str(self.tracker.total_processed))
        self.card_clean.set_value(str(self.tracker.successful_validations))
        self.card_errors.set_value(str(self.tracker.files_with_errors))
        self.card_fixed.set_value(str(self.tracker.corrections_applied))

        records = self.tracker.recent_operations
        self.table_recent.setRowCount(len(records))

        for row, rec in enumerate(records):
            # Timestamp
            self.table_recent.setItem(row, 0, QTableWidgetItem(rec.timestamp))

            # Operation type
            self.table_recent.setItem(row, 1, QTableWidgetItem(rec.operation))

            # Target file name
            file_name = Path(rec.target_file).name if rec.target_file else "Memory/Buffer"
            item_file = QTableWidgetItem(file_name)
            item_file.setToolTip(rec.target_file)
            self.table_recent.setItem(row, 2, item_file)

            # Status Badge
            item_status = QTableWidgetItem(rec.status)
            if rec.status in ("PASSED", "RESTORED", "IDENTICAL"):
                item_status.setForeground(QColor("#A6E3A1"))
            elif rec.status in ("FAILED", "ERROR"):
                item_status.setForeground(QColor("#F38BA8"))
            elif rec.status in ("MODIFIED", "WARNING"):
                item_status.setForeground(QColor("#F9E2AF"))
            else:
                item_status.setForeground(QColor("#89B4FA"))
            self.table_recent.setItem(row, 3, item_status)

            # Summary
            self.table_recent.setItem(row, 4, QTableWidgetItem(rec.summary))

    def _clear_history(self) -> None:
        self.tracker.clear_history()
        self.refresh_dashboard()
