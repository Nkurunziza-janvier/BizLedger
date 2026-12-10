"""Inputs, segmented controls and labelled form fields."""

from __future__ import annotations

from PySide6.QtCore import QDate, QSize, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.ui.icons import icon


class SearchInput(QLineEdit):
    def __init__(
        self,
        placeholder: str = "Search…",
        *,
        color: str = "#68776F",
        parent: QWidget | None = None,
        width: int | None = None,
    ) -> None:
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setClearButtonEnabled(True)
        self.setProperty("role", "search")
        self.addAction(icon("search", color, 17), QLineEdit.ActionPosition.LeadingPosition)
        self.setMinimumHeight(38)
        if width:
            self.setFixedWidth(width)


class SegmentedControl(QFrame):
    changed = Signal(str)

    def __init__(
        self,
        options: list[tuple[str, str]],
        *,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("SegmentBar")
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}
        self._options = options
        for index, (key, label) in enumerate(options):
            button = QPushButton(label)
            button.setObjectName("SegmentButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            self._group.addButton(button, index)
            self._buttons[key] = button
            layout.addWidget(button)
        self._group.idClicked.connect(self._on_clicked)
        if options:
            self._buttons[options[0][0]].setChecked(True)
        self._current = options[0][0] if options else ""

    @property
    def current(self) -> str:
        return self._current

    def _on_clicked(self, index: int) -> None:
        key = self._options[index][0]
        if key == self._current:
            return
        self._current = key
        self.changed.emit(key)

    def set_current(self, key: str, *, emit: bool = False) -> None:
        button = self._buttons.get(key)
        if not button:
            return
        button.setChecked(True)
        changed = key != self._current
        self._current = key
        if emit and changed:
            self.changed.emit(key)


class FormField(QWidget):
    def __init__(
        self,
        label: str,
        field: QWidget,
        *,
        hint: str = "",
        required: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.field = field
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        label_row = QHBoxLayout()
        label_row.setSpacing(4)
        self.label = QLabel(label + (" *" if required else ""))
        self.label.setProperty("role", "fieldLabel")
        label_row.addWidget(self.label)
        if not required:
            optional = QLabel("Optional")
            optional.setProperty("role", "faint")
            label_row.addWidget(optional)
        label_row.addStretch(1)
        layout.addLayout(label_row)
        layout.addWidget(field)
        self.hint = QLabel(hint)
        self.hint.setProperty("role", "hint")
        self.hint.setWordWrap(True)
        self.hint.setVisible(bool(hint))
        layout.addWidget(self.hint)
        self.error = QLabel("")
        self.error.setProperty("role", "error")
        self.error.setWordWrap(True)
        self.error.setVisible(False)
        layout.addWidget(self.error)

    def set_error(self, message: str) -> None:
        self.error.setText(message)
        self.error.setVisible(bool(message))
        self.field.setProperty("invalid", bool(message))
        self.field.style().unpolish(self.field)
        self.field.style().polish(self.field)

    def clear_error(self) -> None:
        self.set_error("")

    def set_hint(self, text: str) -> None:
        self.hint.setText(text)
        self.hint.setVisible(bool(text))


class MoneyInput(QLineEdit):
    def __init__(self, placeholder: str = "0", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.setMinimumHeight(38)


class SelectInput(QComboBox):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(38)
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class DateInput(QDateEdit):
    def __init__(self, parent: QWidget | None = None, *, value: QDate | None = None) -> None:
        super().__init__(parent)
        self.setCalendarPopup(True)
        self.setDisplayFormat("dd MMM yyyy")
        self.setDate(value or QDate.currentDate())
        self.setMinimumHeight(38)
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class InlineBanner(QFrame):
    """Inline message block used inside forms and pages."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ErrorBanner")
        self.setVisible(False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(11, 9, 11, 9)
        layout.setSpacing(8)
        self.icon_label = QLabel()
        self.icon_label.setPixmap(icon("alert", "#B42318", 16).pixmap(16, 16))
        layout.addWidget(self.icon_label, alignment=Qt.AlignmentFlag.AlignTop)
        self.text_label = QLabel()
        self.text_label.setObjectName("ErrorBannerText")
        self.text_label.setWordWrap(True)
        layout.addWidget(self.text_label, 1)

    def show_message(self, message: str, *, tone: str = "danger") -> None:
        self.text_label.setText(message)
        self.setObjectName("ErrorBanner" if tone == "danger" else "InfoBanner")
        color = "#B42318" if tone == "danger" else "#0E7A57"
        self.icon_label.setPixmap(icon("alert" if tone == "danger" else "info", color, 16).pixmap(16, 16))
        self.setVisible(True)
        self.style().unpolish(self)
        self.style().polish(self)

    def clear(self) -> None:
        self.setVisible(False)
        self.text_label.clear()


def hbox(*widgets: QWidget, spacing: int = 10) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setSpacing(spacing)
    for widget in widgets:
        layout.addWidget(widget)
    return layout
