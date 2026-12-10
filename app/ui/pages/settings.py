"""Business, appearance, receipt and data-safety settings."""

from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QProcess, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app import APP_NAME, __version__
from app.core.constants import BUSINESS_TYPES, CURRENCIES, RECEIPT_SIZES
from app.services.context import AppContext
from app.ui.common import (
    ask_open_file,
    ask_save_file,
    confirm,
    open_folder,
    open_path,
    show_error,
    show_info,
)
from app.ui.components.buttons import make_button
from app.ui.components.cards import Card
from app.ui.components.inputs import FormField, InlineBanner, SegmentedControl, SelectInput
from app.ui.components.page import SectionHeader
from app.ui.pages.base import PageBase
from app.ui.theme import Palette


def _format_size(size: int) -> str:
    """Human readable file size for the database summary."""
    value = float(max(0, size))
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


class SettingsPage(PageBase):
    def __init__(self, context, *, palette: Palette, window=None, parent=None) -> None:
        super().__init__(context, palette=palette, window=window, parent=parent)
        self.header.title_label.setText("Settings")
        self.header.set_subtitle("Business details, appearance and the safety of your data.")
        self._logo_path: str | None = None
        self.banner = InlineBanner()
        self.banner.setVisible(False)
        self.layout.addWidget(self.banner)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setObjectName("PageScroll")
        content = QWidget()
        content.setObjectName("ScrollContent")
        self.content = QVBoxLayout(content)
        self.content.setContentsMargins(0, 0, 6, 8)
        self.content.setSpacing(14)
        scroll.setWidget(content)
        self.layout.addWidget(scroll, 1)

        self._build_business_card()
        self._build_receipt_card()
        self._build_appearance_card()
        self._build_data_card()
        self._build_about_card()
        self.content.addStretch(1)
        self.refresh()

    # --------------------------------------------------------------- business
    def _build_business_card(self) -> None:
        card = Card(padding=18, spacing=12)
        card.content.addWidget(SectionHeader("Business details", "Shown on receipts, reports and dashboards."))
        self.business_banner = InlineBanner()
        card.content.addWidget(self.business_banner)
        form = QGridLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)

        self.name_input = QLineEdit()
        self.name_field = FormField("Business name", self.name_input, required=True)
        self.owner_input = QLineEdit()
        self.owner_field = FormField("Owner name", self.owner_input)
        self.type_input = SelectInput()
        self.type_input.addItems(BUSINESS_TYPES)
        self.type_field = FormField("Business type", self.type_input)
        self.currency_input = SelectInput()
        for code, info in CURRENCIES.items():
            self.currency_input.addItem(f"{code} — {info['name']}", code)
        self.currency_field = FormField("Currency", self.currency_input)
        self.phone_input = QLineEdit()
        self.phone_field = FormField("Phone", self.phone_input)
        self.address_input = QLineEdit()
        self.address_field = FormField("Address", self.address_input)

        form.addWidget(self.name_field, 0, 0)
        form.addWidget(self.owner_field, 0, 1)
        form.addWidget(self.type_field, 1, 0)
        form.addWidget(self.currency_field, 1, 1)
        form.addWidget(self.phone_field, 2, 0)
        form.addWidget(self.address_field, 2, 1)

        logo_row = QHBoxLayout()
        logo_row.setSpacing(8)
        self.logo_label = QLabel("No logo")
        self.logo_label.setProperty("role", "muted")
        choose_logo = make_button("Choose logo", icon_name="image")
        choose_logo.clicked.connect(self._choose_logo)
        clear_logo = make_button("Remove", role="ghost")
        clear_logo.clicked.connect(self._clear_logo)
        logo_row.addWidget(self.logo_label, 1)
        logo_row.addWidget(choose_logo)
        logo_row.addWidget(clear_logo)
        logo_widget = QWidget()
        logo_widget.setLayout(logo_row)
        logo_widget.layout().setContentsMargins(0, 0, 0, 0)
        form.addWidget(FormField("Logo", logo_widget, hint="PNG or JPG. Used on PDF receipts."), 3, 0, 1, 2)
        card.content.addLayout(form)

        save = make_button("Save business details", role="primary", icon_name="check")
        save.clicked.connect(self._save_business)
        card.content.addWidget(save, alignment=Qt.AlignmentFlag.AlignRight)
        self.content.addWidget(card)

    def _choose_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a business logo", "", "Images (*.png *.jpg *.jpeg *.bmp *.gif)"
        )
        if not path:
            return
        self._logo_path = path
        self.logo_label.setText(Path(path).name)

    def _clear_logo(self) -> None:
        self._logo_path = ""
        self.logo_label.setText("No logo")

    def _save_business(self) -> None:
        self.business_banner.clear()
        self.name_field.clear_error()
        profile = self.context.business.get_profile()
        if not profile:
            show_error(self, "The business profile could not be found.")
            return
        if not self.name_input.text().strip():
            self.name_field.set_error("Enter the business name.")
            return
        logo_path = profile.logo_path if self._logo_path is None else self._logo_path
        if self._logo_path and Path(self._logo_path).is_file():
            suffix = Path(self._logo_path).suffix.lower() or ".png"
            target = self.context.paths.attachments_dir / f"logo{suffix}"
            try:
                shutil.copy2(self._logo_path, target)
                logo_path = str(target)
            except OSError as exc:
                show_error(self, exc, title="Could not save the logo")
                return
        try:
            self.context.business.update_business(
                {
                    "name": self.name_input.text().strip(),
                    "business_type": self.type_input.currentText(),
                    "currency": self.currency_input.currentData(),
                    "owner_name": self.owner_input.text().strip(),
                    "phone": self.phone_input.text().strip(),
                    "address": self.address_input.text().strip(),
                    "logo_path": logo_path or None,
                    "receipt_footer": self.footer_input.toPlainText().strip()
                    or "Thank you for your business.",
                    "receipt_size": self.size_input.currentText(),
                }
            )
        except Exception as exc:  # noqa: BLE001
            self.business_banner.show_message(str(exc))
            return
        self._logo_path = None
        self.currency = self.context.business.get_profile().currency  # type: ignore[union-attr]
        self.refresh()
        if self.window and hasattr(self.window, "refresh_chrome"):
            self.window.refresh_chrome()
        self.notify("Business details saved")

    # ---------------------------------------------------------------- receipt
    def _build_receipt_card(self) -> None:
        card = Card(padding=18, spacing=12)
        card.content.addWidget(SectionHeader("Receipts", "Choose how printed and PDF receipts look."))
        row = QHBoxLayout()
        row.setSpacing(16)
        self.size_input = SelectInput()
        self.size_input.addItems(RECEIPT_SIZES)
        self.size_field = FormField("Receipt size", self.size_input, hint="A4 for normal printing, 80mm for receipt printers.")
        row.addWidget(self.size_field, 1)
        row.addStretch(2)
        card.content.addLayout(row)
        self.footer_input = QPlainTextEdit()
        self.footer_input.setFixedHeight(64)
        self.footer_input.setPlaceholderText("Thank you for your business.")
        self.footer_field = FormField("Footer message", self.footer_input)
        card.content.addWidget(self.footer_field)
        save = make_button("Save receipt settings", icon_name="check")
        save.clicked.connect(self._save_business)
        card.content.addWidget(save, alignment=Qt.AlignmentFlag.AlignRight)
        self.content.addWidget(card)

    # ------------------------------------------------------------- appearance
    def _build_appearance_card(self) -> None:
        card = Card(padding=18, spacing=12)
        card.content.addWidget(SectionHeader("Appearance", "Choose a comfortable look for your workspace."))
        row = QHBoxLayout()
        row.setSpacing(12)
        self.theme_control = SegmentedControl([("light", "Light mode"), ("dark", "Dark mode")])
        self.theme_control.changed.connect(self._theme_changed)
        row.addWidget(self.theme_control)
        hint = QLabel("Your choice is remembered on this computer.")
        hint.setProperty("role", "muted")
        row.addWidget(hint)
        row.addStretch(1)
        card.content.addLayout(row)

        language_row = QHBoxLayout()
        language_row.setSpacing(12)
        self.language_input = SelectInput()
        self.language_input.addItem("English", "en")
        self.language_input.addItem("Kinyarwanda", "rw")
        self.language_input.currentIndexChanged.connect(self._language_changed)
        self.language_field = FormField("Language", self.language_input)
        language_row.addWidget(self.language_field)
        language_hint = QLabel("Choose the language used throughout BizLedger.")
        language_hint.setProperty("role", "muted")
        language_row.addWidget(language_hint, 1)
        card.content.addLayout(language_row)
        self.content.addWidget(card)

    def _theme_changed(self, mode: str) -> None:
        self.context.business.set_setting("theme", mode)
        if self.window and hasattr(self.window, "apply_theme"):
            self.window.apply_theme(mode)

    def _language_changed(self, _index: int) -> None:
        manager = getattr(self.window, "language_manager", None)
        if manager is not None:
            language = self.language_input.currentData()
            if language:
                manager.set_language(str(language))

    # ------------------------------------------------------------------ data
    def _build_data_card(self) -> None:
        card = Card(padding=18, spacing=12)
        card.content.addWidget(
            SectionHeader("Data safety", "Back up regularly. Your database never leaves this computer unless you choose.")
        )
        self.auto_backup = QCheckBox("Create an automatic local backup once a day")
        self.auto_backup.toggled.connect(self._auto_backup_changed)
        card.content.addWidget(self.auto_backup)

        info = QLabel("")
        info.setProperty("role", "muted")
        info.setWordWrap(True)
        self.db_info = info
        card.content.addWidget(info)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        backup = make_button("Back up now", role="primary", icon_name="download")
        backup.clicked.connect(self._backup_now)
        restore = make_button("Restore backup", icon_name="refresh")
        restore.clicked.connect(self._restore)
        folder = make_button("Open data folder", icon_name="external")
        folder.clicked.connect(lambda: open_folder(self.context.paths.root))
        backups = make_button("Open backups folder", icon_name="archive")
        backups.clicked.connect(lambda: open_folder(self.context.paths.backups_dir))
        for button in (backup, restore, folder, backups):
            buttons.addWidget(button)
        buttons.addStretch(1)
        card.content.addLayout(buttons)

        if self.context.business.get_profile() and self.context.business.get_profile().is_demo:  # type: ignore[union-attr]
            demo_row = QHBoxLayout()
            demo_row.setSpacing(8)
            demo_hint = QLabel("This installation contains sample data.")
            demo_hint.setProperty("role", "muted")
            demo_row.addWidget(demo_hint, 1)
            clear = make_button("Remove sample data", role="dangerSoft", icon_name="trash")
            clear.clicked.connect(self._clear_demo)
            demo_row.addWidget(clear)
            card.content.addLayout(demo_row)
        self.content.addWidget(card)

    def _auto_backup_changed(self, checked: bool) -> None:
        self.context.business.set_setting("auto_backup", "true" if checked else "false")

    def _backup_now(self) -> None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M")
        suggested = self.context.paths.backups_dir / f"BizLedger-backup-{stamp}.db"
        path = ask_save_file(
            self,
            "Save a BizLedger backup",
            str(suggested),
            name_filter="BizLedger backups (*.db);;All files (*)",
        )
        if not path:
            return
        if not path.lower().endswith(".db"):
            path += ".db"
        try:
            target = self.context.backup.create_backup(path)
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Backup failed")
            return
        show_info(self, f"Your backup was saved to:\n{target}", title="Backup complete")
        self.refresh()

    def _restore(self) -> None:
        path = ask_open_file(
            self,
            "Choose a BizLedger backup",
            name_filter="BizLedger backups (*.db);;All files (*)",
            start_dir=self.context.paths.backups_dir,
        )
        if not path:
            return
        ok, message = self.context.backup.validate_backup(path)
        if not ok:
            show_error(self, f"This file cannot be restored. {message}", title="Invalid backup")
            return
        if not confirm(
            self,
            "Restore this backup?",
            "Your current data will be replaced by the backup. BizLedger will first "
            "keep a safety copy, then restart. Do not continue unless you are sure.",
            accept_text="Restore and restart",
        ):
            return
        try:
            safety = self.context.backup.restore_backup(path)
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Restore failed")
            return
        show_info(
            self,
            f"Restore complete. A safety copy of your previous data is at:\n{safety}\n\n"
            "BizLedger will now restart.",
            title="Restore complete",
        )
        self._restart_application()

    def _clear_demo(self) -> None:
        if not confirm(
            self,
            "Remove sample data?",
            "This deletes the demo database and starts BizLedger fresh so you can enter "
            "your real business information. This cannot be undone.",
            accept_text="Delete sample data",
        ):
            return
        try:
            self.context.demo.clear_demo()
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not remove sample data")
            return
        self._restart_application()

    def _restart_application(self) -> None:
        from PySide6.QtWidgets import QApplication

        if getattr(sys, "frozen", False):
            # Keep user arguments such as --data-dir when the packaged app restarts.
            QProcess.startDetached(sys.executable, sys.argv[1:])
        else:
            QProcess.startDetached(sys.executable, sys.argv)
        QApplication.quit()

    # ----------------------------------------------------------------- about
    def _build_about_card(self) -> None:
        card = Card(padding=18, spacing=10)
        card.content.addWidget(SectionHeader(APP_NAME, "Simple business management for small businesses."))
        version = QLabel(f"Version {__version__}  ·  Offline-first  ·  Your data stays on this computer.")
        version.setProperty("role", "muted")
        card.content.addWidget(version)
        links = QHBoxLayout()
        links.setSpacing(8)
        logs = make_button("Open logs folder", icon_name="file")
        logs.clicked.connect(lambda: open_folder(self.context.paths.logs_dir))
        exports = make_button("Open exports folder", icon_name="external")
        exports.clicked.connect(lambda: open_folder(self.context.paths.exports_dir))
        links.addWidget(logs)
        links.addWidget(exports)
        links.addStretch(1)
        card.content.addLayout(links)
        self.content.addWidget(card)

    # ---------------------------------------------------------------- refresh
    def refresh(self) -> None:
        profile = self.context.business.get_profile()
        if not profile:
            return
        self.name_input.setText(profile.name)
        self.owner_input.setText(profile.owner_name)
        index = self.type_input.findText(profile.business_type)
        self.type_input.setCurrentIndex(index if index >= 0 else 0)
        currency_index = self.currency_input.findData(profile.currency)
        self.currency_input.setCurrentIndex(currency_index if currency_index >= 0 else 0)
        self.phone_input.setText(profile.phone)
        self.address_input.setText(profile.address)
        logo_name = Path(profile.logo_path).name if profile.logo_path else "No logo"
        self.logo_label.setText(logo_name)
        self.footer_input.setPlainText(profile.receipt_footer)
        size_index = self.size_input.findText(profile.receipt_size)
        self.size_input.setCurrentIndex(size_index if size_index >= 0 else 0)
        self._logo_path = None
        mode = "dark" if getattr(self.window, "theme_manager", None) and self.window.theme_manager.mode == "dark" else "light"
        self.theme_control.set_current(mode)
        language = self.context.business.get_setting("language", "en")
        language_index = self.language_input.findData(language)
        if language_index >= 0:
            self.language_input.blockSignals(True)
            self.language_input.setCurrentIndex(language_index)
            self.language_input.blockSignals(False)
        self.auto_backup.setChecked(
            self.context.business.get_setting("auto_backup", "true").lower() == "true"
        )
        size = self.context.backup.database_size()
        self.db_info.setText(
            f"Database: {self.context.paths.db_path}\n"
            f"Size: {_format_size(size)}  ·  Backups: {len(self.context.backup.list_local_backups())} local file(s)"
        )
