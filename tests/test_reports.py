"""Report and dashboard tests driven by real transactions."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.core.money import money


def _cash_sale(context, product_id: int, *, quantity: int = 2, paid: str = "4000"):
    return context.sales.create_sale(
        {
            "items": [{"product_id": product_id, "quantity": quantity}],
            "payment_method": "Cash",
            "amount_paid": Decimal(paid),
        }
    )


def _credit_sale(
    context,
    product_id: int,
    customer_id: int,
    *,
    quantity: int = 2,
    paid: str = "1000",
):
    return context.sales.create_sale(
        {
            "customer_id": customer_id,
            "items": [{"product_id": product_id, "quantity": quantity}],
            "payment_method": "Cash",
            "amount_paid": Decimal(paid),
        }
    )


def _summary(report) -> dict[str, object]:
    return {item.label: item.value for item in report.summary}


def test_profit_report_subtracts_cogs_and_expenses(context, make_product):
    product_id = make_product(
        buying_price=Decimal("1000"),
        selling_price=Decimal("2000"),
        quantity=10,
    )
    _cash_sale(context, product_id)
    context.expenses.create_expense(
        {"title": "Transport", "amount": Decimal("500"), "payment_method": "Cash"}
    )

    today = date.today()
    report = context.reports.profit_report(today, today)
    summary = _summary(report)

    assert report.key == "profit"
    assert summary["Sales"] == Decimal("4000")
    assert summary["Cost of goods"] == Decimal("2000")
    assert summary["Gross profit"] == Decimal("2000")
    assert summary["Operating expenses"] == Decimal("500")
    assert summary["Net profit"] == Decimal("1500")
    assert report.rows[0]["net"] == Decimal("1500")


def test_sales_report_lists_transactions(context, make_product):
    product_id = make_product()
    sale = _cash_sale(context, product_id)

    today = date.today()
    report = context.reports.sales_report(today, today)
    summary = _summary(report)

    assert len(report.rows) == 1
    assert report.rows[0]["receipt"] == sale.receipt_number
    assert report.rows[0]["total"] == Decimal("4000")
    assert summary["Sales"] == Decimal("4000")
    assert summary["Transactions"] == 1


def test_expense_report_totals_by_period(context):
    context.expenses.create_expense(
        {"title": "Rent", "amount": Decimal("30000"), "payment_method": "Bank"}
    )
    context.expenses.create_expense(
        {"title": "Water", "amount": Decimal("5000"), "payment_method": "Cash"}
    )

    today = date.today()
    report = context.reports.expense_report(today, today)

    assert len(report.rows) == 2
    assert _summary(report)["Total expenses"] == Decimal("35000")


def test_inventory_report_reflects_stock_value(context, make_product):
    make_product(
        name="Rice",
        sku="RICE-1",
        quantity=7,
        buying_price=Decimal("1000"),
        selling_price=Decimal("1500"),
    )

    report = context.reports.inventory_report()

    assert len(report.rows) == 1
    assert report.rows[0]["product"] == "Rice"
    assert report.rows[0]["quantity"] == 7
    assert report.rows[0]["value"] == Decimal("7000")
    assert _summary(report)["Stock value at cost"] == Decimal("7000")


def test_customer_debt_report_uses_outstanding_balances(
    context, make_product, make_customer
):
    customer_id = make_customer()
    product_id = make_product()
    _credit_sale(context, product_id, customer_id)

    report = context.reports.customer_debt_report()

    assert len(report.rows) == 1
    assert report.rows[0]["customer"] == "Jean"
    assert report.rows[0]["outstanding"] == Decimal("3000")
    assert _summary(report)["Total owed to you"] == Decimal("3000")


def test_product_performance_report(context, make_product):
    product_id = make_product()
    _cash_sale(context, product_id)

    today = date.today()
    report = context.reports.product_performance_report(today, today)

    assert len(report.rows) == 1
    assert report.rows[0]["quantity"] == 2
    assert report.rows[0]["revenue"] == Decimal("4000")
    assert report.rows[0]["profit"] == Decimal("2000")


def test_dashboard_reports_real_sales_expenses_and_debt(
    context, make_product, make_customer
):
    customer_id = make_customer()
    product_id = make_product()
    _credit_sale(context, product_id, customer_id)
    context.expenses.create_expense(
        {"title": "Snacks", "amount": Decimal("500"), "payment_method": "Cash"}
    )

    data = context.dashboard.load()

    assert data.today_sales == Decimal("4000")
    assert data.today_expenses == Decimal("500")
    assert data.cost_of_goods == Decimal("2000")
    assert data.estimated_profit == Decimal("1500")
    assert data.customers_owing == Decimal("3000")
    assert data.owing_customer_count == 1
    assert data.transaction_count_today == 1
    assert money(data.month_sales) == Decimal("4000")
    assert len(data.sales_trend) == 7
