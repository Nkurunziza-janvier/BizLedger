"""Record stock purchases from a supplier."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from app.core.constants import PAYMENT_METHODS
from app.core.money import ZERO, format_money, parse_money
from app.services.context import AppContext
from app.services.dto import PurchaseDetail
from app.ui.components.buttons import make_button
from app.ui.components.inputs import FormField, InlineBanner, MoneyInput, SelectInput
from app.ui.dialogs.base import BaseDialog
from app.ui.dialogs.line_items import MODE_PURCHASE, LineItemsEditor
from app.ui.dialogs.party_dialog import SupplierDialog


class PurchaseDialog(BaseDialog):
    def __init__(self, context: AppContext, *, parent: QWidget | None = None) -> None:
        super().__init__(
            "Record a purchase",
            "Add stock bought from a supplier. Stock levels update automatically.",
            width=1080,
            parent=parent,
        )
        self.context = context
        self.currency = context.business.get_profile().currency  # type: ignore[union-attr]
        self.created_purchase: PurchaseDetail | None = None
        self.resize(1080, 760)

        self.banner = InlineBanner()
        self.body.addWidget(self.banner)

        self.editor = LineItemsEditor(context, mode=MODE_PURCHASE)
        self.editor.totals_changed.connect(self._recalculate)
        self.body.addWidget(self.editor, 1)

        summary = QFrame()
        summary.setObjectName("SoftCard")
        summary_layout = QVBoxLayout(summary)
        summary_layout.setContentsMargins(16, 14, 16, 14)
        summary_layout.setSpacing(10)

        top = QGridLayout()
        top.setHorizontalSpacing(14)
        top.setVerticalSpacing(8)

        self.supplier_input = SelectInput()
        self._load_suppliers()
        supplier_row = QHBoxLayout()
        supplier_row.setSpacing(6)
        supplier_row.addWidget(self.supplier_input, 1)
        add_supplier = make_button("New", icon_name="plus", tooltip="Add a new supplier")
        add_supplier.clicked.connect(self._add_supplier)
        supplier_row.addWidget(add_supplier)
        supplier_widget = QWidget()
        supplier_widget.setLayout(supplier_row)
        supplier_widget.layout().setContentsMargins(0, 0, 0, 0)
        self.supplier_field = FormField(
            "Supplier", supplier_widget, required=True, hint="Who did you buy from?"
        )
        top.addWidget(self.supplier_field, 0, 0)

        self.discount_input = MoneyInput("0")
        self.discount_input.textChanged.connect(self._recalculate)
        self.discount_field = FormField("Discount", self.discount_input)
        top.addWidget(self.discount_field, 0, 1)

        self.method_input = SelectInput()
        self.method_input.addItems(PAYMENT_METHODS)
        self.method_field = FormField("Payment method", self.method_input)
        top.addWidget(self.method_field, 0, 2)
        summary_layout.addLayout(top)

        totals_row = QHBoxLayout()
        totals_row.setSpacing(18)
        self.subtotal_label = QLabel("Subtotal  0")
        self.subtotal_label.setProperty("role", "muted")
        totals_row.addWidget(self.subtotal_label)
        totals_row.addStretch(1)
        self.total_label = QLabel(format_money(ZERO, self.currency))
        self.total_label.setStyleSheet("font-size: 22px; font-weight: 700;")
        caption = QLabel("TOTAL")
        caption.setProperty("role", "kpiLabel")
        totals_row.addWidget(caption)
        totals_row.addWidget(self.total_label)
        summary_layout.addLayout(totals_row)

        pay_row = QHBoxLayout()
        pay_row.setSpacing(12)
        self.paid_full = QCheckBox("Paid in full")
        self.paid_full.setChecked(True)
        self.paid_full.toggled.connect(self._paid_full_toggled)
        pay_row.addWidget(self.paid_full)
        self.amount_input = MoneyInput("0")
        self.amount_input.setFixedWidth(160)
        self.amount_input.setEnabled(False)
        self.amount_input.textChanged.connect(self._update_balance)
        pay_row.addWidget(self.amount_input)
        self.balance_label = QLabel("Balance  0")
        self.balance_label.setProperty("role", "muted")
        pay_row.addWidget(self.balance_label)
        self.update_cost = QCheckBox("Update product buying prices")
        self.update_cost.setChecked(True)
        pay_row.addWidget(self.update_cost)
        pay_row.addStretch(1)
        self.note_input = QLineEdit()
        self.note_input.setPlaceholderText("Optional note")
        self.note_input.setMinimumWidth(200)
        pay_row.addWidget(self.note_input)
        summary_layout.addLayout(pay_row)
        self.body.addWidget(summary)

        cancel = make_button("Cancel")
        cancel.clicked.connect(self.reject)
        self.save_button = make_button("Save purchase", role="primary", icon_name="check")
        self.save_button.clicked.connect(self._save)
        self.add_footer(cancel)
        self.add_footer(self.save_button)
        self._recalculate()

    def _load_suppliers(self) -> None:
        current = self.supplier_input.currentData()
        self.supplier_input.blockSignals(True)
        self.supplier_input.clear()
        for supplier in self.context.suppliers.list_suppliers(page_size=500).items:
            self.supplier_input.addItem(supplier.name, supplier.id)
        index = self.supplier_input.findData(current)
        if index >= 0:
            self.supplier_input.setCurrentIndex(index)
        self.supplier_input.blockSignals(False)

    def _add_supplier(self) -> None:
        dialog = SupplierDialog(self.context, parent=self)
        if dialog.exec():
            self._load_suppliers()
            if dialog.saved_id is not None:
                index = self.supplier_input.findData(dialog.saved_id)
                if index >= 0:
                    self.supplier_input.setCurrentIndex(index)

    def _discount(self) -> Decimal:
        try:
            return parse_money(self.discount_input.text(), allow_blank=True)
        except ValueError:
            return ZERO

    def _total(self) -> Decimal:
        return max(self.editor.subtotal - self._discount(), ZERO)

    def _recalculate(self) -> None:
        total = self._total()
        self.subtotal_label.setText(
            f"Subtotal  {format_money(self.editor.subtotal, self.currency)}"
        )
        self.total_label.setText(format_money(total, self.currency))
        if self.paid_full.isChecked():
            self.amount_input.setText(f"{total:.0f}")
        self._update_balance()

    def _paid_full_toggled(self, checked: bool) -> None:
        self.amount_input.setEnabled(not checked)
        if checked:
            self.amount_input.setText(f"{self._total():.0f}")
        self._update_balance()

    def _update_balance(self) -> None:
        try:
            paid = parse_money(self.amount_input.text(), allow_blank=True)
        except ValueError:
            paid = ZERO
        balance = self._total() - paid
        self.balance_label.setText(
            f"Balance  {format_money(max(balance, ZERO), self.currency)}"
        )

    def _save(self) -> None:
        self.banner.clear()
        if not self.supplier_input.currentData():
            self.supplier_field.set_error("Choose a supplier.")
            return
        if not self.editor.rows:
            self.banner.show_message("Add at least one product to the purchase.")
            return
        discount = self._discount()
        if discount > self.editor.subtotal:
            self.banner.show_message("The discount cannot be more than the subtotal.")
            return
        try:
            paid = parse_money(self.amount_input.text(), allow_blank=True)
        except ValueError as exc:
            self.banner.show_message(str(exc))
            return
        total = self._total()
        if paid > total:
            self.banner.show_message("Amount paid cannot be more than the purchase total.")
            return
        payload = {
            "supplier_id": self.supplier_input.currentData(),
            "items": self.editor.items_payload(),
            "discount": discount,
            "payment_method": self.method_input.currentText(),
            "amount_paid": paid,
            "notes": self.note_input.text().strip(),
            "update_product_cost": self.update_cost.isChecked(),
        }
        self.save_button.setEnabled(False)
        try:
            self.created_purchase = self.context.purchases.create_purchase(payload)
        except Exception as exc:  # noqa: BLE001
            self.banner.show_message(str(exc))
            self.save_button.setEnabled(True)
            return
        self.accept()
