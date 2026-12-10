"""Reusable product picker and cart used by sales and purchases."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.money import ZERO, decimals_for, format_money, parse_money
from app.services.context import AppContext
from app.services.dto import ProductRow
from app.ui.components.buttons import IconButton
from app.ui.components.inputs import MoneyInput, SearchInput
from app.ui.icons import icon

MODE_SALE = "sale"
MODE_PURCHASE = "purchase"


class CartRow(QFrame):
    changed = Signal()
    removed = Signal(object)

    def __init__(
        self,
        product: ProductRow,
        *,
        mode: str,
        currency: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("SoftCard")
        self.product = product
        self.mode = mode
        self.currency = currency
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 10, 10)
        layout.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)
        name = QLabel(product.name)
        name.setStyleSheet("font-weight: 600;")
        name.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        top.addWidget(name, 1)
        self.total_label = QLabel("—")
        self.total_label.setStyleSheet("font-weight: 700;")
        top.addWidget(self.total_label)
        remove = IconButton("trash", tooltip="Remove", color="#B42318", size=15, button_size=26)
        remove.clicked.connect(lambda: self.removed.emit(self))
        top.addWidget(remove)
        layout.addLayout(top)

        middle = QHBoxLayout()
        middle.setSpacing(8)
        qty_label = QLabel("Qty")
        qty_label.setProperty("role", "muted")
        middle.addWidget(qty_label)
        self.quantity = QSpinBox()
        self.quantity.setRange(1, 1_000_000 if mode == MODE_PURCHASE else max(1, product.quantity))
        self.quantity.setValue(1)
        self.quantity.setFixedWidth(74)
        self.quantity.setButtonSymbols(QSpinBox.ButtonSymbols.PlusMinus)
        middle.addWidget(self.quantity)
        price_label = QLabel("Cost" if mode == MODE_PURCHASE else "Price")
        price_label.setProperty("role", "muted")
        middle.addWidget(price_label)
        self.price = MoneyInput("0")
        self.price.setFixedWidth(104)
        default_price = product.buying_price if mode == MODE_PURCHASE else product.selling_price
        places = decimals_for(currency)
        self.price.setText(f"{default_price:.{places}f}")
        middle.addWidget(self.price)
        middle.addStretch(1)
        unit_hint = QLabel(
            f"{product.quantity:,} in stock"
            if mode == MODE_SALE
            else f"Buying price {format_money(product.buying_price, currency)}"
        )
        unit_hint.setProperty("role", "faint")
        middle.addWidget(unit_hint)
        layout.addLayout(middle)

        self.quantity.valueChanged.connect(self._recalculate)
        self.price.textChanged.connect(self._recalculate)
        self._recalculate()

    @property
    def unit_price(self) -> Decimal:
        try:
            return parse_money(self.price.text(), allow_blank=True)
        except ValueError:
            return ZERO

    @property
    def line_total(self) -> Decimal:
        return (self.unit_price * self.quantity.value()).quantize(Decimal("0.01"))

    def _recalculate(self) -> None:
        self.total_label.setText(format_money(self.line_total, self.currency))
        self.changed.emit()


class LineItemsEditor(QWidget):
    totals_changed = Signal()

    def __init__(
        self,
        context: AppContext,
        *,
        mode: str = MODE_SALE,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.context = context
        self.mode = mode
        self.currency = context.business.get_profile().currency  # type: ignore[union-attr]
        self.rows: list[CartRow] = []
        self._results: list[ProductRow] = []
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(180)
        self._timer.timeout.connect(self._run_search)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        # ---------------------------------------------------------- picker
        picker = QVBoxLayout()
        picker.setSpacing(8)
        picker_title = QLabel("Products")
        picker_title.setProperty("role", "sectionTitle")
        picker.addWidget(picker_title)
        self.search = SearchInput(
            "Search products by name or SKU…", color="#68776F"
        )
        self.search.textChanged.connect(self._queue_search)
        self.search.returnPressed.connect(self._add_first_or_selected)
        picker.addWidget(self.search)
        self.results = QListWidget()
        self.results.setMinimumWidth(220)
        self.results.setMinimumHeight(140)
        self.results.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.results.setToolTip("Double-click a product to add it")
        self.results.itemDoubleClicked.connect(lambda _: self.add_selected())
        self.results.itemActivated.connect(lambda _: self.add_selected())
        self.results.setStyleSheet("QListWidget::item { padding: 6px 8px; }")
        picker.addWidget(self.results, 1)
        add_button = self._small_button("Add to sale" if mode == MODE_SALE else "Add to purchase", "plus")
        add_button.clicked.connect(self.add_selected)
        picker.addWidget(add_button)
        self.empty_hint = QLabel("No products found. Add products first.")
        self.empty_hint.setProperty("role", "faint")
        self.empty_hint.setWordWrap(True)
        picker.addWidget(self.empty_hint)
        layout.addLayout(picker, 2)

        # ------------------------------------------------------------- cart
        cart = QVBoxLayout()
        cart.setSpacing(6)
        cart_header = QHBoxLayout()
        cart_title = QLabel("Items in this " + ("sale" if mode == MODE_SALE else "purchase"))
        cart_title.setProperty("role", "sectionTitle")
        cart_header.addWidget(cart_title, 1)
        self.count_label = QLabel("0 items")
        self.count_label.setProperty("role", "muted")
        cart_header.addWidget(self.count_label)
        cart.addLayout(cart_header)

        self.cart_stack = QStackedWidget()
        self.cart_stack.setMinimumHeight(145)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.cart_host = QWidget()
        self.cart_layout = QVBoxLayout(self.cart_host)
        self.cart_layout.setContentsMargins(0, 0, 4, 0)
        self.cart_layout.setSpacing(6)
        self.cart_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.cart_host)

        self.cart_empty = QLabel(
            "No items yet.\nSearch for a product on the left and double-click to add it."
        )
        self.cart_empty.setProperty("role", "muted")
        self.cart_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cart_empty.setWordWrap(True)

        self.cart_stack.addWidget(self.cart_empty)
        self.cart_stack.addWidget(self.scroll)
        cart.addWidget(self.cart_stack, 1)

        self.subtotal_label = QLabel("Subtotal  0")
        self.subtotal_label.setProperty("role", "muted")
        self.subtotal_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        cart.addWidget(self.subtotal_label)
        layout.addLayout(cart, 3)
        self.refresh_search()

    @staticmethod
    def _small_button(text: str, icon_name: str):
        from app.ui.components.buttons import make_button

        return make_button(text, role="soft", icon_name=icon_name)

    def _queue_search(self) -> None:
        self._timer.start()

    def _run_search(self) -> None:
        self.refresh_search(self.search.text())

    def refresh_search(self, term: str | None = None) -> None:
        term = self.search.text() if term is None else term
        self.results.clear()
        try:
            if self.mode == MODE_SALE:
                products = self.context.products.search_for_sale(term, limit=60)
            else:
                products = self.context.products.list_products(
                    search=term, status="all", page=1, page_size=60
                ).items
        except Exception:
            products = []
        self._results = products
        for product in products:
            if self.mode == MODE_SALE:
                detail = f"{product.quantity:,} in stock  ·  {format_money(product.selling_price, self.currency)}"
            else:
                detail = f"Cost {format_money(product.buying_price, self.currency)}  ·  {product.quantity:,} in stock"
            item = QListWidgetItem(f"{product.name}\n{detail}")
            item.setData(Qt.ItemDataRole.UserRole, product.id)
            item.setSizeHint(QSize(220, 48))
            self.results.addItem(item)
        self.empty_hint.setVisible(not products)

    def _add_first_or_selected(self) -> None:
        if self.results.currentItem() is None and self.results.count() > 0:
            self.results.setCurrentRow(0)
        self.add_selected()

    def add_selected(self) -> None:
        item = self.results.currentItem()
        if not item:
            return
        product_id = item.data(Qt.ItemDataRole.UserRole)
        product = next((entry for entry in self._results if entry.id == product_id), None)
        if not product:
            return
        if any(row.product.id == product.id for row in self.rows):
            show_added = next(row for row in self.rows if row.product.id == product.id)
            show_added.quantity.setValue(min(show_added.quantity.maximum(), show_added.quantity.value() + 1))
            return
        row = CartRow(product, mode=self.mode, currency=self.currency)
        row.changed.connect(self._recalculate)
        row.removed.connect(self._remove_row)
        self.rows.append(row)
        self.cart_layout.addWidget(row)
        self._recalculate()

    def _remove_row(self, row: CartRow) -> None:
        if row in self.rows:
            self.rows.remove(row)
            self.cart_layout.removeWidget(row)
            row.deleteLater()
        self._recalculate()

    @property
    def subtotal(self) -> Decimal:
        return sum((row.line_total for row in self.rows), ZERO)

    def _recalculate(self) -> None:
        self.cart_stack.setCurrentWidget(self.scroll if self.rows else self.cart_empty)
        unit_count = sum(row.quantity.value() for row in self.rows)
        self.count_label.setText(
            f"{len(self.rows)} product{'s' if len(self.rows) != 1 else ''}  ·  {unit_count} units"
        )
        self.subtotal_label.setText(
            f"Subtotal  {format_money(self.subtotal, self.currency)}"
        )
        self.totals_changed.emit()

    def items_payload(self) -> list[dict]:
        key = "unit_cost" if self.mode == MODE_PURCHASE else "unit_price"
        return [
            {
                "product_id": row.product.id,
                "quantity": row.quantity.value(),
                key: row.unit_price,
            }
            for row in self.rows
        ]

    def clear(self) -> None:
        for row in list(self.rows):
            self._remove_row(row)
        self.refresh_search()
