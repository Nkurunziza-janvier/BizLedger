"""Transparent profit calculation shared by the dashboard and reports."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.core.money import ZERO, margin_percent, money


@dataclass(frozen=True, slots=True)
class ProfitBreakdown:
    revenue: Decimal
    cost_of_goods: Decimal
    gross_profit: Decimal
    operating_expenses: Decimal
    net_profit: Decimal
    cost_is_estimate: bool = False

    @property
    def margin(self) -> Decimal:
        return margin_percent(self.net_profit, self.revenue)

    @property
    def gross_margin(self) -> Decimal:
        return margin_percent(self.gross_profit, self.revenue)

    @property
    def label(self) -> str:
        return "Estimated profit" if self.cost_is_estimate else "Net profit"


def calculate_profit(
    revenue: Decimal,
    cost_of_goods: Decimal,
    operating_expenses: Decimal,
    *,
    cost_is_estimate: bool = False,
) -> ProfitBreakdown:
    revenue = money(revenue)
    cost_of_goods = money(cost_of_goods)
    operating_expenses = money(operating_expenses)
    gross = money(revenue - cost_of_goods)
    net = money(gross - operating_expenses)
    return ProfitBreakdown(
        revenue=revenue,
        cost_of_goods=cost_of_goods,
        gross_profit=gross,
        operating_expenses=operating_expenses,
        net_profit=net,
        cost_is_estimate=cost_is_estimate,
    )
