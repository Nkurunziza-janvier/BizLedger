"""Decimal-safe money helpers.

Money is never represented as a Python float inside BizLedger.  Values are
stored in SQLite through SQLAlchemy ``Numeric`` columns and manipulated as
``Decimal`` objects with explicit two-decimal rounding.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from app.core.constants import CURRENCIES

ZERO = Decimal("0.00")
CENT = Decimal("0.01")
ONE = Decimal("1")
HUNDRED = Decimal("100")


def to_decimal(value: Any, default: Decimal | None = None) -> Decimal:
    if isinstance(value, Decimal):
        return value
    if value is None or value == "":
        return default if default is not None else ZERO
    if isinstance(value, bool):
        raise ValueError("A number is required.")
    try:
        if isinstance(value, float):
            return Decimal(str(value))
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        if default is not None:
            return default
        raise ValueError("A valid number is required.") from exc


def q2(value: Any) -> Decimal:
    """Round to two decimal places using commercial half-up rounding."""
    return to_decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def money(value: Any) -> Decimal:
    return q2(value)


def non_negative(value: Any, field: str = "Amount") -> Decimal:
    amount = money(value)
    if amount < ZERO:
        raise ValueError(f"{field} cannot be negative.")
    return amount


def parse_money(text: str, *, allow_blank: bool = False) -> Decimal:
    """Parse a human-entered amount such as ``55,000 RWF`` or ``1 250.50``."""
    raw = (text or "").strip()
    if not raw:
        if allow_blank:
            return ZERO
        raise ValueError("Enter an amount.")

    cleaned = raw.upper().replace("RWF", "")
    for code in CURRENCIES:
        cleaned = cleaned.replace(code, "")
    cleaned = cleaned.replace(",", "").replace(" ", "").replace("_", "")
    cleaned = cleaned.replace("\u00a0", "")
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    if cleaned.count("-") > 1 or ("-" in cleaned and not cleaned.startswith("-")):
        raise ValueError("Enter a valid amount.")
    if not re.fullmatch(r"-?\d+(\.\d+)?", cleaned):
        raise ValueError("Enter a valid amount, for example 25,000.")
    try:
        return q2(Decimal(cleaned))
    except InvalidOperation as exc:
        raise ValueError("Enter a valid amount, for example 25,000.") from exc


def parse_quantity(text: str, *, minimum: int = 0) -> int:
    raw = (text or "").strip().replace(",", "")
    if not re.fullmatch(r"\d+", raw):
        raise ValueError("Enter a whole number.")
    value = int(raw)
    if value < minimum:
        raise ValueError(f"Quantity must be at least {minimum}.")
    return value


def decimals_for(currency: str) -> int:
    return int(CURRENCIES.get(currency.upper(), {}).get("decimals", 2))


def format_number(value: Any, decimals: int = 0) -> str:
    number = to_decimal(value)
    places = Decimal(1).scaleb(-decimals)
    rounded = number.quantize(places, rounding=ROUND_HALF_UP)
    return f"{rounded:,.{decimals}f}"


def format_money(
    value: Any,
    currency: str = "RWF",
    *,
    include_code: bool = True,
    signed: bool = False,
    decimals: int | None = None,
) -> str:
    currency_code = (currency or "RWF").upper()
    places = decimals_for(currency_code) if decimals is None else decimals
    number = q2(value)
    prefix = "+" if signed and number > ZERO else ""
    text = format_number(number, places)
    if number < ZERO:
        text = format_number(abs(number), places)
        prefix = "-"
    return f"{prefix}{text} {currency_code}" if include_code else f"{prefix}{text}"


def format_percent(value: Any, decimals: int = 1) -> str:
    number = to_decimal(value)
    return f"{number.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP):,.{decimals}f}%"


def percent_change(current: Any, previous: Any) -> Decimal | None:
    """Return percentage change, or None when comparison is not meaningful."""
    current_d = to_decimal(current)
    previous_d = to_decimal(previous)
    if previous_d <= ZERO:
        return None
    return ((current_d - previous_d) / previous_d * HUNDRED).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )


def margin_percent(profit: Any, revenue: Any) -> Decimal:
    revenue_d = to_decimal(revenue)
    if revenue_d <= ZERO:
        return ZERO
    return (to_decimal(profit) / revenue_d * HUNDRED).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )


def allocate_discount(total: Decimal, discount: Decimal) -> Decimal:
    if discount < ZERO:
        raise ValueError("Discount cannot be negative.")
    if discount > total:
        raise ValueError("Discount cannot be more than the subtotal.")
    return q2(total - discount)
