"""Products and inventory with stock health indicators."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QStackedWidget

from app.core.money import format_money
from app.services.dto import PageResult, ProductRow
from app.ui.common import confirm
from app.ui.components.buttons import make_button
from app.ui.components.cards import Card, SmallStat
from app.ui.components.empty_state import EmptyState
from app.ui.components.inputs import SearchInput, SegmentedControl, SelectInput
from app.ui.components.pagination import PaginationBar
from app.ui.components.tables import DataTable, status_tone
from app.ui.dialogs.product_dialog import ProductDialog, StockAdjustDialog
from app.ui.pages.base import PageBase
from app.ui.theme import Palette


class ProductsPage(PageBase):
    def __init__(self, context, *, palette: Palette, window=None, parent=None) -> None:
        super().__init__(context, palette=palette, window=window, parent=parent)
        self.header.title_label.setText("Products")
        self.header.set_subtitle("Know what you sell, what it costs and how much stock is left.")
        add_button = make_button("Add product", role="primary", icon_name="plus")
        add_button.clicked.connect(self._add)
        self.header.add_action(add_button)

        self.page = 1
        self.page_size = 25
        self.status = "all"
        self.category_id: int | None = None
        self.search_term = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(220)
        self._timer.timeout.connect(self.refresh)

        stats = QHBoxLayout()
        stats.setSpacing(10)
        self.products_widget = SmallStat("Products", "—")
        self.in_stock_widget = SmallStat("In stock", "—")
        self.low_widget = SmallStat("Low stock", "—")
        self.out_widget = SmallStat("Out of stock", "—")
        self.value_widget = SmallStat("Stock value at cost", "—")
        for widget in (
            self.products_widget,
            self.in_stock_widget,
            self.low_widget,
            self.out_widget,
            self.value_widget,
        ):
            stats.addWidget(widget)
        self.layout.addLayout(stats)

        filters = Card(padding=12, spacing=8)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.status_control = SegmentedControl(
            [
                ("all", "All"),
                ("in", "In stock"),
                ("low", "Low stock"),
                ("out", "Out of stock"),
                ("archived", "Archived"),
            ]
        )
        self.status_control.changed.connect(self._status_changed)
        row.addWidget(self.status_control)
        self.category_input = SelectInput()
        self.category_input.addItem("All categories", None)
        for option in context.business.categories("product"):
            self.category_input.addItem(option.name, option.id)
        self.category_input.setMinimumWidth(160)
        self.category_input.currentIndexChanged.connect(self._category_changed)
        row.addWidget(self.category_input)
        row.addStretch(1)
        self.search = SearchInput("Search product name or SKU…")
        self.search.setMinimumWidth(280)
        self.search.textChanged.connect(self._search_changed)
        row.addWidget(self.search)
        filters.content.addLayout(row)
        self.layout.addWidget(filters)

        table_card = Card(padding=12, spacing=8)
        self.stack = QStackedWidget()
        self.table = DataTable(
            ["Product", "Category", "Buying", "Selling", "Profit / unit", "Stock", "Status", ""],
            palette=palette,
        )
        self.table.configure_columns([None, 130, 110, 110, 120, 85, 100, 100])
        self.stack.addWidget(self.table)
        self.empty = EmptyState(
            "No products yet",
            "Add the products you sell so sales can update your stock automatically.",
            icon_name="products",
            action_text="Add product",
            palette=palette,
        )
        self.empty.action_button.clicked.connect(self._add)
        self.stack.addWidget(self.empty)
        table_card.content.addWidget(self.stack, 1)
        self.pagination = PaginationBar()
        self.pagination.page_changed.connect(self._page_changed)
        table_card.content.addWidget(self.pagination)
        self.layout.addWidget(table_card, 1)
        self.refresh()

    def _status_changed(self, key: str) -> None:
        self.status = key
        self.page = 1
        self.refresh()

    def _category_changed(self) -> None:
        self.category_id = self.category_input.currentData()
        self.page = 1
        self.refresh()

    def _search_changed(self, text: str) -> None:
        self.search_term = text.strip()
        self.page = 1
        self._timer.start()

    def _page_changed(self, page: int) -> None:
        self.page = page
        self.refresh()

    def refresh(self) -> None:
        try:
            stats = self.context.products.stats()
            result = self.context.products.list_products(
                search=self.search_term,
                status=self.status,
                category_id=self.category_id,
                page=self.page,
                page_size=self.page_size,
            )
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not load products")
            return
        self.products_widget.set_value(f"{stats.total_products:,}")
        self.in_stock_widget.set_value(f"{stats.in_stock:,}")
        self.low_widget.set_value(f"{stats.low_stock:,}")
        self.out_widget.set_value(f"{stats.out_of_stock:,}")
        self.value_widget.set_value(format_money(stats.stock_value, self.currency))
        self._render(result)

    def _render(self, result: PageResult[ProductRow]) -> None:
        self.pagination.set_result(result)
        has_filters = bool(self.search_term) or self.status != "all" or self.category_id
        if not result.items:
            self.stack.setCurrentWidget(self.empty)
            self.empty.title_label.setText(
                "No products match these filters" if has_filters else "No products yet"
            )
            self.empty.description_label.setText(
                "Try a different search, category or stock filter."
                if has_filters
                else "Add the products you sell so sales can update your stock automatically."
            )
            return
        self.stack.setCurrentWidget(self.table)
        self.table.clear_rows()
        self.table.setRowCount(len(result.items))
        for index, product in enumerate(result.items):
            self.table.set_two_line_cell(
                index, 0, product.name, f"SKU {product.sku}  ·  {product.supplier_name}"
            )
            self.table.set_text_cell(index, 1, product.category_name)
            self.table.set_text_cell(
                index, 2, format_money(product.buying_price, self.currency), align_right=True
            )
            self.table.set_text_cell(
                index, 3, format_money(product.selling_price, self.currency), align_right=True
            )
            self.table.set_text_cell(
                index,
                4,
                format_money(product.potential_profit, self.currency),
                align_right=True,
                color=self.palette.success if product.potential_profit > 0 else self.palette.muted,
            )
            self.table.set_text_cell(
                index,
                5,
                f"{product.quantity:,}",
                align_right=True,
                bold=True,
                color=(
                    self.palette.danger
                    if product.quantity <= 0
                    else self.palette.warning
                    if product.status == "Low stock"
                    else None
                ),
            )
            self.table.set_badge_cell(index, 6, product.status, status_tone(product.status))
            actions = [
                ("edit", "Edit product", lambda pid=product.id: self._edit(pid), self.palette.muted),
            ]
            if product.is_active:
                actions.append(
                    ("refresh", "Adjust stock", lambda pid=product.id: self._adjust(pid), self.palette.primary)
                )
                actions.append(
                    ("archive", "Archive product", lambda pid=product.id: self._archive(pid), self.palette.danger)
                )
            else:
                actions.append(
                    ("check", "Restore product", lambda pid=product.id: self._restore(pid), self.palette.success)
                )
            self.table.set_actions_cell(index, 7, actions)

    def _add(self) -> None:
        dialog = ProductDialog(self.context, parent=self)
        if dialog.exec():
            self.refresh()
            self.notify("Product added")

    def _edit(self, product_id: int) -> None:
        try:
            product = self.context.products.get_product(product_id)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc)
            return
        if ProductDialog(self.context, product=product, parent=self).exec():
            self.refresh()

    def _adjust(self, product_id: int) -> None:
        try:
            product = self.context.products.get_product(product_id)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc)
            return
        if StockAdjustDialog(self.context, product, parent=self).exec():
            self.refresh()
            self.notify("Stock updated")

    def _archive(self, product_id: int) -> None:
        if not confirm(
            self,
            "Archive this product?",
            "The product will be hidden from new sales. Past sales and stock history are kept.",
            accept_text="Archive",
        ):
            return
        try:
            self.context.products.archive_product(product_id)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not archive the product")
            return
        self.refresh()

    def _restore(self, product_id: int) -> None:
        try:
            self.context.products.restore_product(product_id)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not restore the product")
            return
        self.refresh()
