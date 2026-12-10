"""Dialog chrome shared by every form and confirmation window."""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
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
        height: int | None = None,
        min_width: int | None = None,
        scrollable: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setModal(True)
        self._preferred_width = width
        self._preferred_height = height
        self._preferred_min_width = min_width if min_width is not None else min(width, 520)
        self._fitted = False

        avail = self._available_geometry()
        effective_min_w = min(self._preferred_min_width, max(360, avail.width() - 40))
        self.setMinimumWidth(effective_min_w)
        self.setWindowTitle(title)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header = QFrame()
        header.setObjectName("DialogHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(22, 14, 16, 12)
        header_layout.setSpacing(12)
        text = QVBoxLayout()
        text.setSpacing(2)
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

        if scrollable:
            self._scroll_area = QScrollArea()
            self._scroll_area.setWidgetResizable(True)
            self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
            self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
            body_host = QWidget()
            body_host.setObjectName("ScrollContent")
            self.body = QVBoxLayout(body_host)
            self.body.setContentsMargins(22, 14, 22, 10)
            self.body.setSpacing(12)
            self._scroll_area.setWidget(body_host)
            outer.addWidget(self._scroll_area, 1)
        else:
            self._scroll_area = None
            self.body = QVBoxLayout()
            self.body.setContentsMargins(22, 14, 22, 10)
            self.body.setSpacing(12)
            outer.addLayout(self.body, 1)

        footer_divider = QFrame()
        footer_divider.setObjectName("Divider")
        footer_divider.setFixedHeight(1)
        outer.addWidget(footer_divider)

        self.footer = QHBoxLayout()
        self.footer.setContentsMargins(22, 10, 22, 14)
        self.footer.setSpacing(9)
        self.footer.addStretch(1)
        outer.addLayout(self.footer)

        if height is not None:
            self.apply_responsive_size(width, height)

    def _available_geometry(self) -> QRect:
        screen = None
        if self.parentWidget() is not None and self.parentWidget().windowHandle() is not None:
            screen = self.parentWidget().windowHandle().screen()
        if screen is None and self.parentWidget() is not None:
            screen = self.parentWidget().screen()
        if screen is None:
            screen = QGuiApplication.primaryScreen()
        if screen is None:
            return QRect(0, 0, 1280, 720)
        return screen.availableGeometry()

    def apply_responsive_size(self, width: int, height: int) -> None:
        avail = self._available_geometry()
        max_w = max(420, avail.width() - 40)
        max_h = max(360, avail.height() - 48)
        target_w = min(width, max_w)
        target_h = min(height, max_h)
        self._preferred_width = width
        self._preferred_height = height
        self.setMinimumWidth(min(self._preferred_min_width, max_w))
        self.resize(target_w, target_h)

    def fit_to_screen(self) -> None:
        avail = self._available_geometry()
        max_w = max(420, avail.width() - 40)
        max_h = max(360, avail.height() - 48)
        self.setMaximumSize(max_w, max_h)
        hint = self.sizeHint()
        target_w = self._preferred_width if self._preferred_width else hint.width()
        target_h = self._preferred_height if self._preferred_height else max(self.height(), hint.height())
        final_w = min(max(target_w, self.minimumWidth()), max_w)
        final_h = min(max(target_h, 240), max_h)
        self.resize(final_w, final_h)
        parent = self.parentWidget()
        if parent is not None and parent.isVisible():
            center = parent.frameGeometry().center()
        else:
            center = avail.center()
        frame = self.frameGeometry()
        frame.moveCenter(center)
        # Keep inside available screen bounds
        x = max(avail.left() + 8, min(frame.left(), avail.right() - final_w - 8))
        y = max(avail.top() + 8, min(frame.top(), avail.bottom() - final_h - 8))
        self.move(x, y)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._fitted:
            self._fitted = True
            self.fit_to_screen()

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
