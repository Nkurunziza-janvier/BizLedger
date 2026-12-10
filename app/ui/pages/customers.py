"""Customer directory and account actions."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QStackedWidget

from app.core.formatting import format_time_ago
from app.core.money import format_money
from app.services.dto import CustomerRow, PageResult
from app.ui.common import confirm
from app.ui.components.buttons import make_button
from app.ui.components.cards import Card, SmallStat
from app.ui.components.empty_state import EmptyState
from app.ui.components.inputs import SearchInput, SegmentedControl
from app.ui.components.pagination import PaginationBar
from app.ui.components.tables import DataTable
from app.ui.dialogs.detail_dialogs import CustomerDetailDialog
from app.ui.dialogs.party_dialog import CustomerDialog
from app.ui.dialogs.payment_dialog import PaymentDialog
from app.ui.pages.base import PageBase
from app.ui.theme import Palette


class CustomersPage(PageBase):
    def __init__(self, context, *, palette: Palette, window=None, parent=None) -> None:
        super().__init__(context, palette=palette, window=window, parent=parent)
        self.header.title_label.setText("Customers")
        self.header.set_subtitle("Track purchases, payments and who still owes you money.")
        add_button = make_button("Add customer", role="primary", icon_name="plus")
        add_button.clicked.connect(self._add)
        self.header.add_action(add_button)

        self.page = 1
        self.page_size = 25
        self.view = "active"
        self.search_term = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(220)
        self._timer.timeout.connect(self.refresh)

        stats = QHBoxLayout()
        stats.setSpacing(10)
        self.total_widget = SmallStat("Customers", "—")
        self.owing_widget = SmallStat("Customers owing", "—")
        self.outstanding_widget = SmallStat("Money owed to you", "—")
        for widget in (self.total_widget, self.owing_widget, self.outstanding_widget):
            stats.addWidget(widget)
        self.layout.addLayout(stats)

        filters = Card(padding=12, spacing=8)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.view_control = SegmentedControl(
            [("active", "Active"), ("archived", "Archived"), ("owing", "Owing")]
        )
        self.view_control.changed.connect(self._view_changed)
        row.addWidget(self.view_control)
        row.addStretch(1)
        self.search = SearchInput("Search name, phone or email…")
        self.search.setMinimumWidth(300)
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
        self.table.configure_columns([None, 130, 120, 130, 130, 120])
        self.stack.addWidget(self.table)
        self.empty = EmptyState(
            "No customers yet",
            "Add a customer to record sales, follow up on credit and keep a payment history.",
            icon_name="customers",
            action_text="Add customer",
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

    def _view_changed(self, key: str) -> None:
        self.view = key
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
            total = self.context.customers.list_customers(page_size=1).total
            owing = self.context.customers.debtor_count()
            outstanding = self.context.customers.total_outstanding()
            if self.view == "owing":
                result = self.context.customers.list_debts(
                    search=self.search_term, page=self.page, page_size=self.page_size
                )
            else:
                result = self.context.customers.list_customers(
                    search=self.search_term,
                    page=self.page,
                    page_size=self.page_size,
                    include_archived=self.view == "archived",
                )
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not load customers")
            return
        self.total_widget.set_value(f"{total:,}")
        self.owing_widget.set_value(f"{owing:,}")
        self.outstanding_widget.set_value(format_money(outstanding, self.currency))
        self._render(result)

    def _render(self, result: PageResult[CustomerRow]) -> None:
        self.pagination.set_result(result)
        has_filters = bool(self.search_term) or self.view != "active"
        if not result.items:
            self.stack.setCurrentWidget(self.empty)
            self.empty.title_label.setText(
                "Nobody owes you money" if self.view == "owing" and not self.search_term
                else "No customers match" if has_filters
                else "No customers yet"
            )
            self.empty.description_label.setText(
                "All customer balances are fully paid."
                if self.view == "owing" and not self.search_term
                else "Try a different search."
                if has_filters
                else "Add a customer to record sales, follow up on credit and keep a payment history."
            )
            return
        self.stack.setCurrentWidget(self.table)
        self.table.clear_rows()
        self.table.setRowCount(len(result.items))
        for index, customer in enumerate(result.items):
            self.table.set_two_line_cell(
                index, 0, customer.name, customer.phone or customer.email or "No contact details", avatar=True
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
                bold=customer.outstanding > 0,
                color=self.palette.danger if customer.outstanding > 0 else None,
            )
            self.table.set_text_cell(
                index, 4, format_time_ago(customer.last_activity)
            )
            actions = [
                ("eye", "View account", lambda cid=customer.id: self._view(cid), self.palette.muted),
                ("edit", "Edit customer", lambda cid=customer.id: self._edit(cid), self.palette.muted),
            ]
            if customer.outstanding > 0:
                actions.append(
                    ("wallet", "Record payment", lambda row=customer: self._pay(row), self.palette.primary)
                )
            if customer.is_active:
                actions.append(
                    ("archive", "Archive customer", lambda cid=customer.id: self._archive(cid), self.palette.danger)
                )
            self.table.set_actions_cell(index, 5, actions)

    def _add(self) -> None:
        dialog = CustomerDialog(self.context, parent=self)
        if dialog.exec():
            self.refresh()
            self.notify("Customer added")

    def _edit(self, customer_id: int) -> None:
        try:
            customer = self.context.customers.get_customer(customer_id)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc)
            return
        if CustomerDialog(self.context, record=customer, parent=self).exec():
            self.refresh()

    def _view(self, customer_id: int) -> None:
        try:
            dialog = CustomerDetailDialog(self.context, customer_id, parent=self)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not open the customer")
            return
        dialog.exec()
        if dialog.changed:
            self.refresh()

    def _pay(self, customer: CustomerRow) -> None:
        if PaymentDialog(self.context, customer=customer, parent=self).exec():
            self.refresh()
            self.notify("Payment recorded")

    def _archive(self, customer_id: int) -> None:
        if not confirm(
            self,
            "Archive this customer?",
            "The customer will be hidden from the active list. Their sales and payments remain in your records.",
            accept_text="Archive",
        ):
            return
        try:
            self.context.customers.archive_customer(customer_id)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not archive the customer")
            return
        self.refresh()
