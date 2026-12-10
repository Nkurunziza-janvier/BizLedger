"""Dedicated view of money customers still owe."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QStackedWidget

from app.core.formatting import format_time_ago
from app.core.money import format_money
from app.services.dto import CustomerRow, PageResult
from app.ui.components.buttons import make_button
from app.ui.components.cards import Card, SmallStat
from app.ui.components.empty_state import EmptyState
from app.ui.components.inputs import SearchInput
from app.ui.components.pagination import PaginationBar
from app.ui.components.tables import DataTable
from app.ui.dialogs.detail_dialogs import CustomerDetailDialog
from app.ui.dialogs.payment_dialog import PaymentDialog
from app.ui.pages.base import PageBase
from app.ui.theme import Palette


class CustomerDebtPage(PageBase):
    def __init__(self, context, *, palette: Palette, window=None, parent=None) -> None:
        super().__init__(context, palette=palette, window=window, parent=parent)
        self.header.title_label.setText("Money owed to me")
        self.header.set_subtitle("Customers who bought on credit and still have a balance.")
        new_sale = make_button("Record sale", icon_name="plus", role="primary")
        new_sale.clicked.connect(lambda: self._call("new_sale"))
        self.header.add_action(new_sale)

        self.page = 1
        self.page_size = 25
        self.search_term = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(220)
        self._timer.timeout.connect(self.refresh)

        stats = QHBoxLayout()
        stats.setSpacing(10)
        self.total_widget = SmallStat("Total owed to you", "—")
        self.count_widget = SmallStat("Customers owing", "—")
        self.average_widget = SmallStat("Average balance", "—")
        for widget in (self.total_widget, self.count_widget, self.average_widget):
            stats.addWidget(widget)
        self.layout.addLayout(stats)

        filters = Card(padding=12, spacing=8)
        row = QHBoxLayout()
        row.addStretch(1)
        self.search = SearchInput("Search a customer or phone number…")
        self.search.setMinimumWidth(320)
        self.search.textChanged.connect(self._search_changed)
        row.addWidget(self.search)
        filters.content.addLayout(row)
        self.layout.addWidget(filters)

        table_card = Card(padding=12, spacing=8)
        self.stack = QStackedWidget()
        self.table = DataTable(
            ["Customer", "Purchases", "Paid", "Outstanding", "Last activity", ""],
            palette=palette,
        )
        self.table.configure_columns([None, 130, 120, 140, 130, 100])
        self.stack.addWidget(self.table)
        self.empty = EmptyState(
            "Nobody owes you money",
            "Credit sales will appear here until the customer has paid in full.",
            icon_name="wallet",
            action_text="Record a sale",
            palette=palette,
        )
        self.empty.action_button.clicked.connect(lambda: self._call("new_sale"))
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
            total = self.context.customers.total_outstanding()
            count = self.context.customers.debtor_count()
            result = self.context.customers.list_debts(
                search=self.search_term, page=self.page, page_size=self.page_size
            )
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not load customer debt")
            return
        self.total_widget.set_value(format_money(total, self.currency))
        self.count_widget.set_value(f"{count:,}")
        average = total / count if count else 0
        self.average_widget.set_value(format_money(average, self.currency))
        self._render(result)

    def _render(self, result: PageResult[CustomerRow]) -> None:
        self.pagination.set_result(result)
        if not result.items:
            self.stack.setCurrentWidget(self.empty)
            self.empty.title_label.setText(
                "No customers match" if self.search_term else "Nobody owes you money"
            )
            self.empty.description_label.setText(
                "Try a different name or phone number."
                if self.search_term
                else "Credit sales will appear here until the customer has paid in full."
            )
            return
        self.stack.setCurrentWidget(self.table)
        self.table.clear_rows()
        self.table.setRowCount(len(result.items))
        for index, customer in enumerate(result.items):
            self.table.set_two_line_cell(
                index, 0, customer.name, customer.phone or "No phone number", avatar=True
            )
            self.table.set_text_cell(
                index, 1, format_money(customer.total_purchases, self.currency), align_right=True
            )
            self.table.set_text_cell(
                index, 2, format_money(customer.total_paid, self.currency), align_right=True
            )
            self.table.set_text_cell(
                index,
                3,
                format_money(customer.outstanding, self.currency),
                align_right=True,
                bold=True,
                color=self.palette.danger,
            )
            self.table.set_text_cell(index, 4, format_time_ago(customer.last_activity))
            self.table.set_actions_cell(
                index,
                5,
                [
                    ("eye", "Open account", lambda cid=customer.id: self._view(cid), self.palette.muted),
                    ("wallet", "Record payment", lambda row=customer: self._pay(row), self.palette.primary),
                ],
            )

    def _pay(self, customer: CustomerRow) -> None:
        if PaymentDialog(self.context, customer=customer, parent=self).exec():
            self.refresh()
            self.notify("Payment recorded")

    def _view(self, customer_id: int) -> None:
        try:
            dialog = CustomerDetailDialog(self.context, customer_id, parent=self)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not open the customer")
            return
        dialog.exec()
        if dialog.changed:
            self.refresh()
