"""Expense tests: totals, categories, updates and voiding."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from app.core.errors import ValidationError


def test_expense_is_counted_in_today_and_month_totals(context):
    expense_id = context.expenses.create_expense(
        {
            "title": "Shop rent",
            "amount": Decimal("50000"),
            "payment_method": "Bank",
        }
    )

    row = context.expenses.get_expense(expense_id)
    assert row.title == "Shop rent"
    assert row.amount == Decimal("50000")
    assert row.status == "active"

    stats = context.expenses.stats()
    assert stats.today == Decimal("50000")
    assert stats.this_week == Decimal("50000")
    assert stats.this_month == Decimal("50000")
    assert stats.today_count == 1


def test_voided_expense_leaves_totals(context):
    expense_id = context.expenses.create_expense(
        {"title": "Fuel", "amount": Decimal("12000"), "payment_method": "Cash"}
    )
    assert context.expenses.stats().today == Decimal("12000")

    context.expenses.void_expense(expense_id, "Entered twice")

    assert context.expenses.stats().today == Decimal("0")
    assert context.expenses.list_expenses(period="today").total == 0
    assert context.expenses.list_expenses(period="today", include_voided=True).total == 1
    assert context.expenses.get_expense(expense_id).status == "voided"


def test_expense_can_be_updated(context):
    expense_id = context.expenses.create_expense(
        {"title": "Electricity", "amount": Decimal("10000"), "payment_method": "Cash"}
    )

    context.expenses.update_expense(
        expense_id,
        {
            "title": "Electricity bill",
            "amount": Decimal("25000"),
            "payment_method": "Mobile Money",
        },
    )

    row = context.expenses.get_expense(expense_id)
    assert row.title == "Electricity bill"
    assert row.amount == Decimal("25000")
    assert row.payment_method == "Mobile Money"


def test_expense_uses_real_category_and_rejects_unknown_category(context):
    categories = context.business.categories("expense")
    assert categories

    category = categories[0]
    expense_id = context.expenses.create_expense(
        {
            "title": "Supplies",
            "amount": Decimal("7000"),
            "category_id": category.id,
            "payment_method": "Cash",
        }
    )
    assert context.expenses.get_expense(expense_id).category_name == category.name

    with pytest.raises(ValidationError):
        context.expenses.create_expense(
            {
                "title": "Invalid",
                "amount": Decimal("100"),
                "category_id": 999999,
                "payment_method": "Cash",
            }
        )


def test_expense_breakdown_groups_by_category(context):
    categories = context.business.categories("expense")
    category = categories[0]
    context.expenses.create_expense(
        {
            "title": "A",
            "amount": Decimal("100"),
            "category_id": category.id,
            "payment_method": "Cash",
        }
    )
    context.expenses.create_expense(
        {
            "title": "B",
            "amount": Decimal("250"),
            "category_id": category.id,
            "payment_method": "Cash",
        }
    )

    breakdown = context.expenses.breakdown()
    assert len(breakdown) == 1
    assert breakdown[0].label == category.name
    assert breakdown[0].value == Decimal("350")


def test_expense_date_filter_excludes_older_entries(context):
    context.expenses.create_expense(
        {
            "title": "Old expense",
            "amount": Decimal("900"),
            "payment_method": "Cash",
            "expense_date": datetime.now() - timedelta(days=45),
        }
    )

    assert context.expenses.list_expenses(period="today").total == 0
    assert context.expenses.list_expenses(period="all").total == 1
