"""Polished table primitives used across list pages."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from app.core.formatting import initials
from app.ui.components.buttons import IconButton
from app.ui.icons import icon
from app.ui.theme import Palette


class DataTable(QTableWidget):
    def __init__(
        self,
        columns: list[str],
        *,
        palette: Palette | None = None,
        parent: QWidget | None = None,
        row_height: int = 55,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._columns = columns
        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels(columns)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(row_height)
        self.horizontalHeader().setFixedHeight(38)
        self.horizontalHeader().setHighlightSections(False)
        self.horizontalHeader().setSectionsClickable(False)
        self.horizontalHeader().setStretchLastSection(True)
        self.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)
        self.setWordWrap(False)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setFrameShape(QTableWidget.Shape.NoFrame)
        self.setMouseTracking(True)
        self.setMinimumHeight(200)
        self.setProperty("class", "DataTable")

    def configure_columns(self, widths: list[int | None]) -> None:
        header = self.horizontalHeader()
        header.setStretchLastSection(False)
        for index, width in enumerate(widths):
            if width is None:
                header.setSectionResizeMode(index, QHeaderView.ResizeMode.Stretch)
            elif width == 0:
                header.setSectionResizeMode(index, QHeaderView.ResizeMode.ResizeToContents)
            else:
                header.setSectionResizeMode(index, QHeaderView.ResizeMode.Fixed)
                self.setColumnWidth(index, width)
        if widths and widths[-1] is None:
            header.setStretchLastSection(True)

    def set_rows(self, rows: list[list[Any]]) -> None:
        self.setUpdatesEnabled(False)
        self.setRowCount(len(rows))
        for row_index, values in enumerate(rows):
            for column_index, value in enumerate(values):
                item = QTableWidgetItem("" if value is None else str(value))
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.setItem(row_index, column_index, item)
        self.setUpdatesEnabled(True)

    def _prepare_widget(self, row: int, column: int, widget: QWidget) -> None:
        widget.setAutoFillBackground(False)
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(8, 0, 8, 0)
        layout.setSpacing(8)
        layout.addWidget(widget)
        layout.addStretch(1)
        self.setCellWidget(row, column, container)

    def set_text_cell(
        self,
        row: int,
        column: int,
        text: str,
        *,
        align_right: bool = False,
        bold: bool = False,
        color: str | None = None,
    ) -> None:
        item = self.item(row, column)
        if item is None:
            item = QTableWidgetItem()
            self.setItem(row, column, item)
        item.setText(text)
        if align_right:
            item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if bold:
            font = item.font()
            font.setBold(True)
            item.setFont(font)
        if color:
            item.setForeground(QColor(color))

    def set_badge_cell(self, row: int, column: int, text: str, tone: str) -> None:
        label = QLabel(text)
        label.setProperty("tone", tone)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setSizePolicy(label.sizePolicy().horizontalPolicy(), label.sizePolicy().verticalPolicy())
        self._prepare_widget(row, column, label)

    def set_two_line_cell(
        self,
        row: int,
        column: int,
        title: str,
        subtitle: str,
        *,
        avatar: bool = False,
    ) -> None:
        widget = TwoLineCell(title, subtitle, palette=self._palette, avatar=avatar)
        self._prepare_widget(row, column, widget)

    def set_actions_cell(
        self,
        row: int,
        column: int,
        actions: list[tuple[str, str, Callable[[], None], str]],
    ) -> None:
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(4, 0, 4, 0)
        layout.setSpacing(1)
        for icon_name, tooltip, callback, color in actions:
            button = IconButton(
                icon_name,
                tooltip=tooltip,
                color=color,
                size=16,
                button_size=28,
            )
            button.clicked.connect(callback)
            layout.addWidget(button)
        layout.addStretch(1)
        self.setCellWidget(row, column, container)

    def add_widget_cell(self, row: int, column: int, widget: QWidget) -> None:
        self.setCellWidget(row, column, widget)

    def clear_rows(self) -> None:
        self.setRowCount(0)


class TwoLineCell(QWidget):
    def __init__(
        self,
        title: str,
        subtitle: str,
        *,
        palette: Palette | None = None,
        avatar: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)
        if avatar:
            avatar_label = QLabel(initials(title))
            avatar_label.setObjectName("Avatar")
            avatar_label.setFixedSize(30, 30)
            avatar_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(avatar_label)
        text = QWidget()
        from PySide6.QtWidgets import QVBoxLayout

        vbox = QVBoxLayout(text)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(1)
        title_label = QLabel(title)
        title_label.setStyleSheet("font-weight: 600; font-size: 12px;")
        subtitle_label = QLabel(subtitle)
        subtitle_label.setProperty("role", "muted")
        vbox.addWidget(title_label)
        vbox.addWidget(subtitle_label)
        layout.addWidget(text, 1)


def status_tone(status: str) -> str:
    lowered = (status or "").lower()
    if lowered in {"completed", "in stock", "active", "paid"}:
        return "positive"
    if lowered in {"voided", "out of stock", "overdue", "refunded"}:
        return "danger"
    if lowered in {"low stock", "credit", "partial"}:
        return "warning"
    if lowered in {"archived"}:
        return "neutral"
    return "neutral"


def category_icon(name: str) -> str:
    return "sales" if name.lower() in {"sales"} else "file"
