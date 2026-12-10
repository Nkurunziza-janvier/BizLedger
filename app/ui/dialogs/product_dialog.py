"""Product create/edit and stock adjustment dialogs."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QLineEdit,
    QPlainTextEdit,
    QWidget,
)

from app.core.money import format_money, parse_money
from app.services.context import AppContext
from app.services.dto import ProductRow
from app.ui.common import show_error
from app.ui.components.buttons import make_button
from app.ui.components.inputs import FormField, InlineBanner, MoneyInput, SelectInput
from app.ui.dialogs.base import BaseDialog


class ProductDialog(BaseDialog):
    def __init__(
        self,
        context: AppContext,
        *,
        product: ProductRow | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            "Edit product" if product else "Add product",
            "Keep product details and stock levels accurate.",
            width=640,
            min_width=500,
            scrollable=True,
            parent=parent,
        )
        self.context = context
        self.product = product
        self.saved_id: int | None = product.id if product else None
        self.banner = InlineBanner()
        self.body.addWidget(self.banner)

        form = QGridLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Denim jeans")
        self.name_field = FormField("Product name", self.name_input, required=True)

        self.sku_input = QLineEdit()
        self.sku_input.setPlaceholderText("Leave empty to generate a SKU")
        self.sku_field = FormField("SKU", self.sku_input, hint="A short code for this product.")

        self.category_input = SelectInput()
        self.category_input.addItem("No category", None)
        for option in context.business.categories("product"):
            self.category_input.addItem(option.name, option.id)
        self.category_field = FormField("Category", self.category_input)

        self.supplier_input = SelectInput()
        self.supplier_input.addItem("No supplier", None)
        for supplier in context.suppliers.list_suppliers(page_size=500).items:
            self.supplier_input.addItem(supplier.name, supplier.id)
        self.supplier_field = FormField("Supplier", self.supplier_input)

        self.buying_input = MoneyInput("0")
        self.buying_field = FormField("Buying price", self.buying_input, required=True)

        self.selling_input = MoneyInput("0")
        self.selling_field = FormField("Selling price", self.selling_input, required=True)

        self.quantity_input = QSpinBox()
        self.quantity_input.setRange(0, 1_000_000)
        self.quantity_input.setMinimumHeight(38)
        self.quantity_field = FormField(
            "Opening quantity",
            self.quantity_input,
            hint="Stock on hand right now. Use Adjust stock later to change it.",
        )

        self.min_stock_input = QSpinBox()
        self.min_stock_input.setRange(0, 1_000_000)
        self.min_stock_input.setMinimumHeight(38)
        self.min_stock_field = FormField(
            "Low stock warning at",
            self.min_stock_input,
            hint="We will warn you when stock reaches this number.",
        )

        self.description_input = QPlainTextEdit()
        self.description_input.setPlaceholderText("Optional notes about this product")
        self.description_input.setFixedHeight(74)
        self.description_field = FormField("Description", self.description_input)

        form.addWidget(self.name_field, 0, 0)
        form.addWidget(self.sku_field, 0, 1)
        form.addWidget(self.category_field, 1, 0)
        form.addWidget(self.supplier_field, 1, 1)
        form.addWidget(self.buying_field, 2, 0)
        form.addWidget(self.selling_field, 2, 1)
        form.addWidget(self.quantity_field, 3, 0)
        form.addWidget(self.min_stock_field, 3, 1)
        form.addWidget(self.description_field, 4, 0, 1, 2)
        self.body.addLayout(form)

        self.profit_hint = QLabel("Potential profit per unit: —")
        self.profit_hint.setProperty("role", "muted")
        self.body.addWidget(self.profit_hint)
        self.buying_input.textChanged.connect(self._update_profit)
        self.selling_input.textChanged.connect(self._update_profit)

        cancel = make_button("Cancel")
        cancel.clicked.connect(self.reject)
        self.save_button = make_button(
            "Save product", role="primary", icon_name="check"
        )
        self.save_button.clicked.connect(self._save)
        self.add_footer(cancel)
        self.add_footer(self.save_button)

        if product:
            self._load(product)
        self.name_input.setFocus()

    def _load(self, product: ProductRow) -> None:
        self.name_input.setText(product.name)
        self.sku_input.setText(product.sku)
        self._select_data(self.category_input, product.category_id)
        self._select_data(self.supplier_input, product.supplier_id)
        self.buying_input.setText(str(product.buying_price))
        self.selling_input.setText(str(product.selling_price))
        self.quantity_input.setValue(product.quantity)
        self.quantity_input.setEnabled(False)
        self.quantity_field.set_hint("Use Adjust stock to change the quantity of an existing product.")
        self.min_stock_input.setValue(product.min_stock)
        self.description_input.setPlainText(product.description)
        self._update_profit()

    @staticmethod
    def _select_data(combo: QComboBox, value: int | None) -> None:
        index = combo.findData(value)
        combo.setCurrentIndex(index if index >= 0 else 0)

    def _update_profit(self) -> None:
        try:
            buying = parse_money(self.buying_input.text(), allow_blank=True)
            selling = parse_money(self.selling_input.text(), allow_blank=True)
        except ValueError:
            self.profit_hint.setText("Potential profit per unit: —")
            return
        currency = self.context.business.get_profile().currency  # type: ignore[union-attr]
        profit = selling - buying
        self.profit_hint.setText(
            f"Potential profit per unit: {format_money(profit, currency)}"
        )

    def _save(self) -> None:
        self.banner.clear()
        for field in (self.name_field, self.buying_field, self.selling_field):
            field.clear_error()
        if not self.name_input.text().strip():
            self.name_field.set_error("Enter the product name.")
            self.name_input.setFocus()
            return
        try:
            buying = parse_money(self.buying_input.text(), allow_blank=True)
            selling = parse_money(self.selling_input.text(), allow_blank=True)
        except ValueError as exc:
            self.banner.show_message(str(exc))
            return
        data = {
            "name": self.name_input.text().strip(),
            "sku": self.sku_input.text().strip(),
            "category_id": self.category_input.currentData(),
            "supplier_id": self.supplier_input.currentData(),
            "buying_price": buying,
            "selling_price": selling,
            "quantity": self.quantity_input.value(),
            "min_stock": self.min_stock_input.value(),
            "description": self.description_input.toPlainText().strip(),
        }
        self.save_button.setEnabled(False)
        try:
            if self.product:
                self.context.products.update_product(self.product.id, data)
                self.saved_id = self.product.id
            else:
                self.saved_id = self.context.products.create_product(data)
        except Exception as exc:  # noqa: BLE001 - shown as friendly text
            self.banner.show_message(str(exc))
            self.save_button.setEnabled(True)
            return
        self.accept()


class StockAdjustDialog(BaseDialog):
    def __init__(
        self,
        context: AppContext,
        product: ProductRow,
        *,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            "Adjust stock",
            f"Change the quantity on hand for {product.name}.",
            width=460,
            parent=parent,
        )
        self.context = context
        self.product = product
        self.banner = InlineBanner()
        self.body.addWidget(self.banner)

        self.current_label = QLabel(
            f"Current stock: {product.quantity:,} unit{'s' if product.quantity != 1 else ''}"
        )
        self.current_label.setProperty("role", "sectionTitle")
        self.body.addWidget(self.current_label)

        self.change_input = QSpinBox()
        self.change_input.setRange(-1_000_000, 1_000_000)
        self.change_input.setMinimumHeight(38)
        self.change_input.setValue(1)
        self.change_field = FormField(
            "Quantity change",
            self.change_input,
            hint="Use a positive number to add stock, negative to remove it.",
        )
        self.body.addWidget(self.change_field)

        self.note_input = QLineEdit()
        self.note_input.setPlaceholderText("e.g. New delivery, damaged item, stock count")
        self.note_field = FormField("Reason", self.note_input, required=True)
        self.body.addWidget(self.note_field)

        cancel = make_button("Cancel")
        cancel.clicked.connect(self.reject)
        save = make_button("Update stock", role="primary", icon_name="check")
        save.clicked.connect(self._save)
        self.add_footer(cancel)
        self.add_footer(save)
        self.note_input.setFocus()

    def _save(self) -> None:
        self.banner.clear()
        if self.change_input.value() == 0:
            self.change_field.set_error("Enter a change other than zero.")
            return
        if not self.note_input.text().strip():
            self.note_field.set_error("Tell us why the stock is changing.")
            return
        try:
            self.context.products.adjust_stock(
                self.product.id,
                self.change_input.value(),
                self.note_input.text().strip(),
            )
        except Exception as exc:  # noqa: BLE001
            self.banner.show_message(str(exc))
            return
        self.accept()
