"""Record a customer receipt or a supplier payment."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QLineEdit, QWidget

from app.core.constants import PAYMENT_METHODS
from app.core.money import format_money, parse_money
from app.services.context import AppContext
from app.services.dto import CustomerRow, SupplierRow
from app.ui.common import show_info
from app.ui.components.buttons import make_button
from app.ui.components.inputs import DateInput, FormField, InlineBanner, MoneyInput, SelectInput
from app.ui.dialogs.base import BaseDialog


class PaymentDialog(BaseDialog):
    def __init__(
        self,
        context: AppContext,
        *,
        customer: CustomerRow | None = None,
        supplier: SupplierRow | None = None,
        sale_id: int | None = None,
        purchase_id: int | None = None,
        parent: QWidget | None = None,
    ) -> None:
        self.is_customer = customer is not None
        record = customer or supplier
        assert record is not None
        self.context = context
        self.record = record
        self.sale_id = sale_id
        self.purchase_id = purchase_id
        self.currency = context.business.get_profile().currency  # type: ignore[union-attr]

        title = "Record customer payment" if self.is_customer else "Pay supplier"
        subtitle = (
            f"Money received from {record.name}."
            if self.is_customer
            else f"Money paid to {record.name}."
        )
        super().__init__(title, subtitle, width=480, parent=parent)

        self.banner = InlineBanner()
        self.body.addWidget(self.banner)

        self.balance_label = QLabel(
            f"Outstanding balance: {format_money(record.outstanding, self.currency)}"
        )
        self.balance_label.setProperty("role", "sectionTitle")
        self.body.addWidget(self.balance_label)

        form = QGridLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(12)

        self.amount_input = MoneyInput("0")
        if record.outstanding > 0:
            self.amount_input.setText(f"{record.outstanding:.0f}")
        self.amount_field = FormField(
            "Amount",
            self.amount_input,
            required=True,
            hint="You can record a partial payment.",
        )

        self.method_input = SelectInput()
        self.method_input.addItems(PAYMENT_METHODS)
        self.method_field = FormField("Payment method", self.method_input)

        self.date_input = DateInput(value=QDate.currentDate())
        self.date_field = FormField("Date", self.date_input)

        form.addWidget(self.amount_field, 0, 0)
        form.addWidget(self.method_field, 0, 1)
        form.addWidget(self.date_field, 1, 0, 1, 2)
        self.body.addLayout(form)

        self.note_input = QLineEdit()
        self.note_input.setPlaceholderText("Optional reference or note")
        self.note_field = FormField("Note", self.note_input)
        self.body.addWidget(self.note_field)

        self.preview = QLabel("")
        self.preview.setProperty("role", "muted")
        self.preview.setWordWrap(True)
        self.body.addWidget(self.preview)
        self.amount_input.textChanged.connect(self._update_preview)
        self._update_preview()

        cancel = make_button("Cancel")
        cancel.clicked.connect(self.reject)
        self.save_button = make_button(
            "Record payment", role="primary", icon_name="check"
        )
        self.save_button.clicked.connect(self._save)
        self.add_footer(cancel)
        self.add_footer(self.save_button)
        self.amount_input.setFocus()
        self.amount_input.selectAll()

    def _update_preview(self) -> None:
        try:
            amount = parse_money(self.amount_input.text(), allow_blank=True)
        except ValueError:
            self.preview.setText("Enter a valid amount.")
            return
        if amount <= 0:
            self.preview.setText("")
            return
        remaining = self.record.outstanding - amount
        if remaining < 0:
            self.preview.setText("This is more than the outstanding balance.")
            self.preview.setProperty("role", "error")
        else:
            self.preview.setText(
                f"New outstanding balance: {format_money(remaining, self.currency)}"
            )
            self.preview.setProperty("role", "muted")
        self.preview.style().unpolish(self.preview)
        self.preview.style().polish(self.preview)

    def _save(self) -> None:
        self.banner.clear()
        self.amount_field.clear_error()
        try:
            amount = parse_money(self.amount_input.text())
        except ValueError as exc:
            self.amount_field.set_error(str(exc))
            return
        if amount <= 0:
            self.amount_field.set_error("Enter an amount greater than zero.")
            return
        date_value = self.date_input.date().toPython()
        payload = {
            "amount": amount,
            "payment_method": self.method_input.currentText(),
            "payment_date": datetime.combine(date_value, datetime.now().time().replace(microsecond=0)),
            "notes": self.note_input.text().strip(),
            "sale_id": self.sale_id,
            "purchase_id": self.purchase_id,
        }
        self.save_button.setEnabled(False)
        try:
            if self.is_customer:
                self.context.customers.record_payment(self.record.id, payload)
            else:
                self.context.suppliers.record_payment(self.record.id, payload)
        except Exception as exc:  # noqa: BLE001
            self.banner.show_message(str(exc))
            self.save_button.setEnabled(True)
            return
        self.accept()
