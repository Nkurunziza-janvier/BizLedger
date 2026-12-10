"""Record a sale, including credit sales and partial payments."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from app.core.constants import PAYMENT_METHODS
from app.core.money import ZERO, decimals_for, format_money, parse_money
from app.services.context import AppContext
from app.services.dto import SaleDetail
from app.ui.components.buttons import make_button
from app.ui.components.inputs import (
    FormField,
    InlineBanner,
    MoneyInput,
    SegmentedControl,
    SelectInput,
)
from app.ui.dialogs.base import BaseDialog
from app.ui.dialogs.line_items import MODE_SALE, LineItemsEditor
from app.ui.dialogs.party_dialog import CustomerDialog


class SaleDialog(BaseDialog):
    def __init__(self, context: AppContext, *, parent: QWidget | None = None) -> None:
        super().__init__(
            "Record a sale",
            "Add products, choose a customer and take payment.",
            width=940,
            height=620,
            min_width=680,
            scrollable=True,
            parent=parent,
        )
        self.context = context
        self.currency = context.business.get_profile().currency  # type: ignore[union-attr]
        self._decimals = decimals_for(self.currency)
        self.created_sale: SaleDetail | None = None

        self.banner = InlineBanner()
        self.body.addWidget(self.banner)

        self.editor = LineItemsEditor(context, mode=MODE_SALE)
        self.editor.totals_changed.connect(self._recalculate)
        self.body.addWidget(self.editor, 1)

        summary = QFrame()
        summary.setObjectName("SoftCard")
        summary_layout = QVBoxLayout(summary)
        summary_layout.setContentsMargins(14, 12, 14, 12)
        summary_layout.setSpacing(10)

        top = QGridLayout()
        top.setHorizontalSpacing(12)
        top.setVerticalSpacing(8)

        self.customer_input = SelectInput()
        self.customer_input.addItem("Walk-in customer", None)
        self._load_customers()
        self.customer_input.currentIndexChanged.connect(self._customer_changed)
        customer_row = QHBoxLayout()
        customer_row.setSpacing(6)
        customer_row.addWidget(self.customer_input, 1)
        add_customer = make_button("New", icon_name="plus", tooltip="Add a new customer")
        add_customer.clicked.connect(self._add_customer)
        customer_row.addWidget(add_customer)
        customer_widget = QWidget()
        customer_widget.setLayout(customer_row)
        customer_widget.layout().setContentsMargins(0, 0, 0, 0)
        self.customer_field = FormField(
            "Customer",
            customer_widget,
            hint="Required when part or all of the sale is unpaid.",
        )
        top.addWidget(self.customer_field, 0, 0)

        self.discount_input = MoneyInput("0")
        self.discount_input.textChanged.connect(self._recalculate)
        self.discount_field = FormField("Discount", self.discount_input)
        top.addWidget(self.discount_field, 0, 1)

        self.method_input = SelectInput()
        self.method_input.addItems(PAYMENT_METHODS)
        self.method_field = FormField("Payment method", self.method_input)
        top.addWidget(self.method_field, 0, 2)
        top.setColumnStretch(0, 2)
        top.setColumnStretch(1, 1)
        top.setColumnStretch(2, 1)
        summary_layout.addLayout(top)

        totals_row = QHBoxLayout()
        totals_row.setSpacing(16)
        self.subtotal_label = QLabel("Subtotal  0")
        self.subtotal_label.setProperty("role", "muted")
        totals_row.addWidget(self.subtotal_label)
        self.discount_label = QLabel("Discount  0")
        self.discount_label.setProperty("role", "muted")
        totals_row.addWidget(self.discount_label)
        totals_row.addStretch(1)
        total_caption = QLabel("TOTAL")
        total_caption.setProperty("role", "kpiLabel")
        totals_row.addWidget(total_caption)
        self.total_label = QLabel(format_money(ZERO, self.currency))
        self.total_label.setStyleSheet("font-size: 20px; font-weight: 700;")
        totals_row.addWidget(self.total_label)
        summary_layout.addLayout(totals_row)

        pay_row = QHBoxLayout()
        pay_row.setSpacing(10)
        self.payment_mode = SegmentedControl(
            [
                ("full", "Paid in full"),
                ("partial", "Partial payment"),
                ("credit", "On credit (0)"),
            ]
        )
        self.payment_mode.changed.connect(self._payment_mode_changed)
        pay_row.addWidget(self.payment_mode)

        amount_caption = QLabel("Amount paid")
        amount_caption.setProperty("role", "fieldLabel")
        pay_row.addWidget(amount_caption)

        self.amount_input = MoneyInput("0")
        self.amount_input.setFixedWidth(138)
        self.amount_input.setEnabled(False)
        self.amount_input.textChanged.connect(self._update_balance)
        pay_row.addWidget(self.amount_input)

        self.balance_label = QLabel("Balance  0")
        self.balance_label.setProperty("role", "muted")
        pay_row.addWidget(self.balance_label)
        pay_row.addStretch(1)

        self.note_input = QLineEdit()
        self.note_input.setPlaceholderText("Optional note for this sale")
        self.note_input.setMinimumWidth(170)
        self.note_input.setMinimumHeight(36)
        pay_row.addWidget(self.note_input)
        summary_layout.addLayout(pay_row)
        self.body.addWidget(summary)

        cancel = make_button("Cancel")
        cancel.clicked.connect(self.reject)
        self.save_button = make_button("Complete sale", role="primary", icon_name="check")
        self.save_button.clicked.connect(self._save)
        self.add_footer(cancel)
        self.add_footer(self.save_button)
        self._recalculate()

    def _format_input(self, value: Decimal) -> str:
        return f"{value:.{self._decimals}f}"

    def _load_customers(self) -> None:
        current = self.customer_input.currentData()
        self.customer_input.blockSignals(True)
        self.customer_input.clear()
        self.customer_input.addItem("Walk-in customer", None)
        for customer in self.context.customers.list_customers(page_size=500).items:
            self.customer_input.addItem(customer.name, customer.id)
        index = self.customer_input.findData(current)
        self.customer_input.setCurrentIndex(index if index >= 0 else 0)
        self.customer_input.blockSignals(False)

    def _add_customer(self) -> None:
        dialog = CustomerDialog(self.context, parent=self)
        if dialog.exec():
            self._load_customers()
            if dialog.saved_id is not None:
                index = self.customer_input.findData(dialog.saved_id)
                if index >= 0:
                    self.customer_input.setCurrentIndex(index)
                    self.customer_field.clear_error()

    def _customer_changed(self) -> None:
        if self.customer_input.currentData() is not None:
            self.customer_field.clear_error()
        self._update_balance()

    def _discount(self) -> Decimal:
        try:
            return parse_money(self.discount_input.text(), allow_blank=True)
        except ValueError:
            return ZERO

    def _total(self) -> Decimal:
        total = self.editor.subtotal - self._discount()
        return total if total > ZERO else ZERO

    def _recalculate(self) -> None:
        discount = self._discount()
        total = self._total()
        self.subtotal_label.setText(
            f"Subtotal  {format_money(self.editor.subtotal, self.currency)}"
        )
        self.discount_label.setText(f"Discount  {format_money(discount, self.currency)}")
        self.total_label.setText(format_money(total, self.currency))
        mode = self.payment_mode.current
        if mode == "full":
            self.amount_input.setText(self._format_input(total))
        elif mode == "credit":
            self.amount_input.setText(self._format_input(ZERO))
        self._update_balance()

    def _payment_mode_changed(self, mode: str) -> None:
        if mode == "full":
            self.amount_input.setEnabled(False)
            self.amount_input.setText(self._format_input(self._total()))
        elif mode == "credit":
            self.amount_input.setEnabled(False)
            self.amount_input.setText(self._format_input(ZERO))
        else:
            self.amount_input.setEnabled(True)
            # Clear full total so typing a small partial payment is immediate
            current = self._parse_paid_safe()
            if current >= self._total():
                self.amount_input.clear()
            self.amount_input.setFocus()
            self.amount_input.selectAll()
        self._update_balance()

    def _parse_paid_safe(self) -> Decimal:
        try:
            return parse_money(self.amount_input.text(), allow_blank=True)
        except ValueError:
            return ZERO

    def _update_balance(self) -> None:
        paid = max(self._parse_paid_safe(), ZERO)
        balance = max(self._total() - paid, ZERO)
        if balance > ZERO:
            self.balance_label.setText(f"Balance  {format_money(balance, self.currency)}")
            self.balance_label.setProperty("role", "dangerText")
        else:
            self.balance_label.setText("Paid in full")
            self.balance_label.setProperty("role", "successText")
        self.balance_label.style().unpolish(self.balance_label)
        self.balance_label.style().polish(self.balance_label)

        if balance > ZERO and self.customer_input.currentData() is None:
            self.customer_field.set_hint("Select a customer to track this unpaid balance.")
        else:
            self.customer_field.set_hint("Required when part or all of the sale is unpaid.")

    def _save(self) -> None:
        self.banner.clear()
        self.customer_field.clear_error()
        self.discount_field.clear_error()

        if not self.editor.rows:
            self.banner.show_message("Add at least one product to the sale.")
            return
        try:
            discount = parse_money(self.discount_input.text(), allow_blank=True)
        except ValueError as exc:
            self.discount_field.set_error(str(exc))
            return
        if discount < ZERO:
            self.discount_field.set_error("Discount cannot be negative.")
            return
        if discount > self.editor.subtotal:
            self.discount_field.set_error("The discount cannot be more than the subtotal.")
            return
        try:
            paid = parse_money(self.amount_input.text(), allow_blank=True)
        except ValueError as exc:
            self.banner.show_message(str(exc))
            self.amount_input.setFocus()
            return
        if paid < ZERO:
            self.banner.show_message("Amount paid cannot be negative.")
            self.amount_input.setFocus()
            return
        total = self._total()
        if paid > total:
            self.banner.show_message("Amount paid cannot be more than the sale total.")
            self.amount_input.setFocus()
            return
        if total - paid > ZERO and self.customer_input.currentData() is None:
            self.customer_field.set_error(
                "Choose a customer for an unpaid or partial-payment sale."
            )
            self.banner.show_message(
                "Choose a customer when part or all of the sale is not paid."
            )
            self.customer_input.setFocus()
            return
        payload = {
            "customer_id": self.customer_input.currentData(),
            "items": self.editor.items_payload(),
            "discount": discount,
            "payment_method": self.method_input.currentText(),
            "amount_paid": paid,
            "notes": self.note_input.text().strip(),
        }
        self.save_button.setEnabled(False)
        try:
            self.created_sale = self.context.sales.create_sale(payload)
        except Exception as exc:  # noqa: BLE001
            self.banner.show_message(str(exc))
            self.save_button.setEnabled(True)
            return
        self.accept()
