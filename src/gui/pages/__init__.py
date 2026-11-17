"""Navigation pages package for JSON Config Doctor."""

from src.gui.pages.comparator_page import ComparatorPage
from src.gui.pages.corrector_page import CorrectorPage
from src.gui.pages.dashboard_page import DashboardPage
from src.gui.pages.reports_page import ReportsPage
from src.gui.pages.rules_page import RulesPage
from src.gui.pages.settings_page import SettingsPage
from src.gui.pages.validator_page import ValidatorPage

__all__ = [
    "DashboardPage",
    "ValidatorPage",
    "ComparatorPage",
    "CorrectorPage",
    "RulesPage",
    "ReportsPage",
    "SettingsPage",
]

