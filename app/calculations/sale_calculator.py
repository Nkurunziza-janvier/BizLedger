"""Sale totals and discount rules."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from app.core.money import ZERO, money


@dataclass(frozen=True, slots=True)
class SaleLine:
    product_id: int
    product_name: str
    sku: str
    quantity: int
    unit_price: Decimal
    cost_price: Decimal

    @property
    def line_total(self) -> Decimal:
        return money(self.unit_price * self.quantity)

    @property
    def cost_total(self) -> Decimal:
        return money(self.cost_price * self.quantity)


@dataclass(frozen=True, slots=True)
class SaleTotals:
    subtotal: Decimal
    discount: Decimal
    total: Decimal
    item_count: int
    unit_count: int
    cost_of_goods: Decimal
    gross_profit: Decimal
    lines: tuple[SaleLine, ...] = field(default_factory=tuple)


def calculate_sale(lines: list[SaleLine] | tuple[SaleLine, ...], discount: Decimal = ZERO) -> SaleTotals:
    """Calculate sale totals, applying a sale-level discount to the total.

    The discount is validated against the subtotal. COGS is kept separate from
    the discount because discounting a sale does not change what the stock cost.
    """
    if not lines:
        raise ValueError("Add at least one product to the sale.")
    discount = money(discount)
    if discount < ZERO:
        raise ValueError("Discount cannot be negative.")

    subtotal = money(sum((line.line_total for line in lines), ZERO))
    if discount > subtotal:
        raise ValueError("Discount cannot be more than the subtotal.")
    total = money(subtotal - discount)
    cost_of_goods = money(sum((line.cost_total for line in lines), ZERO))
    gross_profit = money(total - cost_of_goods)
    return SaleTotals(
        subtotal=subtotal,
        discount=discount,
        total=total,
        item_count=len(lines),
        unit_count=sum(line.quantity for line in lines),
        cost_of_goods=cost_of_goods,
        gross_profit=gross_profit,
        lines=tuple(lines),
    )
