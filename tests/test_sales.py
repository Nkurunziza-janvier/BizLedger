"""Sales workflow tests: stock, credit balances, voiding and date filtering."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from app.core.errors import InsufficientStockError, ValidationError


def _sale(context, product_id: int, **overrides):
    data = {
        "items": [{"product_id": product_id, "quantity": 2}],
        "payment_method": "Cash",
        "amount_paid": Decimal("4000"),
    }
    data.update(overrides)
    return context.sales.create_sale(data)


def test_sale_deducts_stock_and_returns_receipt(context, make_product):
    product_id = make_product(quantity=10)
    sale = _sale(context, product_id)

    assert sale.receipt_number.startswith("INV-")
    assert sale.subtotal == Decimal("4000")
    assert sale.total == Decimal("4000")
    assert sale.balance == Decimal("0")
    assert sale.status == "completed"
    assert context.products.get_product(product_id).quantity == 8


def test_credit_sale_updates_customer_balance(context, make_product, make_customer):
    customer_id = make_customer()
    product_id = make_product()
    sale = _sale(
        context,
        product_id,
        customer_id=customer_id,
        amount_paid=Decimal("1500"),
    )

    assert sale.total == Decimal("4000")
    assert sale.balance == Decimal("2500")
    customer = context.customers.get_customer(customer_id)
    assert customer.total_purchases == Decimal("4000")
    assert customer.total_paid == Decimal("1500")
    assert customer.outstanding == Decimal("2500")
    assert context.customers.total_outstanding() == Decimal("2500")


def test_unpaid_sale_requires_a_customer(context, make_product):
    product_id = make_product()
    with pytest.raises(ValidationError):
        _sale(context, product_id, amount_paid=Decimal("1000"))


def test_insufficient_stock_is_rejected_and_stock_is_unchanged(context, make_product):
    product_id = make_product(quantity=3)
    with pytest.raises(InsufficientStockError):
        _sale(context, product_id, items=[{"product_id": product_id, "quantity": 4}])
    assert context.products.get_product(product_id).quantity == 3


def test_voided_sale_restores_stock(context, make_product):
    product_id = make_product(quantity=10)
    sale = _sale(
        context,
        product_id,
        items=[{"product_id": product_id, "quantity": 3}],
        amount_paid=Decimal("6000"),
    )
    assert context.products.get_product(product_id).quantity == 7

    context.sales.void_sale(sale.id, "Customer changed their mind")

    assert context.products.get_product(product_id).quantity == 10
    voided = context.sales.get_sale_detail(sale.id)
    assert voided.status == "voided"
    assert voided.balance == Decimal("0")


def test_sales_can_be_filtered_by_date(context, make_product):
    product_id = make_product(quantity=20)
    _sale(
        context,
        product_id,
        items=[{"product_id": product_id, "quantity": 1}],
        amount_paid=Decimal("2000"),
    )
    _sale(
        context,
        product_id,
        items=[{"product_id": product_id, "quantity": 1}],
        amount_paid=Decimal("2000"),
        sale_date=datetime.now() - timedelta(days=5),
    )

    today = context.sales.list_sales(period="today")
    everything = context.sales.list_sales(period="all")
    assert today.total == 1
    assert everything.total == 2
    assert context.sales.stats().today == Decimal("2000")
