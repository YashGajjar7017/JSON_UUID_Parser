"""Main Application Window for JSON Config Doctor."""

from __future__ import annotations

from typing import Dict

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from config.settings import APP_ICON_PNG, AppSettings, get_settings
from src.gui.pages.comparator_page import ComparatorPage
from src.gui.pages.corrector_page import CorrectorPage
from src.gui.pages.dashboard_page import DashboardPage
from src.gui.pages.reports_page import ReportsPage
from src.gui.pages.rules_page import RulesPage
from src.gui.pages.settings_page import SettingsPage
from src.gui.pages.validator_page import ValidatorPage
from src.utils.logger import get_logger

logger = get_logger(__name__)


class MainWindow(QMainWindow):
    """Primary application window with sidebar navigation and stacked view pages."""

    def __init__(self) -> None:
        super().__init__()
        self.settings: AppSettings = get_settings()

        self.setWindowTitle(self.settings.app_name)
        self.resize(self.settings.window_width, self.settings.window_height)
        self.setMinimumSize(950, 650)

        if APP_ICON_PNG.exists():
            self.setWindowIcon(QIcon(str(APP_ICON_PNG)))

        self._nav_buttons: Dict[str, QPushButton] = {}
        self._init_status_bar()
        self._init_ui()

        logger.info("MainWindow initialized successfully.")

    def _init_ui(self) -> None:
        """Construct sidebar and main content stacked widget."""
        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)

        root_layout = QHBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Left Sidebar Navigation
        sidebar_frame = QFrame()
        sidebar_frame.setObjectName("SidebarFrame")
        sidebar_frame.setFixedWidth(240)
        sidebar_layout = QVBoxLayout(sidebar_frame)
        sidebar_layout.setContentsMargins(12, 16, 12, 16)
        sidebar_layout.setSpacing(6)

        # App Brand Header with Icon
        brand_layout = QHBoxLayout()
        brand_layout.setSpacing(10)
        brand_layout.setContentsMargins(8, 8, 8, 12)

        if APP_ICON_PNG.exists():
            lbl_icon = QLabel()
            pix = QPixmap(str(APP_ICON_PNG)).scaled(
                36, 36, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            lbl_icon.setPixmap(pix)
            brand_layout.addWidget(lbl_icon)

        brand_text_layout = QVBoxLayout()
        brand_text_layout.setSpacing(2)
        lbl_brand = QLabel(self.settings.app_name)
        lbl_brand.setObjectName("SidebarTitle")
        lbl_brand.setStyleSheet("padding: 0px; font-size: 15px; font-weight: bold; color: #CDD6F4;")
        brand_text_layout.addWidget(lbl_brand)

        lbl_sub = QLabel("Configuration Suite")
        lbl_sub.setObjectName("SidebarSubtitle")
        lbl_sub.setStyleSheet("padding: 0px; font-size: 11px; color: #A6ADC8;")
        brand_text_layout.addWidget(lbl_sub)

        brand_layout.addLayout(brand_text_layout)
        brand_layout.addStretch()
        sidebar_layout.addLayout(brand_layout)

        # Navigation Options
        nav_items = [
            ("dashboard", "Dashboard"),
            ("validator", "JSON Validator"),
            ("comparator", "JSON Comparator"),
            ("corrector", "Auto-Corrector"),
            ("rules", "Validation Rules"),
            ("reports", "Reports"),
            ("settings", "Settings"),
        ]

        for page_id, label_text in nav_items:
            btn = QPushButton(f"  {label_text}")
            btn.setProperty("class", "NavButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, pid=page_id: self.navigate_to(pid))
            sidebar_layout.addWidget(btn)
            self._nav_buttons[page_id] = btn

        sidebar_layout.addStretch()

        # Version tag in sidebar bottom
        lbl_ver = QLabel(f"v{self.settings.app_version} (Standalone)")
        lbl_ver.setStyleSheet("color: #6C7086; font-size: 11px; padding: 8px 12px;")
        sidebar_layout.addWidget(lbl_ver)

        root_layout.addWidget(sidebar_frame)

        # 2. Main Content Area (QStackedWidget)
        self.stack = QStackedWidget()
        self.page_dashboard = DashboardPage()
        self.page_validator = ValidatorPage()
        self.page_comparator = ComparatorPage()
        self.page_corrector = CorrectorPage()
        self.page_rules = RulesPage()
        self.page_reports = ReportsPage()
        self.page_settings = SettingsPage()

        # Connect Dashboard quick navigation requests
        self.page_dashboard.navigate_requested.connect(self.navigate_to)
        self.page_validator.send_to_corrector.connect(self._on_validator_send_to_corrector)
        self.page_comparator.send_to_corrector.connect(self._on_comparator_send_to_corrector)

        self.stack.addWidget(self.page_dashboard)   # Index 0
        self.stack.addWidget(self.page_validator)   # Index 1
        self.stack.addWidget(self.page_comparator)  # Index 2
        self.stack.addWidget(self.page_corrector)   # Index 3
        self.stack.addWidget(self.page_rules)       # Index 4
        self.stack.addWidget(self.page_reports)     # Index 5
        self.stack.addWidget(self.page_settings)    # Index 6

        self._page_indices = {
            "dashboard": 0,
            "validator": 1,
            "comparator": 2,
            "corrector": 3,
            "rules": 4,
            "reports": 5,
            "settings": 6,
        }

        root_layout.addWidget(self.stack)

        # Activate initial page
        self.navigate_to("dashboard")

    def _init_status_bar(self) -> None:
        """Create status bar with context information."""
        status_bar = QStatusBar(self)
        self.setStatusBar(status_bar)

        self.lbl_status_msg = QLabel("Ready")
        status_bar.addWidget(self.lbl_status_msg, 1)

        lbl_profile = QLabel(f"Profile: {self.settings.default_profile}")
        lbl_profile.setStyleSheet("color: #89B4FA; padding-right: 16px;")
        status_bar.addPermanentWidget(lbl_profile)

        lbl_mode = QLabel("Offline Mode")
        lbl_mode.setStyleSheet("color: #A6E3A1; padding-right: 12px;")
        status_bar.addPermanentWidget(lbl_mode)

    def navigate_to(self, page_id: str) -> None:
        """Switch stacked page and update sidebar active button styling."""
        if page_id not in self._page_indices:
            logger.warning("Attempted to navigate to unknown page: %s", page_id)
            return

        index = self._page_indices[page_id]
        self.stack.setCurrentIndex(index)

        # Update button active state
        for pid, btn in self._nav_buttons.items():
            is_active = (pid == page_id)
            btn.setChecked(is_active)
            btn.setProperty("active", "true" if is_active else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        self.lbl_status_msg.setText(f"View: {self._nav_buttons[page_id].text().strip()}")
        if page_id == "dashboard":
            self.page_dashboard.refresh_dashboard()
        logger.debug("Navigated to page: %s (index %d)", page_id, index)

    def _on_validator_send_to_corrector(self, path: str) -> None:
        self.page_corrector.load_target(path)
        self.navigate_to("corrector")

    def _on_comparator_send_to_corrector(self, target_path: str, ref_path: str) -> None:
        self.page_corrector.load_comparison(target_path, ref_path)
        self.navigate_to("corrector")
