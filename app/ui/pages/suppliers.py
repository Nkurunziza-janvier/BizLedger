"""Supplier directory, purchase entry and payables."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QStackedWidget

from app.core.formatting import format_time_ago
from app.core.money import format_money
from app.services.dto import PageResult, SupplierRow
from app.ui.common import confirm
from app.ui.components.buttons import make_button
from app.ui.components.cards import Card, SmallStat
from app.ui.components.empty_state import EmptyState
from app.ui.components.inputs import SearchInput, SegmentedControl
from app.ui.components.pagination import PaginationBar
from app.ui.components.tables import DataTable
from app.ui.dialogs.detail_dialogs import SupplierDetailDialog
from app.ui.dialogs.party_dialog import SupplierDialog
from app.ui.dialogs.payment_dialog import PaymentDialog
from app.ui.dialogs.purchase_dialog import PurchaseDialog
from app.ui.pages.base import PageBase
from app.ui.theme import Palette


class SuppliersPage(PageBase):
    def __init__(self, context, *, palette: Palette, window=None, parent=None) -> None:
        super().__init__(context, palette=palette, window=window, parent=parent)
        self.header.title_label.setText("Suppliers")
        self.header.set_subtitle("Track who you buy from and what you still owe them.")
        purchase_button = make_button("New purchase", icon_name="cart")
        purchase_button.clicked.connect(self._purchase)
        self.header.add_action(purchase_button)
        add_button = make_button("Add supplier", role="primary", icon_name="plus")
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
        self.total_widget = SmallStat("Suppliers", "—")
        self.owed_count_widget = SmallStat("Suppliers to pay", "—")
        self.owed_widget = SmallStat("Money you owe", "—")
        for widget in (self.total_widget, self.owed_count_widget, self.owed_widget):
            stats.addWidget(widget)
        self.layout.addLayout(stats)

        filters = Card(padding=12, spacing=8)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.view_control = SegmentedControl(
            [("active", "Active"), ("archived", "Archived"), ("owing", "To pay")]
        )
        self.view_control.changed.connect(self._view_changed)
        row.addWidget(self.view_control)
        row.addStretch(1)
        self.search = SearchInput("Search supplier name, phone or email…")
        self.search.setMinimumWidth(300)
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
        self.table.configure_columns([None, 130, 120, 130, 130, 120])
        self.stack.addWidget(self.table)
        self.empty = EmptyState(
            "No suppliers yet",
            "Add the businesses you buy stock from, then record purchases and payments.",
            icon_name="suppliers",
            action_text="Add supplier",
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
            total = self.context.suppliers.list_suppliers(page_size=1).total
            owed_count = self.context.suppliers.owed_supplier_count()
            owed = self.context.suppliers.total_outstanding()
            if self.view == "owing":
                result = self.context.suppliers.list_debts(
                    search=self.search_term, page=self.page, page_size=self.page_size
                )
            else:
                result = self.context.suppliers.list_suppliers(
                    search=self.search_term,
                    page=self.page,
                    page_size=self.page_size,
                    include_archived=self.view == "archived",
                )
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not load suppliers")
            return
        self.total_widget.set_value(f"{total:,}")
        self.owed_count_widget.set_value(f"{owed_count:,}")
        self.owed_widget.set_value(format_money(owed, self.currency))
        self._render(result)

    def _render(self, result: PageResult[SupplierRow]) -> None:
        self.pagination.set_result(result)
        has_filters = bool(self.search_term) or self.view != "active"
        if not result.items:
            self.stack.setCurrentWidget(self.empty)
            self.empty.title_label.setText(
                "You have paid everyone"
                if self.view == "owing" and not self.search_term
                else "No suppliers match"
                if has_filters
                else "No suppliers yet"
            )
            self.empty.description_label.setText(
                "There are no outstanding supplier balances."
                if self.view == "owing" and not self.search_term
                else "Try a different search."
                if has_filters
                else "Add the businesses you buy stock from, then record purchases and payments."
            )
            return
        self.stack.setCurrentWidget(self.table)
        self.table.clear_rows()
        self.table.setRowCount(len(result.items))
        for index, supplier in enumerate(result.items):
            self.table.set_two_line_cell(
                index, 0, supplier.name, supplier.phone or supplier.email or "No contact details", avatar=True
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
                bold=supplier.outstanding > 0,
                color=self.palette.danger if supplier.outstanding > 0 else None,
            )
            self.table.set_text_cell(index, 4, format_time_ago(supplier.last_activity))
            actions = [
                ("eye", "View supplier", lambda sid=supplier.id: self._view(sid), self.palette.muted),
                ("edit", "Edit supplier", lambda sid=supplier.id: self._edit(sid), self.palette.muted),
            ]
            if supplier.outstanding > 0:
                actions.append(
                    ("wallet", "Pay supplier", lambda row=supplier: self._pay(row), self.palette.primary)
                )
            if supplier.is_active:
                actions.append(
                    ("archive", "Archive supplier", lambda sid=supplier.id: self._archive(sid), self.palette.danger)
                )
            self.table.set_actions_cell(index, 5, actions)

    def _add(self) -> None:
        if SupplierDialog(self.context, parent=self).exec():
            self.refresh()

    def _edit(self, supplier_id: int) -> None:
        try:
            supplier = self.context.suppliers.get_supplier(supplier_id)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc)
            return
        if SupplierDialog(self.context, record=supplier, parent=self).exec():
            self.refresh()

    def _view(self, supplier_id: int) -> None:
        try:
            dialog = SupplierDetailDialog(self.context, supplier_id, parent=self)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not open the supplier")
            return
        dialog.exec()
        if dialog.changed:
            self.refresh()

    def _pay(self, supplier: SupplierRow) -> None:
        if PaymentDialog(self.context, supplier=supplier, parent=self).exec():
            self.refresh()
            self.notify("Supplier payment recorded")

    def _archive(self, supplier_id: int) -> None:
        if not confirm(
            self,
            "Archive this supplier?",
            "The supplier will be hidden from the active list. Purchase history is kept.",
            accept_text="Archive",
        ):
            return
        try:
            self.context.suppliers.archive_supplier(supplier_id)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not archive the supplier")
            return
        self.refresh()

    def _purchase(self) -> None:
        dialog = PurchaseDialog(self.context, parent=self)
        if dialog.exec():
            self.refresh()
            self.notify("Purchase recorded and stock updated")
