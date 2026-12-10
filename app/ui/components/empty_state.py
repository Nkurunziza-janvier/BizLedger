"""Friendly empty states instead of blank screens."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app.ui.components.buttons import make_button
from app.ui.icons import icon
from app.ui.theme import Palette


class EmptyState(QWidget):
    def __init__(
        self,
        title: str,
        description: str,
        *,
        icon_name: str = "file",
        action_text: str = "",
        palette: Palette | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 38, 24, 38)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bubble = QFrame()
        bubble.setObjectName("StatIcon")
        bubble.setProperty("tone", "neutral")
        bubble.setFixedSize(52, 52)
        bubble_layout = QHBoxLayout(bubble)
        bubble_layout.setContentsMargins(0, 0, 0, 0)
        bubble_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label = QLabel()
        color = palette.primary if palette else "#0E7A57"
        icon_label.setPixmap(icon(icon_name, color, 24).pixmap(24, 24))
        bubble_layout.addWidget(icon_label)
        layout.addWidget(bubble, alignment=Qt.AlignmentFlag.AlignCenter)
        title_label = QLabel(title)
        title_label.setProperty("role", "sectionTitle")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)
        desc = QLabel(description)
        desc.setProperty("role", "muted")
        desc.setWordWrap(True)
        desc.setMaximumWidth(420)
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(desc, alignment=Qt.AlignmentFlag.AlignCenter)
        self.title_label = title_label
        self.description_label = desc
        self.action_button: QPushButton | None = None
        if action_text:
            self.action_button = make_button(
                action_text, role="primary", icon_name="plus"
            )
            layout.addSpacing(6)
            layout.addWidget(self.action_button, alignment=Qt.AlignmentFlag.AlignCenter)
