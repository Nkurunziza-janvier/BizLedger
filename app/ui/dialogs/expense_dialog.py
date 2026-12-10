"""Record or edit a business expense."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QDate
from PySide6.QtWidgets import QGridLayout, QLineEdit, QPlainTextEdit, QWidget

from app.core.constants import PAYMENT_METHODS
from app.core.money import parse_money
from app.services.context import AppContext
from app.services.dto import ExpenseRow
from app.ui.components.buttons import make_button
from app.ui.components.inputs import DateInput, FormField, InlineBanner, MoneyInput, SelectInput
from app.ui.dialogs.base import BaseDialog


class ExpenseDialog(BaseDialog):
    def __init__(
        self,
        context: AppContext,
        *,
        expense: ExpenseRow | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            "Edit expense" if expense else "Add expense",
            "Record money that left the business.",
            width=560,
            min_width=460,
            scrollable=True,
            parent=parent,
        )
        self.context = context
        self.expense = expense
        self.expense_id: int | None = expense.id if expense else None
        self.banner = InlineBanner()
        self.body.addWidget(self.banner)

        form = QGridLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(12)

        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("e.g. Shop rent for December")
        self.title_field = FormField("What was it for", self.title_input, required=True)

        self.amount_input = MoneyInput("0")
        self.amount_field = FormField("Amount", self.amount_input, required=True)

        self.category_input = SelectInput()
        self.category_input.addItem("No category", None)
        for option in context.business.categories("expense"):
            self.category_input.addItem(option.name, option.id)
        self.category_field = FormField("Category", self.category_input)

        self.method_input = SelectInput()
        self.method_input.addItems(PAYMENT_METHODS)
        self.method_field = FormField("Paid by", self.method_input)

        self.date_input = DateInput(value=QDate.currentDate())
        self.date_field = FormField("Date", self.date_input)

        self.notes_input = QPlainTextEdit()
        self.notes_input.setPlaceholderText("Optional details")
        self.notes_input.setFixedHeight(76)
        self.notes_field = FormField("Notes", self.notes_input)

        form.addWidget(self.title_field, 0, 0, 1, 2)
        form.addWidget(self.amount_field, 1, 0)
        form.addWidget(self.category_field, 1, 1)
        form.addWidget(self.method_field, 2, 0)
        form.addWidget(self.date_field, 2, 1)
        form.addWidget(self.notes_field, 3, 0, 1, 2)
        self.body.addLayout(form)

        cancel = make_button("Cancel")
        cancel.clicked.connect(self.reject)
        save = make_button("Save expense", role="primary", icon_name="check")
        save.clicked.connect(self._save)
        self.add_footer(cancel)
        self.add_footer(save)

        if expense:
            self.title_input.setText(expense.title)
            self.amount_input.setText(str(expense.amount))
            index = self.category_input.findData(expense.category_id)
            self.category_input.setCurrentIndex(index if index >= 0 else 0)
            self.method_input.setCurrentText(expense.payment_method)
            self.date_input.setDate(
                QDate(expense.expense_date.year, expense.expense_date.month, expense.expense_date.day)
            )
            self.notes_input.setPlainText(expense.notes)
        self.title_input.setFocus()
        self.title_input.selectAll()

    def _save(self) -> None:
        self.banner.clear()
        self.title_field.clear_error()
        self.amount_field.clear_error()
        if not self.title_input.text().strip():
            self.title_field.set_error("Describe the expense.")
            self.title_input.setFocus()
            return
        try:
            amount = parse_money(self.amount_input.text())
        except ValueError as exc:
            self.amount_field.set_error(str(exc))
            return
        if amount <= 0:
            self.amount_field.set_error("Enter an amount greater than zero.")
            return
        date_value = self.date_input.date().toPython()
        payload = {
            "title": self.title_input.text().strip(),
            "amount": amount,
            "category_id": self.category_input.currentData(),
            "payment_method": self.method_input.currentText(),
            "expense_date": datetime.combine(
                date_value, datetime.now().time().replace(microsecond=0)
            ),
            "notes": self.notes_input.toPlainText().strip(),
        }
        try:
            if self.expense:
                self.context.expenses.update_expense(self.expense.id, payload)
                self.expense_id = self.expense.id
            else:
                self.expense_id = self.context.expenses.create_expense(payload)
        except Exception as exc:  # noqa: BLE001
            self.banner.show_message(str(exc))
            return
        self.accept()
