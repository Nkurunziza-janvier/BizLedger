"""Cards and KPI summary tiles."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.core.money import format_money
from app.ui.icons import icon
from app.ui.theme import Palette


class Card(QFrame):
    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        padding: int = 20,
        spacing: int = 12,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(padding, padding, padding, padding)
        self._layout.setSpacing(spacing)

    @property
    def content(self) -> QVBoxLayout:
        return self._layout


class StatCard(Card):
    clicked = Signal()

    def __init__(
        self,
        label: str,
        icon_name: str,
        tone: str,
        palette: Palette,
        *,
        clickable: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, padding=18, spacing=10)
        self.setMinimumHeight(132)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._icon_name = icon_name
        self._tone = tone
        self._palette = palette
        self._clickable = clickable
        if clickable:
            self.setProperty("clickable", "true")
            self.setCursor(Qt.CursorShape.PointingHandCursor)

        top = QHBoxLayout()
        top.setSpacing(9)
        self.icon_frame = QFrame()
        self.icon_frame.setObjectName("StatIcon")
        self.icon_frame.setProperty("tone", tone)
        self.icon_frame.setFixedSize(36, 36)
        icon_layout = QHBoxLayout(self.icon_frame)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label = QLabel()
        icon_layout.addWidget(self.icon_label)
        top.addWidget(self.icon_frame)
        self.label = QLabel(label.upper())
        self.label.setProperty("role", "kpiLabel")
        top.addWidget(self.label)
        top.addStretch(1)
        self.arrow_label = QLabel()
        self.arrow_label.setVisible(clickable)
        top.addWidget(self.arrow_label)
        self._layout.addLayout(top)

        self.value_label = QLabel("—")
        self.value_label.setProperty("role", "kpiValue")
        self._layout.addWidget(self.value_label)

        self.meta_label = QLabel("")
        self.meta_label.setProperty("role", "muted")
        self.meta_label.setWordWrap(True)
        self._layout.addWidget(self.meta_label)
        self._apply_icon()

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._apply_icon()

    def _apply_icon(self) -> None:
        color = {
            "positive": self._palette.success,
            "warning": self._palette.warning,
            "danger": self._palette.danger,
            "info": self._palette.info,
        }.get(self._tone, self._palette.primary)
        self.icon_label.setPixmap(icon(self._icon_name, color, 18).pixmap(18, 18))
        if self._clickable:
            self.arrow_label.setPixmap(
                icon("arrow-up-right", self._palette.faint, 14).pixmap(14, 14)
            )

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._clickable and event.button() == Qt.MouseButton.LeftButton:
            if self.rect().contains(event.position().toPoint()):
                self.clicked.emit()
                return
        super().mouseReleaseEvent(event)

    def set_value(self, value: str, meta: str = "") -> None:
        self.value_label.setText(value)
        self.meta_label.setText(meta)
        self.meta_label.setVisible(bool(meta))

    def set_meta(self, meta: str) -> None:
        self.meta_label.setText(meta)
        self.meta_label.setVisible(bool(meta))

    def set_meta_tone(self, tone: str) -> None:
        role = {"positive": "successText", "warning": "warningText", "danger": "dangerText"}.get(tone)
        self.meta_label.setProperty("role", role or "muted")
        self.meta_label.style().unpolish(self.meta_label)
        self.meta_label.style().polish(self.meta_label)

    def set_money(self, value, currency: str, meta: str = "") -> None:
        self.set_value(format_money(value, currency), meta)


class SmallStat(Card):
    def __init__(self, label: str, value: str = "—", parent: QWidget | None = None) -> None:
        super().__init__(parent, padding=16, spacing=5)
        label_widget = QLabel(label)
        label_widget.setProperty("role", "muted")
        self.value_label = QLabel(value)
        self.value_label.setProperty("role", "sectionTitle")
        self._layout.addWidget(label_widget)
        self._layout.addWidget(self.value_label)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)
