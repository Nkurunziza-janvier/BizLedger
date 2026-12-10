"""Record a customer receipt or a supplier payment."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from PySide6.QtCore import QDate
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QLineEdit, QWidget

from app.core.constants import PAYMENT_METHODS
from app.core.money import ZERO, decimals_for, format_money, money, parse_money
from app.services.context import AppContext
from app.services.dto import CustomerRow, SupplierRow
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
        self._decimals = decimals_for(self.currency)

        self._target_label = "Outstanding balance"
        self._target_balance = money(record.outstanding)
        if self.is_customer and sale_id is not None:
            sale = context.sales.get_sale_detail(sale_id)
            self._target_label = f"Balance on sale {sale.receipt_number}"
            self._target_balance = money(sale.balance)
        elif not self.is_customer and purchase_id is not None:
            purchase = context.purchases.get_detail(purchase_id)
            self._target_label = f"Balance on purchase {purchase.purchase_number}"
            self._target_balance = money(purchase.balance)

        title = "Record customer payment" if self.is_customer else "Pay supplier"
        subtitle = (
            f"Money received from {record.name}."
            if self.is_customer
            else f"Money paid to {record.name}."
        )
        super().__init__(title, subtitle, width=500, scrollable=True, parent=parent)

        self.banner = InlineBanner()
        self.body.addWidget(self.banner)

        self.balance_label = QLabel(
            f"{self._target_label}: {format_money(self._target_balance, self.currency)}"
        )
        self.balance_label.setProperty("role", "sectionTitle")
        self.body.addWidget(self.balance_label)

        if (sale_id is not None or purchase_id is not None) and record.outstanding > self._target_balance:
            total_note = QLabel(
                f"Customer total across all unpaid sales: "
                f"{format_money(record.outstanding, self.currency)}"
                if self.is_customer
                else f"Supplier total across all unpaid purchases: "
                f"{format_money(record.outstanding, self.currency)}"
            )
            total_note.setProperty("role", "muted")
            self.body.addWidget(total_note)

        form = QGridLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(12)

        self.amount_input = MoneyInput("0")
        if self._target_balance > ZERO:
            self.amount_input.setText(self._format_input(self._target_balance))

        quick_row = QHBoxLayout()
        quick_row.setContentsMargins(0, 0, 0, 0)
        quick_row.setSpacing(6)
        quick_row.addWidget(self.amount_input, 1)
        half_btn = make_button("Half", role="soft")
        half_btn.setToolTip("Fill half of the remaining balance")
        half_btn.clicked.connect(self._fill_half)
        full_btn = make_button("Full", role="soft")
        full_btn.setToolTip("Fill the full remaining balance")
        full_btn.clicked.connect(self._fill_full)
        quick_row.addWidget(half_btn)
        quick_row.addWidget(full_btn)
        amount_wrap = QWidget()
        amount_wrap.setLayout(quick_row)

        self.amount_field = FormField(
            "Amount",
            amount_wrap,
            required=True,
            hint="Enter the exact amount received (partial payments are supported).",
        )
        # Ensure invalid border highlighting targets the line edit cleanly
        self.amount_field.field = self.amount_input

        self.method_input = SelectInput()
        self.method_input.addItems(PAYMENT_METHODS)
        self.method_field = FormField("Payment method", self.method_input)

        self.date_input = DateInput(value=QDate.currentDate())
        self.date_field = FormField("Date", self.date_input)

        form.addWidget(self.amount_field, 0, 0, 1, 2)
        form.addWidget(self.method_field, 1, 0)
        form.addWidget(self.date_field, 1, 1)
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

    def _format_input(self, value: Decimal) -> str:
        return f"{value:.{self._decimals}f}"

    def _fill_full(self) -> None:
        self.amount_input.setText(self._format_input(self._target_balance))
        self.amount_input.setFocus()

    def _fill_half(self) -> None:
        half = money(self._target_balance / Decimal("2"))
        if half <= ZERO:
            half = self._target_balance
        self.amount_input.setText(self._format_input(half))
        self.amount_input.setFocus()

    def _update_preview(self) -> None:
        try:
            amount = parse_money(self.amount_input.text(), allow_blank=True)
        except ValueError:
            self.preview.setText("Enter a valid amount.")
            return
        if amount <= ZERO:
            self.preview.setText("")
            return
        remaining = self._target_balance - amount
        if remaining < ZERO:
            self.preview.setText("This is more than the remaining balance.")
            self.preview.setProperty("role", "error")
        elif remaining == ZERO:
            self.preview.setText("This clears the remaining balance in full.")
            self.preview.setProperty("role", "successText")
        else:
            self.preview.setText(
                f"Remaining balance after payment: {format_money(remaining, self.currency)}"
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
            self.amount_input.setFocus()
            return
        if amount <= ZERO:
            self.amount_field.set_error("Enter an amount greater than zero.")
            self.amount_input.setFocus()
            return
        if amount > self._target_balance:
            self.amount_field.set_error(
                f"Cannot exceed the remaining balance ({format_money(self._target_balance, self.currency)})."
            )
            self.amount_input.setFocus()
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
