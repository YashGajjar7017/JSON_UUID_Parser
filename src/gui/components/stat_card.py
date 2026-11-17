"""Stat Card component displaying key metrics with visual accent styling."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


class StatCardWidget(QFrame):
    """Reusable visual card displaying a single KPI metric."""

    def __init__(
        self,
        title: str,
        initial_value: str = "0",
        accent_color: str = "#89B4FA",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setProperty("class", "StatCard")
        self.accent_color = accent_color

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

        self.lbl_label = QLabel(title.upper())
        self.lbl_label.setProperty("class", "StatCardLabel")
        layout.addWidget(self.lbl_label)

        self.lbl_value = QLabel(initial_value)
        self.lbl_value.setProperty("class", "StatCardValue")
        self.lbl_value.setStyleSheet(f"color: {accent_color};")
        layout.addWidget(self.lbl_value)

    def set_value(self, value: str | int) -> None:
        """Update the displayed value."""
        self.lbl_value.setText(str(value))

