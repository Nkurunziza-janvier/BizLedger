"""Keyboard-friendly global search across every business record."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import QLabel, QListWidget, QListWidgetItem, QWidget

from app.core.money import format_money
from app.services.context import AppContext
from app.ui.components.inputs import SearchInput
from app.ui.dialogs.base import BaseDialog
from app.ui.icons import icon


class GlobalSearchDialog(BaseDialog):
    def __init__(self, context: AppContext, *, parent: QWidget | None = None) -> None:
        super().__init__(
            "Search BizLedger",
            "Find products, customers, suppliers, sales and expenses.",
            width=620,
            height=520,
            min_width=480,
            parent=parent,
        )
        self.context = context
        self.selected: tuple[str, int] | None = None
        self.currency = context.business.get_profile().currency  # type: ignore[union-attr]
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(180)
        self._timer.timeout.connect(self._search)

        self.search = SearchInput("Type a name, phone number, receipt or SKU…")
        self.search.textChanged.connect(lambda: self._timer.start())
        self.search.returnPressed.connect(self._accept_current)
        self.body.addWidget(self.search)
        self.hint = QLabel("Start typing to search all records.")
        self.hint.setProperty("role", "muted")
        self.body.addWidget(self.hint)
        self.results = QListWidget()
        self.results.setMinimumHeight(330)
        self.results.itemActivated.connect(lambda _: self._accept_current())
        self.results.itemDoubleClicked.connect(lambda _: self._accept_current())
        self.body.addWidget(self.results)

        close = QLabel("Press Enter to open the first result.")
        close.setProperty("role", "faint")
        self.body.addWidget(close)
        self.search.setFocus()
        self._search()

    def _add(self, kind: str, entity_id: int, icon_name: str, title: str, subtitle: str) -> None:
        item = QListWidgetItem(icon(icon_name, "#0E7A57", 16), f"{title}\n{subtitle}")
        item.setData(Qt.ItemDataRole.UserRole, (kind, entity_id))
        item.setSizeHint(QSize(400, 46))
        self.results.addItem(item)

    def _search(self) -> None:
        term = self.search.text().strip()
        self.results.clear()
        if len(term) < 2:
            self.hint.setText("Type at least 2 characters to search.")
            self.hint.setVisible(True)
            return
        count = 0
        try:
            for product in self.context.products.list_products(search=term, page_size=5).items:
                self._add(
                    "product",
                    product.id,
                    "products",
                    product.name,
                    f"Product · {product.sku} · {product.quantity:,} in stock · "
                    f"{format_money(product.selling_price, self.currency)}",
                )
                count += 1
            for customer in self.context.customers.list_customers(search=term, page_size=5).items:
                self._add(
                    "customer",
                    customer.id,
                    "customers",
                    customer.name,
                    f"Customer · {customer.phone or 'No phone'} · owes "
                    f"{format_money(customer.outstanding, self.currency)}",
                )
                count += 1
            for supplier in self.context.suppliers.list_suppliers(search=term, page_size=4).items:
                self._add(
                    "supplier",
                    supplier.id,
                    "suppliers",
                    supplier.name,
                    f"Supplier · {supplier.phone or 'No phone'} · you owe "
                    f"{format_money(supplier.outstanding, self.currency)}",
                )
                count += 1
            for sale in self.context.sales.list_sales(search=term, page_size=4).items:
                self._add(
                    "sale",
                    sale.id,
                    "sales",
                    sale.receipt_number,
                    f"Sale · {sale.customer_name} · {format_money(sale.total, self.currency)}",
                )
                count += 1
            for expense in self.context.expenses.list_expenses(search=term, page_size=4).items:
                self._add(
                    "expense",
                    expense.id,
                    "expenses",
                    expense.title,
                    f"Expense · {expense.category_name} · "
                    f"{format_money(expense.amount, self.currency)}",
                )
                count += 1
        except Exception:
            count = 0
        self.hint.setText(
            "No matches found. Try a different name or number."
            if count == 0
            else f"{count} result{'s' if count != 1 else ''} found."
        )
        self.hint.setVisible(True)
        if self.results.count():
            self.results.setCurrentRow(0)

    def _accept_current(self) -> None:
        item = self.results.currentItem()
        if not item:
            return
        data = item.data(Qt.ItemDataRole.UserRole)
        if data:
            self.selected = (data[0], int(data[1]))
            self.accept()
