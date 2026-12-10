"""Dedicated view of money owed to suppliers."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QStackedWidget

from app.core.formatting import format_time_ago
from app.core.money import format_money
from app.services.dto import PageResult, SupplierRow
from app.ui.components.buttons import make_button
from app.ui.components.cards import Card, SmallStat
from app.ui.components.empty_state import EmptyState
from app.ui.components.inputs import SearchInput
from app.ui.components.pagination import PaginationBar
from app.ui.components.tables import DataTable
from app.ui.dialogs.detail_dialogs import SupplierDetailDialog
from app.ui.dialogs.payment_dialog import PaymentDialog
from app.ui.pages.base import PageBase
from app.ui.theme import Palette


class SupplierDebtPage(PageBase):
    def __init__(self, context, *, palette: Palette, window=None, parent=None) -> None:
        super().__init__(context, palette=palette, window=window, parent=parent)
        self.header.title_label.setText("Money I owe")
        self.header.set_subtitle("Suppliers waiting to be paid.")
        purchase = make_button("Record purchase", icon_name="cart", role="primary")
        purchase.clicked.connect(lambda: self._call("new_purchase"))
        self.header.add_action(purchase)

        self.page = 1
        self.page_size = 25
        self.search_term = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(220)
        self._timer.timeout.connect(self.refresh)

        stats = QHBoxLayout()
        stats.setSpacing(10)
        self.total_widget = SmallStat("Total you owe", "—")
        self.count_widget = SmallStat("Suppliers to pay", "—")
        self.average_widget = SmallStat("Average balance", "—")
        for widget in (self.total_widget, self.count_widget, self.average_widget):
            stats.addWidget(widget)
        self.layout.addLayout(stats)

        filters = Card(padding=12, spacing=8)
        row = QHBoxLayout()
        row.addStretch(1)
        self.search = SearchInput("Search a supplier or phone number…")
        self.search.setMinimumWidth(320)
        self.search.textChanged.connect(self._search_changed)
        row.addWidget(self.search)
        filters.content.addLayout(row)
        self.layout.addWidget(filters)

        table_card = Card(padding=12, spacing=8)
        self.stack = QStackedWidget()
        self.table = DataTable(
            ["Supplier", "Purchases", "Paid", "You owe", "Last activity", ""],
            palette=palette,
        )
        self.table.configure_columns([None, 130, 120, 140, 130, 100])
        self.stack.addWidget(self.table)
        self.empty = EmptyState(
            "You have paid everyone",
            "Supplier balances from stock purchases will appear here.",
            icon_name="bank",
            action_text="Record a purchase",
            palette=palette,
        )
        self.empty.action_button.clicked.connect(lambda: self._call("new_purchase"))
        self.stack.addWidget(self.empty)
        table_card.content.addWidget(self.stack, 1)
        self.pagination = PaginationBar()
        self.pagination.page_changed.connect(self._page_changed)
        table_card.content.addWidget(self.pagination)
        self.layout.addWidget(table_card, 1)
        self.refresh()

    def _call(self, method: str) -> None:
        if self.window and hasattr(self.window, method):
            getattr(self.window, method)()

    def _search_changed(self, text: str) -> None:
        self.search_term = text.strip()
        self.page = 1
        self._timer.start()

    def _page_changed(self, page: int) -> None:
        self.page = page
        self.refresh()

    def refresh(self) -> None:
        try:
            total = self.context.suppliers.total_outstanding()
            count = self.context.suppliers.owed_supplier_count()
            result = self.context.suppliers.list_debts(
                search=self.search_term, page=self.page, page_size=self.page_size
            )
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not load supplier debt")
            return
        self.total_widget.set_value(format_money(total, self.currency))
        self.count_widget.set_value(f"{count:,}")
        average = total / count if count else 0
        self.average_widget.set_value(format_money(average, self.currency))
        self._render(result)

    def _render(self, result: PageResult[SupplierRow]) -> None:
        self.pagination.set_result(result)
        if not result.items:
            self.stack.setCurrentWidget(self.empty)
            self.empty.title_label.setText(
                "No suppliers match" if self.search_term else "You have paid everyone"
            )
            self.empty.description_label.setText(
                "Try a different name or phone number."
                if self.search_term
                else "Supplier balances from stock purchases will appear here."
            )
            return
        self.stack.setCurrentWidget(self.table)
        self.table.clear_rows()
        self.table.setRowCount(len(result.items))
        for index, supplier in enumerate(result.items):
            self.table.set_two_line_cell(
                index, 0, supplier.name, supplier.phone or "No phone number", avatar=True
            )
            self.table.set_text_cell(
                index, 1, format_money(supplier.total_purchases, self.currency), align_right=True
            )
            self.table.set_text_cell(
                index, 2, format_money(supplier.total_paid, self.currency), align_right=True
            )
            self.table.set_text_cell(
                index,
                3,
                format_money(supplier.outstanding, self.currency),
                align_right=True,
                bold=True,
                color=self.palette.danger,
            )
            self.table.set_text_cell(index, 4, format_time_ago(supplier.last_activity))
            self.table.set_actions_cell(
                index,
                5,
                [
                    ("eye", "Open supplier", lambda sid=supplier.id: self._view(sid), self.palette.muted),
                    ("wallet", "Pay supplier", lambda row=supplier: self._pay(row), self.palette.primary),
                ],
            )

    def _pay(self, supplier: SupplierRow) -> None:
        if PaymentDialog(self.context, supplier=supplier, parent=self).exec():
            self.refresh()
            self.notify("Supplier payment recorded")

    def _view(self, supplier_id: int) -> None:
        try:
            dialog = SupplierDetailDialog(self.context, supplier_id, parent=self)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not open the supplier")
            return
        dialog.exec()
        if dialog.changed:
            self.refresh()
