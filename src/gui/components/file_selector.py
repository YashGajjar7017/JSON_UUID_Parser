"""Reusable File Selection widget with Drag-and-Drop support."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.utils.logger import get_logger

logger = get_logger(__name__)


class FileSelectorWidget(QFrame):
    """File selector supporting drag-and-drop and standard file browsing."""

    file_selected = Signal(str)

    def __init__(
        self,
        title: str = "Select JSON File",
        description: str = "Drag and drop a JSON file here or browse",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.title_text = title
        self.desc_text = description
        self.current_file_path: str = ""

        self.setAcceptDrops(True)
        self.setProperty("class", "DropZone")
        self.setObjectName("FileSelectorWidget")

        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Title Label
        self.lbl_title = QLabel(self.title_text)
        self.lbl_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #CDD6F4;")
        self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_title)

        # Subtitle / Description Label
        self.lbl_desc = QLabel(self.desc_text)
        self.lbl_desc.setStyleSheet("color: #A6ADC8; font-size: 12px;")
        self.lbl_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_desc)

        # Current Path Display
        self.lbl_path = QLabel("No file selected")
        self.lbl_path.setStyleSheet(
            "background-color: #11111B; color: #89B4FA; padding: 6px 12px; "
            "border-radius: 4px; border: 1px solid #313244; font-family: Consolas, monospace;"
        )
        self.lbl_path.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_path.setWordWrap(True)
        layout.addWidget(self.lbl_path)

        # Buttons layout
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        btn_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.btn_browse = QPushButton("Browse File...")
        self.btn_browse.setProperty("class", "PrimaryButton")
        self.btn_browse.clicked.connect(self._open_file_dialog)
        btn_layout.addWidget(self.btn_browse)

        self.btn_clear = QPushButton("Clear")
        self.btn_clear.setProperty("class", "SecondaryButton")
        self.btn_clear.clicked.connect(self.clear)
        self.btn_clear.setEnabled(False)
        btn_layout.addWidget(self.btn_clear)

        layout.addLayout(btn_layout)

    def _open_file_dialog(self) -> None:
        """Open native file browser dialog."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select JSON Configuration File",
            "",
            "JSON Files (*.json);;All Files (*.*)",
        )
        if file_path:
            self.set_file_path(file_path)

    def set_file_path(self, path: str) -> None:
        """Set active file path and emit signal."""
        p = Path(path)
        if not p.exists():
            return

        self.current_file_path = str(p.resolve())
        size_kb = os.path.getsize(self.current_file_path) / 1024.0
        self.lbl_path.setText(f"{p.name} ({size_kb:.1f} KB)\n{self.current_file_path}")
        self.lbl_desc.setText("File loaded and ready for inspection")
        self.btn_clear.setEnabled(True)

        logger.info("Selected file: %s", self.current_file_path)
        self.file_selected.emit(self.current_file_path)

    def clear(self) -> None:
        """Reset the file selector state."""
        self.current_file_path = ""
        self.lbl_path.setText("No file selected")
        self.lbl_desc.setText(self.desc_text)
        self.btn_clear.setEnabled(False)
        self.file_selected.emit("")

    # Drag and Drop Event Handlers
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if any(url.toLocalFile().lower().endswith(".json") for url in urls):
                event.acceptProposedAction()
                self.setStyleSheet("border-color: #89B4FA; background-color: #24253a;")
                return
        event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self.setStyleSheet("")
        event.accept()

    def dropEvent(self, event: QDropEvent) -> None:
        self.setStyleSheet("")
        for url in event.mimeData().urls():
            local_path = url.toLocalFile()
            if local_path.lower().endswith(".json") and os.path.isfile(local_path):
                self.set_file_path(local_path)
                event.acceptProposedAction()
                return
        event.ignore()

