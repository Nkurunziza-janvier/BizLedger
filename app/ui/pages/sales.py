"""Sales list with real statistics, filters and receipts."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QHBoxLayout, QStackedWidget, QWidget

from app.core.formatting import format_datetime
from app.core.money import format_money
from app.services.dto import PageResult, SaleRow
from app.ui.components.buttons import make_button
from app.ui.components.cards import Card, SmallStat
from app.ui.components.empty_state import EmptyState
from app.ui.components.inputs import SearchInput, SegmentedControl
from app.ui.components.pagination import PaginationBar
from app.ui.components.tables import DataTable, status_tone
from app.ui.dialogs.detail_dialogs import SaleDetailDialog
from app.ui.dialogs.payment_dialog import PaymentDialog
from app.ui.dialogs.receipt_dialog import ReceiptDialog
from app.ui.pages.base import PageBase
from app.ui.theme import Palette


class SalesPage(PageBase):
    def __init__(self, context, *, palette: Palette, window=None, parent=None) -> None:
        super().__init__(context, palette=palette, window=window, parent=parent)
        self.header.title_label.setText("Sales")
        self.header.set_subtitle("Every sale you have recorded, with balances still to collect.")
        new_sale = make_button("Record sale", role="primary", icon_name="plus")
        new_sale.clicked.connect(lambda: self._call("new_sale"))
        self.header.add_action(new_sale)

        self.page = 1
        self.page_size = 25
        self.period = "all"
        self.search_term = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(220)
        self._timer.timeout.connect(self.refresh)

        stats, self.stats_widgets = self._make_stats()
        self.layout.addLayout(stats)

        filters = Card(padding=12, spacing=8)
        filter_row = QHBoxLayout()
        filter_row.setSpacing(10)
        self.period_control = SegmentedControl(
            [
                ("all", "All"),
                ("today", "Today"),
                ("week", "This week"),
                ("month", "This month"),
                ("credit", "Credit"),
            ]
        )
        self.period_control.changed.connect(self._period_changed)
        filter_row.addWidget(self.period_control)
        filter_row.addStretch(1)
        self.search = SearchInput("Search receipt, customer or phone…")
        self.search.setMinimumWidth(300)
        self.search.textChanged.connect(self._search_changed)
        filter_row.addWidget(self.search)
        filters.content.addLayout(filter_row)
        self.layout.addWidget(filters)

        table_card = Card(padding=12, spacing=8)
        self.stack = QStackedWidget()
        self.table = DataTable(
            ["Date", "Receipt", "Customer", "Items", "Total", "Paid", "Balance", "Status", ""],
            palette=palette,
        )
        self.table.configure_columns([110, 120, None, 60, 120, 110, 110, 90, 108])
        self.stack.addWidget(self.table)
        self.empty = EmptyState(
            "No sales yet",
            "Record your first sale to start tracking your business performance.",
            icon_name="sales",
            action_text="Record sale",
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

    def _make_stats(self):
        row = QHBoxLayout()
        row.setSpacing(10)
        widgets = {}
        for key, label in (
            ("today", "Today"),
            ("week", "This week"),
            ("month", "This month"),
            ("outstanding", "Still to collect"),
        ):
            widget = SmallStat(label, "—")
            row.addWidget(widget)
            widgets[key] = widget
        return row, widgets

    def _period_changed(self, key: str) -> None:
        self.period = key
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
            stats = self.context.sales.stats()
            result = self.context.sales.list_sales(
                search=self.search_term,
                period=self.period,
                page=self.page,
                page_size=self.page_size,
            )
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not load sales")
            return
        self.stats_widgets["today"].set_value(format_money(stats.today, self.currency))
        self.stats_widgets["week"].set_value(format_money(stats.this_week, self.currency))
        self.stats_widgets["month"].set_value(format_money(stats.this_month, self.currency))
        self.stats_widgets["outstanding"].set_value(
            format_money(stats.outstanding, self.currency)
        )
        self._render(result)

    def _render(self, result: PageResult[SaleRow]) -> None:
        self.pagination.set_result(result)
        has_filters = bool(self.search_term) or self.period != "all"
        self.empty.text = (
            "No sales match these filters"
            if has_filters
            else "No sales yet"
        )
        if not result.items:
            self.stack.setCurrentWidget(self.empty)
            self.empty.title_label.setText(self.empty.text)
            self.empty.description_label.setText(
                "Try a different search or date range."
                if has_filters
                else "Record your first sale to start tracking your business performance."
            )
            return
        self.stack.setCurrentWidget(self.table)
        self.table.clear_rows()
        self.table.setRowCount(len(result.items))
        for index, sale in enumerate(result.items):
            self.table.set_two_line_cell(
                index,
                2,
                sale.customer_name,
                f"{sale.payment_method}  ·  {sale.item_count} item"
                f"{'s' if sale.item_count != 1 else ''}",
                avatar=True,
            )
            values = {
                0: format_datetime(sale.sale_date),
                1: sale.receipt_number,
                3: f"{sale.item_count:,}",
                4: format_money(sale.total, self.currency),
                5: format_money(sale.amount_paid, self.currency),
                6: format_money(sale.balance, self.currency),
            }
            for column, text in values.items():
                self.table.set_text_cell(
                    index,
                    column,
                    text,
                    align_right=column in {3, 4, 5, 6},
                    bold=column == 4,
                    color=(
                        self.palette.danger
                        if column == 6 and sale.balance > 0
                        else None
                    ),
                )
            self.table.set_badge_cell(
                index, 7, sale.status.title(), status_tone(sale.status)
            )
            actions = [
                ("eye", "View sale", lambda sale_id=sale.id: self._view(sale_id), self.palette.muted),
                ("printer", "Receipt", lambda sale_id=sale.id: self._receipt(sale_id), self.palette.primary),
            ]
            if sale.status == "completed" and sale.balance > 0 and sale.customer_id is not None:
                actions.append(
                    (
                        "wallet",
                        "Record payment",
                        lambda sale_id=sale.id, cid=sale.customer_id: self._pay(sale_id, cid),
                        self.palette.warning,
                    )
                )
            self.table.set_actions_cell(index, 8, actions)

    def _pay(self, sale_id: int, customer_id: int) -> None:
        try:
            customer = self.context.customers.get_customer(customer_id)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not open payment")
            return
        if PaymentDialog(self.context, customer=customer, sale_id=sale_id, parent=self).exec():
            self.refresh()
            if self.window and hasattr(self.window, "refresh_chrome"):
                self.window.refresh_chrome()
            self.notify("Payment recorded")

    def _view(self, sale_id: int) -> None:
        try:
            sale = self.context.sales.get_sale_detail(sale_id)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not open the sale")
            return
        dialog = SaleDetailDialog(self.context, sale, parent=self)
        dialog.exec()
        if dialog.changed:
            self.refresh()
            if self.window and hasattr(self.window, "refresh_chrome"):
                self.window.refresh_chrome()

    def _receipt(self, sale_id: int) -> None:
        try:
            sale = self.context.sales.get_sale_detail(sale_id)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not open the receipt")
            return
        ReceiptDialog(self.context, sale, parent=self).exec()
