"""Expense tracking with categories, filters and voiding."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QStackedWidget

from app.core.formatting import format_datetime
from app.core.money import format_money
from app.services.dto import ExpenseRow, PageResult
from app.ui.common import confirm
from app.ui.components.buttons import make_button
from app.ui.components.cards import Card, SmallStat
from app.ui.components.empty_state import EmptyState
from app.ui.components.inputs import SearchInput, SegmentedControl, SelectInput
from app.ui.components.pagination import PaginationBar
from app.ui.components.tables import DataTable, status_tone
from app.ui.dialogs.expense_dialog import ExpenseDialog
from app.ui.pages.base import PageBase
from app.ui.theme import Palette


class ExpensesPage(PageBase):
    def __init__(self, context, *, palette: Palette, window=None, parent=None) -> None:
        super().__init__(context, palette=palette, window=window, parent=parent)
        self.header.title_label.setText("Expenses")
        self.header.set_subtitle("Know exactly where your business money is going.")
        add_button = make_button("Add expense", role="primary", icon_name="plus")
        add_button.clicked.connect(lambda: self._call("new_expense"))
        self.header.add_action(add_button)

        self.page = 1
        self.page_size = 25
        self.period = "all"
        self.category_id: int | None = None
        self.search_term = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(220)
        self._timer.timeout.connect(self.refresh)

        self.stats_row = QHBoxLayout()
        self.stats_row.setSpacing(10)
        self.today = SmallStat("Today", "—")
        self.week = SmallStat("This week", "—")
        self.month = SmallStat("This month", "—")
        self.count = SmallStat("Recorded today", "—")
        for widget in (self.today, self.week, self.month, self.count):
            self.stats_row.addWidget(widget)
        self.layout.addLayout(self.stats_row)

        filters = Card(padding=12, spacing=8)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.period_control = SegmentedControl(
            [("all", "All"), ("today", "Today"), ("week", "This week"), ("month", "This month")]
        )
        self.period_control.changed.connect(self._period_changed)
        row.addWidget(self.period_control)
        self.category_input = SelectInput()
        self.category_input.addItem("All categories", None)
        for option in context.business.categories("expense"):
            self.category_input.addItem(option.name, option.id)
        self.category_input.currentIndexChanged.connect(self._category_changed)
        self.category_input.setMinimumWidth(170)
        row.addWidget(self.category_input)
        row.addStretch(1)
        self.search = SearchInput("Search expenses…")
        self.search.setMinimumWidth(280)
        self.search.textChanged.connect(self._search_changed)
        row.addWidget(self.search)
        filters.content.addLayout(row)
        self.layout.addWidget(filters)

        table_card = Card(padding=12, spacing=8)
        self.stack = QStackedWidget()
        self.table = DataTable(
            ["Date", "Expense", "Category", "Paid by", "Amount", "Status", ""],
            palette=palette,
        )
        self.table.configure_columns([130, None, 140, 120, 130, 100, 80])
        self.stack.addWidget(self.table)
        self.empty = EmptyState(
            "No expenses yet",
            "Record rent, transport, supplies and other business costs here.",
            icon_name="expenses",
            action_text="Add expense",
            palette=palette,
        )
        self.empty.action_button.clicked.connect(lambda: self._call("new_expense"))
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

    def _period_changed(self, key: str) -> None:
        self.period = key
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
            stats = self.context.expenses.stats()
            result = self.context.expenses.list_expenses(
                search=self.search_term,
                period=self.period,
                category_id=self.category_id,
                page=self.page,
                page_size=self.page_size,
            )
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not load expenses")
            return
        self.today.set_value(format_money(stats.today, self.currency))
        self.week.set_value(format_money(stats.this_week, self.currency))
        self.month.set_value(format_money(stats.this_month, self.currency))
        self.count.set_value(f"{stats.today_count:,}")
        self._render(result)

    def _render(self, result: PageResult[ExpenseRow]) -> None:
        self.pagination.set_result(result)
        has_filters = bool(self.search_term) or self.period != "all" or self.category_id
        if not result.items:
            self.stack.setCurrentWidget(self.empty)
            self.empty.title_label.setText(
                "No expenses match these filters" if has_filters else "No expenses yet"
            )
            self.empty.description_label.setText(
                "Try a different search, category or date range."
                if has_filters
                else "Record rent, transport, supplies and other business costs here."
            )
            return
        self.stack.setCurrentWidget(self.table)
        self.table.clear_rows()
        self.table.setRowCount(len(result.items))
        for index, expense in enumerate(result.items):
            self.table.set_text_cell(index, 0, format_datetime(expense.expense_date))
            self.table.set_two_line_cell(
                index,
                1,
                expense.title,
                expense.notes or "No note",
            )
            self.table.set_text_cell(index, 2, expense.category_name)
            self.table.set_text_cell(index, 3, expense.payment_method)
            self.table.set_text_cell(
                index,
                4,
                format_money(expense.amount, self.currency),
                align_right=True,
                bold=True,
            )
            self.table.set_badge_cell(
                index, 5, expense.status.title(), status_tone(expense.status)
            )
            self.table.set_actions_cell(
                index,
                6,
                [
                    (
                        "edit",
                        "Edit expense",
                        lambda expense_id=expense.id: self._edit(expense_id),
                        self.palette.muted,
                    ),
                    (
                        "x",
                        "Void expense",
                        lambda expense_id=expense.id: self._void(expense_id),
                        self.palette.danger,
                    ),
                ],
            )

    def _edit(self, expense_id: int) -> None:
        try:
            expense = self.context.expenses.get_expense(expense_id)
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc)
            return
        if ExpenseDialog(self.context, expense=expense, parent=self).exec():
            self.refresh()

    def _void(self, expense_id: int) -> None:
        if not confirm(
            self,
            "Void this expense?",
            "The expense will be removed from your totals but kept in your history. "
            "This cannot be undone.",
            accept_text="Void expense",
        ):
            return
        try:
            self.context.expenses.void_expense(expense_id, "Voided from expenses list")
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not void the expense")
            return
        self.refresh()
