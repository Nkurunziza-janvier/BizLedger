"""Design tokens and global Qt stylesheet for BizLedger."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication


@dataclass(frozen=True, slots=True)
class Palette:
    mode: str
    bg: str
    surface: str
    surface_alt: str
    sidebar: str
    sidebar_hover: str
    sidebar_active: str
    sidebar_text: str
    sidebar_muted: str
    text: str
    muted: str
    faint: str
    border: str
    border_strong: str
    primary: str
    primary_hover: str
    primary_pressed: str
    primary_soft: str
    primary_text: str
    success: str
    success_soft: str
    warning: str
    warning_soft: str
    danger: str
    danger_soft: str
    info: str
    info_soft: str
    input_bg: str
    hover: str
    selection: str
    chart_grid: str
    chart_colors: tuple[str, ...]
    shadow: str


LIGHT = Palette(
    mode="light",
    bg="#F4F7F5",
    surface="#FFFFFF",
    surface_alt="#F8FAF9",
    sidebar="#0B2D22",
    sidebar_hover="#12382C",
    sidebar_active="#1A4637",
    sidebar_text="#F2F8F5",
    sidebar_muted="#A7BDB3",
    text="#16231E",
    muted="#68776F",
    faint="#8D9A94",
    border="#E1E7E3",
    border_strong="#CCD6D0",
    primary="#0E7A57",
    primary_hover="#0B6749",
    primary_pressed="#08543C",
    primary_soft="#E6F4EE",
    primary_text="#FFFFFF",
    success="#0E7A57",
    success_soft="#E6F4EE",
    warning="#B45309",
    warning_soft="#FFF5E2",
    danger="#B42318",
    danger_soft="#FDECEA",
    info="#2563EB",
    info_soft="#EAF1FF",
    input_bg="#FFFFFF",
    hover="#F2F6F4",
    selection="#EAF7F1",
    chart_grid="#E8EEEA",
    chart_colors=("#0E7A57", "#2F9E7A", "#6FBFA3", "#B45309", "#D98B4A", "#2563EB", "#8B5CF6", "#94A3B8"),
    shadow="#0B2D2220",
)

DARK = Palette(
    mode="dark",
    bg="#0C1310",
    surface="#131D18",
    surface_alt="#17221D",
    sidebar="#07110C",
    sidebar_hover="#102019",
    sidebar_active="#16382A",
    sidebar_text="#F0F6F3",
    sidebar_muted="#91A89D",
    text="#ECF2EF",
    muted="#98A8A1",
    faint="#73857C",
    border="#25352D",
    border_strong="#35473D",
    primary="#2DBE8B",
    primary_hover="#3DD39D",
    primary_pressed="#24A578",
    primary_soft="#14392C",
    primary_text="#F5FFFA",
    success="#4ADE80",
    success_soft="#153A26",
    warning="#FBBF24",
    warning_soft="#3A2E12",
    danger="#F87171",
    danger_soft="#3A1D1B",
    info="#60A5FA",
    info_soft="#14263F",
    input_bg="#101A15",
    hover="#19271F",
    selection="#1A3528",
    chart_grid="#26362E",
    chart_colors=("#34C595", "#5DD3AD", "#8AE3C4", "#FBBF24", "#F59E0B", "#60A5FA", "#A78BFA", "#94A3B8"),
    shadow="#00000055",
)


class ThemeManager(QObject):
    theme_changed = Signal(str)

    def __init__(self, app: QApplication, mode: str = "light") -> None:
        super().__init__()
        self.app = app
        self._mode = "dark" if mode == "dark" else "light"
        self._apply()

    @property
    def mode(self) -> str:
        return self._mode

    @property
    def palette(self) -> Palette:
        return DARK if self._mode == "dark" else LIGHT

    def set_mode(self, mode: str) -> None:
        mode = "dark" if mode == "dark" else "light"
        if mode == self._mode:
            return
        self._mode = mode
        self._apply()
        self.theme_changed.emit(self._mode)

    def toggle(self) -> None:
        self.set_mode("light" if self._mode == "dark" else "dark")

    def _apply(self) -> None:
        palette = self.palette
        self.app.setStyle("Fusion")
        self.app.setFont(QFont("Segoe UI", 10))
        self.app.setPalette(_qt_palette(palette))
        self.app.setStyleSheet(build_stylesheet(palette))


def _qt_palette(p: Palette) -> QPalette:
    qp = QPalette()
    qp.setColor(QPalette.ColorRole.Window, QColor(p.bg))
    qp.setColor(QPalette.ColorRole.WindowText, QColor(p.text))
    qp.setColor(QPalette.ColorRole.Base, QColor(p.input_bg))
    qp.setColor(QPalette.ColorRole.AlternateBase, QColor(p.surface_alt))
    qp.setColor(QPalette.ColorRole.Text, QColor(p.text))
    qp.setColor(QPalette.ColorRole.Button, QColor(p.surface))
    qp.setColor(QPalette.ColorRole.ButtonText, QColor(p.text))
    qp.setColor(QPalette.ColorRole.Highlight, QColor(p.primary))
    qp.setColor(QPalette.ColorRole.HighlightedText, QColor(p.primary_text))
    qp.setColor(QPalette.ColorRole.ToolTipBase, QColor(p.surface))
    qp.setColor(QPalette.ColorRole.ToolTipText, QColor(p.text))
    qp.setColor(QPalette.ColorRole.PlaceholderText, QColor(p.faint))
    qp.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(p.faint))
    qp.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(p.faint))
    return qp


def build_stylesheet(p: Palette) -> str:
    template = """
    QWidget {
        color: @text;
        font-family: "Segoe UI", "Inter", "Arial";
        font-size: 13px;
    }
    QMainWindow, QDialog, QWizard {
        background: @bg;
    }
    QWidget#AppRoot, QWidget#PageRoot, QScrollArea#PageScroll, QWidget#ScrollContent {
        background: transparent;
    }
    QScrollArea {
        border: none;
        background: transparent;
    }
    QScrollArea > QWidget > QWidget { background: transparent; }
    QFrame#Card, QFrame[card="true"] {
        background: @surface;
        border: 1px solid @border;
        border-radius: 14px;
    }
    QFrame#Card[clickable="true"]:hover {
        border: 1px solid @primary;
        background: @surface_alt;
    }
    QFrame#SoftCard {
        background: @surface_alt;
        border: 1px solid @border;
        border-radius: 12px;
    }
    QPushButton#ActivityRow {
        background: transparent;
        border: 1px solid transparent;
        border-radius: 10px;
        padding: 4px 6px;
        text-align: left;
    }
    QPushButton#ActivityRow:hover {
        background: @hover;
        border-color: @border;
    }
    QFrame#Divider {
        background: @border;
        border: none;
        max-height: 1px;
    }
    QLabel { background: transparent; }
    QLabel[role="pageTitle"] { font-size: 27px; font-weight: 700; color: @text; }
    QLabel[role="pageSubtitle"] { font-size: 13px; color: @muted; }
    QLabel[role="sectionTitle"] { font-size: 16px; font-weight: 700; color: @text; }
    QLabel[role="cardTitle"] { font-size: 14px; font-weight: 700; color: @text; }
    QLabel[role="muted"] { color: @muted; font-size: 12px; }
    QLabel[role="faint"] { color: @faint; font-size: 11px; }
    QLabel[role="kpiValue"] { font-size: 25px; font-weight: 700; color: @text; }
    QLabel[role="kpiLabel"] { font-size: 11px; font-weight: 700; color: @muted; letter-spacing: 0.6px; }
    QLabel[role="heroTitle"] { font-size: 29px; font-weight: 700; color: @text; }
    QLabel[role="dialogTitle"] { font-size: 20px; font-weight: 700; color: @text; }
    QLabel[role="brand"] { color: @sidebar_text; font-size: 19px; font-weight: 700; }
    QLabel[role="brandSub"] { color: @sidebar_muted; font-size: 10px; }
    QLabel[role="fieldLabel"] { color: @text; font-size: 12px; font-weight: 600; }
    QLabel[role="hint"] { color: @faint; font-size: 11px; }
    QLabel[role="error"] { color: @danger; font-size: 11px; }
    QLabel[role="successText"] { color: @success; }
    QLabel[role="warningText"] { color: @warning; }
    QLabel[role="dangerText"] { color: @danger; }
    QLabel[tone="positive"], QLabel[tone="success"] {
        background: @success_soft; color: @success; border-radius: 8px;
        padding: 3px 9px; font-size: 11px; font-weight: 600;
    }
    QLabel[tone="warning"] {
        background: @warning_soft; color: @warning; border-radius: 8px;
        padding: 3px 9px; font-size: 11px; font-weight: 600;
    }
    QLabel[tone="danger"] {
        background: @danger_soft; color: @danger; border-radius: 8px;
        padding: 3px 9px; font-size: 11px; font-weight: 600;
    }
    QLabel[tone="info"] {
        background: @info_soft; color: @info; border-radius: 8px;
        padding: 3px 9px; font-size: 11px; font-weight: 600;
    }
    QLabel[tone="neutral"] {
        background: @surface_alt; color: @muted; border: 1px solid @border;
        border-radius: 8px; padding: 3px 9px; font-size: 11px; font-weight: 600;
    }
    QLabel[tone="demo"] {
        background: #FEF3C7; color: #92400E; border: 1px solid #F6D98A;
        border-radius: 9px; padding: 5px 10px; font-size: 11px; font-weight: 700;
    }
    QPushButton {
        background: @surface;
        border: 1px solid @border_strong;
        border-radius: 9px;
        padding: 8px 14px;
        min-height: 20px;
        font-weight: 600;
        color: @text;
    }
    QPushButton:hover { background: @hover; border-color: @border_strong; }
    QPushButton:pressed { background: @surface_alt; }
    QPushButton:focus { outline: none; border-color: @primary; }
    QPushButton[role="primary"] {
        background: @primary; color: @primary_text; border: 1px solid @primary;
    }
    QPushButton[role="primary"]:hover { background: @primary_hover; border-color: @primary_hover; }
    QPushButton[role="primary"]:pressed { background: @primary_pressed; }
    QPushButton[role="primary"]:disabled { background: @border; color: @faint; border-color: @border; }
    QPushButton[role="soft"] {
        background: @primary_soft; color: @primary; border: 1px solid transparent;
    }
    QPushButton[role="soft"]:hover { border-color: @primary; }
    QPushButton[role="danger"] {
        background: @danger; color: #FFFFFF; border: 1px solid @danger;
    }
    QPushButton[role="danger"]:hover { background: #991B1B; }
    QPushButton[role="dangerSoft"] {
        background: @danger_soft; color: @danger; border: 1px solid transparent;
    }
    QPushButton[role="dangerSoft"]:hover { border-color: @danger; }
    QPushButton[role="ghost"] {
        background: transparent; color: @muted; border: 1px solid transparent;
        padding: 7px 10px;
    }
    QPushButton[role="ghost"]:hover { background: @hover; color: @text; }
    QPushButton[role="link"] {
        background: transparent; border: none; color: @primary; padding: 4px 2px;
        font-weight: 600; text-align: left;
    }
    QPushButton[role="link"]:hover { color: @primary_hover; text-decoration: underline; }
    QPushButton#IconButton {
        background: transparent; border: 1px solid transparent; border-radius: 8px;
        padding: 5px;
    }
    QPushButton#IconButton:hover { background: @hover; border-color: @border; }
    QPushButton#NavButton {
        background: transparent; color: @sidebar_muted; border: none;
        border-radius: 9px; padding: 10px 12px; text-align: left;
        font-size: 13px; font-weight: 500; min-height: 22px;
    }
    QPushButton#NavButton:hover { background: @sidebar_hover; color: @sidebar_text; }
    QPushButton#NavButton:checked {
        background: @sidebar_active; color: @sidebar_text; font-weight: 600;
        border-left: 3px solid #48D6A5;
    }
    QPushButton#SegmentButton {
        background: transparent; border: none; border-radius: 7px;
        padding: 7px 13px; color: @muted; font-weight: 600; font-size: 12px;
    }
    QPushButton#SegmentButton:hover { color: @text; }
    QPushButton#SegmentButton:checked { background: @surface; color: @text; border: 1px solid @border; }
    QFrame#SegmentBar {
        background: @surface_alt; border: 1px solid @border; border-radius: 9px;
    }
    QLineEdit, QComboBox, QDateEdit, QDateTimeEdit, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {
        background: @input_bg;
        border: 1px solid @border_strong;
        border-radius: 9px;
        padding: 7px 10px;
        min-height: 21px;
        color: @text;
        selection-background-color: @primary;
        selection-color: @primary_text;
    }
    QLineEdit:hover, QComboBox:hover, QDateEdit:hover, QTextEdit:hover { border-color: @faint; }
    QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
    QTextEdit:focus, QPlainTextEdit:focus {
        border: 1px solid @primary;
    }
    QLineEdit:disabled, QComboBox:disabled, QDateEdit:disabled { background: @surface_alt; color: @faint; }
    QLineEdit[role="search"] {
        background: @surface; border: 1px solid @border; padding-left: 34px; border-radius: 9px;
    }
    QComboBox::drop-down, QDateEdit::drop-down {
        border: none; width: 26px;
    }
    QComboBox QAbstractItemView {
        background: @surface; border: 1px solid @border; border-radius: 8px;
        selection-background-color: @selection; selection-color: @text;
        padding: 4px; outline: none;
    }
    QComboBox QAbstractItemView::item { min-height: 26px; padding-left: 8px; border-radius: 5px; }
    QTextEdit { min-height: 70px; }
    QSpinBox::up-button, QSpinBox::down-button,
    QDoubleSpinBox::up-button, QDoubleSpinBox::down-button { width: 18px; border: none; }
    QCheckBox, QRadioButton { spacing: 8px; color: @text; background: transparent; }
    QCheckBox::indicator, QRadioButton::indicator {
        width: 17px; height: 17px; border: 1.5px solid @border_strong;
        background: @input_bg; border-radius: 4px;
    }
    QRadioButton::indicator { border-radius: 9px; }
    QCheckBox::indicator:checked, QRadioButton::indicator:checked {
        background: @primary; border-color: @primary;
    }
    QTableWidget, QTableView {
        background: transparent;
        border: none;
        outline: none;
        gridline-color: transparent;
        alternate-background-color: @surface_alt;
        selection-background-color: @selection;
        selection-color: @text;
    }
    QTableWidget::item, QTableView::item {
        padding: 6px 8px;
        border-bottom: 1px solid @border;
        color: @text;
    }
    QTableWidget::item:selected, QTableView::item:selected {
        background: @selection; color: @text;
    }
    QHeaderView { background: transparent; }
    QHeaderView::section {
        background: transparent;
        color: @muted;
        border: none;
        border-bottom: 1px solid @border;
        padding: 8px;
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 0.4px;
    }
    QTableCornerButton::section { background: transparent; border: none; }
    QScrollBar:vertical {
        background: transparent; width: 10px; margin: 2px;
    }
    QScrollBar::handle:vertical {
        background: @border_strong; min-height: 30px; border-radius: 4px;
    }
    QScrollBar::handle:vertical:hover { background: @faint; }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
    QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
    QScrollBar::handle:horizontal { background: @border_strong; min-width: 30px; border-radius: 4px; }
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
    QMenu {
        background: @surface; border: 1px solid @border; border-radius: 10px;
        padding: 6px;
    }
    QMenu::item { padding: 8px 24px 8px 12px; border-radius: 6px; color: @text; }
    QMenu::item:selected { background: @selection; }
    QMenu::separator { height: 1px; background: @border; margin: 5px 8px; }
    QToolTip {
        background: @text; color: @surface; border: none; padding: 6px 8px;
        border-radius: 5px; font-size: 11px;
    }
    QMessageBox { background: @surface; }
    QMessageBox QLabel { color: @text; }
    QTabWidget::pane { border: 1px solid @border; border-radius: 10px; background: @surface; top: -1px; }
    QTabBar::tab {
        background: transparent; color: @muted; padding: 9px 15px; border: none;
        border-bottom: 2px solid transparent; font-weight: 600;
    }
    QTabBar::tab:selected { color: @primary; border-bottom: 2px solid @primary; }
    QProgressBar {
        border: none; background: @border; border-radius: 4px; height: 6px; text-align: center;
    }
    QProgressBar::chunk { background: @primary; border-radius: 4px; }
    QSplitter::handle { background: @border; }
    QListWidget {
        background: transparent; border: none; outline: none;
    }
    QListWidget::item { padding: 9px; border-radius: 8px; }
    QListWidget::item:selected { background: @selection; color: @text; }
    QListWidget::item:hover { background: @hover; }
    QStatusBar { background: @surface; color: @muted; border-top: 1px solid @border; }
    QFrame#Sidebar { background: @sidebar; border: none; }
    QFrame#TopBar { background: @surface; border-bottom: 1px solid @border; }
    QFrame#DialogHeader { background: @surface; border: none; }
    QWidget#PageArea { background: @bg; }
    QLabel[role="navSection"] {
        color: @sidebar_muted; font-size: 10px; font-weight: 700;
        letter-spacing: 1px; padding: 7px 10px 2px 10px;
    }
    QPushButton#TopSearch {
        background: @surface_alt; border: 1px solid @border;
        border-radius: 9px; color: @faint; text-align: left;
        padding: 8px 14px; font-weight: 500;
    }
    QPushButton#TopSearch:hover { background: @hover; border-color: @border_strong; }
    QFrame#StatIcon {
        border-radius: 10px;
    }
    QFrame#StatIcon[tone="positive"] { background: @success_soft; }
    QFrame#StatIcon[tone="warning"] { background: @warning_soft; }
    QFrame#StatIcon[tone="danger"] { background: @danger_soft; }
    QFrame#StatIcon[tone="info"] { background: @info_soft; }
    QFrame#StatIcon[tone="neutral"] { background: @primary_soft; }
    QFrame#ErrorBanner {
        background: @danger_soft;
        border: 1px solid @danger;
        border-radius: 9px;
    }
    QLabel#ErrorBannerText { color: @danger; font-size: 12px; }
    QFrame#InfoBanner {
        background: @primary_soft;
        border: 1px solid @border;
        border-radius: 9px;
    }
    QLabel#LogoFallback {
        background: @primary; color: #FFFFFF; border-radius: 12px;
        font-weight: 700; font-size: 14px;
    }
    QLabel#Avatar {
        background: @primary_soft; color: @primary; border-radius: 16px;
        font-weight: 700; font-size: 12px;
    }
    QLabel#SearchHint {
        color: @faint; background: @surface_alt; border: 1px solid @border;
        border-radius: 5px; padding: 1px 5px; font-size: 10px;
    }
    QToolButton { background: transparent; border: none; }
    QRadioButton { spacing: 8px; }
    """
    replacements = {
        "@text": p.text,
        "@muted": p.muted,
        "@faint": p.faint,
        "@border_strong": p.border_strong,
        "@border": p.border,
        "@surface_alt": p.surface_alt,
        "@surface": p.surface,
        "@bg": p.bg,
        "@input_bg": p.input_bg,
        "@primary_soft": p.primary_soft,
        "@primary_hover": p.primary_hover,
        "@primary_pressed": p.primary_pressed,
        "@primary_text": p.primary_text,
        "@primary": p.primary,
        "@success_soft": p.success_soft,
        "@success": p.success,
        "@warning_soft": p.warning_soft,
        "@warning": p.warning,
        "@danger_soft": p.danger_soft,
        "@danger": p.danger,
        "@info_soft": p.info_soft,
        "@info": p.info,
        "@selection": p.selection,
        "@hover": p.hover,
        "@sidebar_active": p.sidebar_active,
        "@sidebar_hover": p.sidebar_hover,
        "@sidebar_text": p.sidebar_text,
        "@sidebar_muted": p.sidebar_muted,
        "@sidebar": p.sidebar,
    }
    for token in sorted(replacements, key=len, reverse=True):
        template = template.replace(token, replacements[token])
    return template
