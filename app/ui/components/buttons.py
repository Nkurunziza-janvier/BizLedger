"""Consistent buttons and icon actions."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QPushButton, QWidget

from app.ui.icons import icon


def make_button(
    text: str,
    *,
    role: str = "",
    icon_name: str = "",
    icon_color: str | None = None,
    parent: QWidget | None = None,
    tooltip: str = "",
) -> QPushButton:
    button = QPushButton(text, parent)
    if role:
        button.setProperty("role", role)
    default_color = {
        "primary": "#FFFFFF",
        "danger": "#FFFFFF",
    }.get(role, "#68776F")
    if icon_name:
        button.setIcon(icon(icon_name, icon_color or default_color, 17))
        button.setIconSize(QSize(17, 17))
    if tooltip:
        button.setToolTip(tooltip)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


class IconButton(QPushButton):
    def __init__(
        self,
        icon_name: str,
        *,
        tooltip: str = "",
        color: str = "#68776F",
        size: int = 18,
        button_size: int = 30,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("IconButton")
        self.setIcon(icon(icon_name, color, size))
        self.setIconSize(QSize(size, size))
        self.setFixedSize(button_size, button_size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if tooltip:
            self.setToolTip(tooltip)
        self.setProperty("role", "ghost")


def set_icon(button: QPushButton, name: str, color: str, size: int = 17) -> None:
    button.setIcon(icon(name, color, size))
    button.setIconSize(QSize(size, size))


def apply_icon(button: QPushButton, icon_value: QIcon) -> None:
    button.setIcon(icon_value)
