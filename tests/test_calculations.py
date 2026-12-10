"""Pure calculation tests: sale totals, discounts and profit."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.calculations.profit import calculate_profit
from app.calculations.sale_calculator import SaleLine, calculate_sale


def _line(quantity: int, price: str, cost: str) -> SaleLine:
    return SaleLine(
        product_id=1,
        product_name="Item",
        sku="SKU",
        quantity=quantity,
        unit_price=Decimal(price),
        cost_price=Decimal(cost),
    )


def test_sale_total_with_discount():
    lines = [
        _line(2, "25000", "15000"),
        _line(1, "10000", "6000"),
    ]
    totals = calculate_sale(lines, Decimal("5000"))
    assert totals.subtotal == Decimal("60000")
    assert totals.discount == Decimal("5000")
    assert totals.total == Decimal("55000")
    assert totals.item_count == 2
    assert totals.unit_count == 3
    # Discount changes revenue, never the cost of the stock sold.
    assert totals.cost_of_goods == Decimal("36000")
    assert totals.gross_profit == Decimal("19000")


def test_discount_cannot_exceed_subtotal():
    with pytest.raises(ValueError):
        calculate_sale([_line(1, "1000", "400")], Decimal("1001"))


def test_sale_requires_at_least_one_line():
    with pytest.raises(ValueError):
        calculate_sale([])


def test_profit_uses_cost_of_goods_not_only_expenses():
    breakdown = calculate_profit(
        revenue=Decimal("100000"),
        cost_of_goods=Decimal("60000"),
        operating_expenses=Decimal("15000"),
    )
    assert breakdown.gross_profit == Decimal("40000")
    assert breakdown.net_profit == Decimal("25000")
    assert breakdown.margin == Decimal("25.00")
    assert breakdown.label == "Net profit"


def test_missing_cost_is_labelled_as_estimate():
    breakdown = calculate_profit(
        revenue=Decimal("1000"),
        cost_of_goods=Decimal("0"),
        operating_expenses=Decimal("100"),
        cost_is_estimate=True,
    )
    assert breakdown.net_profit == Decimal("900")
    assert breakdown.label == "Estimated profit"
