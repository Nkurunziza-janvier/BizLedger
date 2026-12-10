"""Dialog chrome shared by every form and confirmation window."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.buttons import IconButton
from app.ui.icons import icon


class BaseDialog(QDialog):
    def __init__(
        self,
        title: str,
        subtitle: str = "",
        *,
        width: int = 520,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setModal(True)
        self.setMinimumWidth(width)
        self.setWindowTitle(title)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header = QFrame()
        header.setObjectName("DialogHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 20, 18, 16)
        header_layout.setSpacing(12)
        text = QVBoxLayout()
        text.setSpacing(3)
        self.title_label = QLabel(title)
        self.title_label.setProperty("role", "dialogTitle")
        text.addWidget(self.title_label)
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setProperty("role", "muted")
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setVisible(bool(subtitle))
        text.addWidget(self.subtitle_label)
        header_layout.addLayout(text, 1)
        close_button = IconButton("x", tooltip="Close", color="#68776F", size=17)
        close_button.clicked.connect(self.reject)
        header_layout.addWidget(close_button, alignment=Qt.AlignmentFlag.AlignTop)
        outer.addWidget(header)

        divider = QFrame()
        divider.setObjectName("Divider")
        divider.setFixedHeight(1)
        outer.addWidget(divider)

        self.body = QVBoxLayout()
        self.body.setContentsMargins(24, 18, 24, 12)
        self.body.setSpacing(14)
        outer.addLayout(self.body, 1)

        self.footer = QHBoxLayout()
        self.footer.setContentsMargins(24, 10, 24, 20)
        self.footer.setSpacing(9)
        self.footer.addStretch(1)
        outer.addLayout(self.footer)

    def add_footer(self, widget: QWidget) -> None:
        self.footer.addWidget(widget)

    def set_busy(self, busy: bool) -> None:
        self.setEnabled(not busy)
        if busy:
            self.setCursor(Qt.CursorShape.WaitCursor)
        else:
            self.unsetCursor()


def dialog_icon(name: str, color: str = "#0E7A57", size: int = 20) -> QLabel:
    label = QLabel()
    label.setPixmap(icon(name, color, size).pixmap(size, size))
    return label
