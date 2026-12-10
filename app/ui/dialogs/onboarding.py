"""First-run onboarding wizard: welcome, business details, ready."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from app.core.constants import BUSINESS_TYPES, CURRENCIES
from app.services.context import AppContext
from app.ui.components.inputs import FormField, InlineBanner
from app.ui.icons import logo_pixmap


class OnboardingWizard(QWizard):
    def __init__(self, context: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.context = context
        self.completed = False
        self.setWindowTitle("Welcome to BizLedger")
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setOption(QWizard.WizardOption.NoBackButtonOnStartPage, True)
        self.setOption(QWizard.WizardOption.HaveHelpButton, False)
        self.setOption(QWizard.WizardOption.NoCancelButton, False)
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            self.resize(min(640, max(480, avail.width() - 48)), min(560, max(440, avail.height() - 48)))
        else:
            self.resize(640, 560)
        self.setButtonText(QWizard.WizardButton.NextButton, "Continue")
        self.setButtonText(QWizard.WizardButton.FinishButton, "Open Dashboard")
        self.setButtonText(QWizard.WizardButton.CancelButton, "Exit")
        self.setPixmap(QWizard.WizardPixmap.LogoPixmap, logo_pixmap(52))
        self.setPixmap(QWizard.WizardPixmap.BackgroundPixmap, logo_pixmap(1))

        self.welcome_page = self._build_welcome()
        self.details_page = self._build_details()
        self.ready_page = self._build_ready()
        self.setPage(1, self.welcome_page)
        self.setPage(2, self.details_page)
        self.setPage(3, self.ready_page)
        self.currentIdChanged.connect(self._page_changed)
        self._page_changed(1)

    # ------------------------------------------------------------------ pages
    def _build_welcome(self) -> QWizardPage:
        page = QWizardPage()
        page.setTitle("Welcome to BizLedger")
        page.setSubTitle("Take control of your business finances — completely offline.")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 14, 0, 0)
        layout.setSpacing(14)

        badge = QLabel()
        badge.setPixmap(logo_pixmap(64))
        layout.addWidget(badge)
        headline = QLabel("Know your sales. Know your expenses.\nKnow your debts. Know your profit.")
        headline.setStyleSheet("font-size: 20px; font-weight: 700;")
        headline.setWordWrap(True)
        layout.addWidget(headline)
        body = QLabel(
            "BizLedger keeps your business records on this computer. "
            "There is no account to create and no internet connection required.\n\n"
            "We will set up your business in two short steps."
        )
        body.setProperty("role", "muted")
        body.setWordWrap(True)
        layout.addWidget(body)
        layout.addStretch(1)

        self.demo_checkbox = QCheckBox("Explore with sample data")
        self.demo_checkbox.setToolTip("Loads a demo clothing shop so you can try every screen.")
        self.demo_checkbox.toggled.connect(self._demo_toggled)
        layout.addWidget(self.demo_checkbox)
        demo_hint = QLabel(
            "Sample data is clearly marked as a demo and can be removed from Settings."
        )
        demo_hint.setProperty("role", "faint")
        demo_hint.setWordWrap(True)
        layout.addWidget(demo_hint)
        return page

    def _build_details(self) -> QWizardPage:
        page = QWizardPage()
        page.setTitle("Tell us about your business")
        page.setSubTitle("This information appears on your receipts and reports.")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 14, 0, 0)
        layout.setSpacing(12)
        self.details_banner = InlineBanner()
        layout.addWidget(self.details_banner)

        self.demo_notice = QLabel(
            "Sample mode is on. BizLedger will create a ready-to-explore demo business."
        )
        self.demo_notice.setProperty("tone", "warning")
        self.demo_notice.setWordWrap(True)
        self.demo_notice.setVisible(False)
        layout.addWidget(self.demo_notice)

        form = QGridLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Kigali Fashion Store")
        self.name_field = FormField("Business name", self.name_input, required=True)
        self.owner_input = QLineEdit()
        self.owner_input.setPlaceholderText("Your name")
        self.owner_field = FormField("Owner name", self.owner_input)

        self.type_input = QComboBox()
        self.type_input.addItems(BUSINESS_TYPES)
        self.type_input.setMinimumHeight(38)
        self.type_field = FormField("Business type", self.type_input)

        self.currency_input = QComboBox()
        for code, info in CURRENCIES.items():
            self.currency_input.addItem(f"{code} — {info['name']}", code)
        self.currency_field = FormField("Currency", self.currency_input)

        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("e.g. 0788 123 456")
        self.phone_field = FormField("Phone number", self.phone_input)

        self.address_input = QLineEdit()
        self.address_input.setPlaceholderText("Street, area, city")
        self.address_field = FormField("Business address", self.address_input)

        form.addWidget(self.name_field, 0, 0, 1, 2)
        form.addWidget(self.owner_field, 1, 0)
        form.addWidget(self.type_field, 1, 1)
        form.addWidget(self.currency_field, 2, 0)
        form.addWidget(self.phone_field, 2, 1)
        form.addWidget(self.address_field, 3, 0, 1, 2)
        layout.addLayout(form)
        layout.addStretch(1)
        return page

    def _build_ready(self) -> QWizardPage:
        page = QWizardPage()
        page.setTitle("Your business is ready")
        page.setSubTitle("Start by adding a product, recording a sale, or adding an expense.")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 20, 0, 0)
        layout.setSpacing(14)
        bubble = QLabel()
        bubble.setPixmap(logo_pixmap(56))
        layout.addWidget(bubble)
        self.ready_summary = QLabel("")
        self.ready_summary.setStyleSheet("font-size: 18px; font-weight: 700;")
        self.ready_summary.setWordWrap(True)
        layout.addWidget(self.ready_summary)
        checklist = QLabel(
            "✓ Your data stays on this computer\n"
            "✓ Back up from Settings whenever you like\n"
            "✓ Create PDF receipts for your customers\n"
            "✓ Export reports to Excel"
        )
        checklist.setProperty("role", "muted")
        layout.addWidget(checklist)
        layout.addStretch(1)
        return page

    # --------------------------------------------------------------- behaviour
    def _demo_toggled(self, checked: bool) -> None:
        self.demo_notice.setVisible(checked)
        for widget in (
            self.name_input,
            self.owner_input,
            self.type_input,
            self.currency_input,
            self.phone_input,
            self.address_input,
        ):
            widget.setEnabled(not checked)
        if not checked and not self.name_input.text().strip():
            self.name_input.setFocus()

    def _page_changed(self, page_id: int) -> None:
        if page_id == 2:
            if self.demo_checkbox.isChecked():
                self.demo_notice.setVisible(True)
            else:
                self.name_input.setFocus()
        elif page_id == 3:
            name = "Kigali Fashion Store" if self.demo_checkbox.isChecked() else self.name_input.text().strip()
            self.ready_summary.setText(f"{name or 'Your business'} is ready.")

    def validateCurrentPage(self) -> bool:  # noqa: N802
        if self.currentId() != 2:
            return True
        self.details_banner.clear()
        if self.demo_checkbox.isChecked():
            return True
        if not self.name_input.text().strip():
            self.name_field.set_error("Enter your business name.")
            self.name_input.setFocus()
            return False
        self.name_field.clear_error()
        return True

    def accept(self) -> None:
        if self.currentId() != 3:
            super().accept()
            return
        try:
            if self.demo_checkbox.isChecked():
                self.context.demo.seed()
            else:
                self.context.business.create_business(
                    {
                        "name": self.name_input.text().strip(),
                        "business_type": self.type_input.currentText(),
                        "currency": self.currency_input.currentData(),
                        "owner_name": self.owner_input.text().strip(),
                        "phone": self.phone_input.text().strip(),
                        "address": self.address_input.text().strip(),
                    }
                )
        except Exception as exc:  # noqa: BLE001
            self.details_banner.show_message(str(exc))
            self.setCurrentId(2)
            return
        self.completed = True
        super().accept()
