"""Pagination control shared by every paginated list page."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from app.services.dto import PageResult
from app.ui.components.buttons import make_button


class PaginationBar(QWidget):
    page_changed = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)
        self.summary = QLabel("No records")
        self.summary.setProperty("role", "muted")
        layout.addWidget(self.summary, 1)
        self.prev_button = make_button("Previous", icon_name="chevron-left")
        self.next_button = make_button("Next", icon_name="chevron-right")
        self.prev_button.clicked.connect(lambda: self._move(-1))
        self.next_button.clicked.connect(lambda: self._move(1))
        layout.addWidget(self.prev_button)
        self.page_label = QLabel("")
        self.page_label.setProperty("role", "muted")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.page_label.setMinimumWidth(72)
        layout.addWidget(self.page_label)
        layout.addWidget(self.next_button)
        self._result: PageResult | None = None

    def set_result(self, result: PageResult) -> None:
        self._result = result
        if result.total == 0:
            self.summary.setText("No records")
        else:
            self.summary.setText(
                f"Showing {result.start_index:,}–{result.end_index:,} of {result.total:,}"
            )
        self.page_label.setText(f"Page {result.page} of {result.pages}")
        self.prev_button.setEnabled(result.has_prev)
        self.next_button.setEnabled(result.has_next)

    def _move(self, delta: int) -> None:
        if not self._result:
            return
        page = self._result.page + delta
        if 1 <= page <= self._result.pages:
            self.page_changed.emit(page)
