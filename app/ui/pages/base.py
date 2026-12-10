"""Shared page scaffolding and small layout helpers."""

from __future__ import annotations

import logging

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from app.services.context import AppContext
from app.ui.common import show_error
from app.ui.components.cards import SmallStat
from app.ui.components.page import PageHeader, PageRoot
from app.ui.theme import Palette

logger = logging.getLogger(__name__)


class PageBase(QWidget):
    message = Signal(str)

    def __init__(
        self,
        context: AppContext,
        *,
        palette: Palette,
        window: QWidget | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.context = context
        self.palette = palette
        self.window = window
        self.currency = context.business.get_profile().currency  # type: ignore[union-attr]
        self.root = PageRoot(self)
        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.addWidget(self.root, 1)
        self.header = PageHeader("", "")
        self.root.root.addWidget(self.header)
        self.layout = self.root.root

    def refresh(self) -> None:
        """Reload data from the database. Pages override this."""

    def apply_palette(self, palette: Palette) -> None:
        """Update colours for widgets that paint themselves."""
        self.palette = palette

    def on_show(self) -> None:
        self.refresh()

    def notify(self, text: str) -> None:
        self.message.emit(text)

    def handle_error(self, exc: Exception, *, title: str = "Something went wrong") -> None:
        logger.exception("UI operation failed")
        manager = getattr(self.window, "language_manager", None)
        show_error(self, exc, title=manager.text(title) if manager else title)


def stat_row(*stats: tuple[str, str]) -> tuple[QHBoxLayout, dict[str, SmallStat]]:
    layout = QHBoxLayout()
    layout.setSpacing(10)
    widgets: dict[str, SmallStat] = {}
    for key, value in stats:
        widget = SmallStat(key, value)
        layout.addWidget(widget)
        widgets[key] = widget
    return layout, widgets


def section_card(inner: QWidget | None = None) -> tuple[object, QVBoxLayout]:
    from app.ui.components.cards import Card

    card = Card(padding=16, spacing=10)
    if inner is not None:
        card.content.addWidget(inner)
    return card, card.content


def empty_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setProperty("role", "muted")
    label.setWordWrap(True)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return label
