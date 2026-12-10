"""Customer and supplier payment allocation, debt and archiving rules."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from app.core.errors import PaymentError, ValidationError


def _customer_sale(
    context,
    product_id: int,
    *,
    customer_id: int | None = None,
    quantity: int = 1,
    paid: str = "0",
    when: datetime | None = None,
):
    data = {
        "items": [{"product_id": product_id, "quantity": quantity}],
        "payment_method": "Cash",
        "amount_paid": Decimal(paid),
    }
    if customer_id is not None:
        data["customer_id"] = customer_id
    if when is not None:
        data["sale_date"] = when
    return context.sales.create_sale(data)


def _purchase(
    context,
    supplier_id: int,
    product_id: int,
    *,
    quantity: int = 4,
    paid: str = "0",
):
    return context.purchases.create_purchase(
        {
            "supplier_id": supplier_id,
            "items": [{"product_id": product_id, "quantity": quantity}],
            "payment_method": "Cash",
            "amount_paid": Decimal(paid),
        }
    )


def test_customer_payment_is_allocated_oldest_first(context, make_product, make_customer):
    customer_id = make_customer()
    product_id = make_product(quantity=20)
    older = _customer_sale(
        context,
        product_id,
        customer_id=customer_id,
        quantity=2,
        when=datetime.now() - timedelta(days=3),
    )
    newer = _customer_sale(
        context,
        product_id,
        customer_id=customer_id,
        quantity=1,
        when=datetime.now() - timedelta(days=1),
    )

    result = context.customers.record_payment(
        customer_id, {"amount": Decimal("2500"), "payment_method": "Mobile Money"}
    )

    assert result.amount == Decimal("2500")
    assert result.allocations == [(older.id, Decimal("2500"))]
    assert context.sales.get_sale_detail(older.id).balance == Decimal("1500")
    assert context.sales.get_sale_detail(newer.id).balance == Decimal("2000")

    second = context.customers.record_payment(
        customer_id, {"amount": Decimal("3000"), "payment_method": "Cash"}
    )
    assert second.allocations == [
        (older.id, Decimal("1500")),
        (newer.id, Decimal("1500")),
    ]
    assert context.customers.total_outstanding() == Decimal("500")
    assert context.customers.get_customer(customer_id).total_paid == Decimal("5500")


def test_payment_can_target_a_single_sale(context, make_product, make_customer):
    customer_id = make_customer()
    product_id = make_product(quantity=10)
    first = _customer_sale(
        context,
        product_id,
        customer_id=customer_id,
        when=datetime.now() - timedelta(days=2),
    )
    second = _customer_sale(context, product_id, customer_id=customer_id)

    result = context.customers.record_payment(
        customer_id, {"amount": Decimal("2000"), "sale_id": second.id}
    )

    assert result.allocations == [(second.id, Decimal("2000"))]
    assert context.sales.get_sale_detail(first.id).balance == Decimal("2000")
    assert context.sales.get_sale_detail(second.id).balance == Decimal("0")


def test_customer_payment_cannot_exceed_balance(context, make_product, make_customer):
    customer_id = make_customer()
    product_id = make_product()
    _customer_sale(context, product_id, customer_id=customer_id, quantity=1)

    with pytest.raises(PaymentError):
        context.customers.record_payment(customer_id, {"amount": Decimal("2500")})


def test_payment_requires_an_outstanding_balance(context, make_customer):
    customer_id = make_customer()

    with pytest.raises(PaymentError):
        context.customers.record_payment(customer_id, {"amount": Decimal("100")})


def test_customer_with_debt_cannot_be_archived(context, make_product, make_customer):
    customer_id = make_customer()
    product_id = make_product()
    sale = _customer_sale(context, product_id, customer_id=customer_id)

    with pytest.raises(ValidationError):
        context.customers.archive_customer(customer_id)

    context.customers.record_payment(
        customer_id, {"amount": sale.total, "payment_method": "Cash"}
    )
    context.customers.archive_customer(customer_id)
    assert context.customers.get_customer(customer_id).is_active is False


def test_supplier_payment_reduces_payable(context, make_product, make_supplier):
    supplier_id = make_supplier()
    product_id = make_product(quantity=0, buying_price=Decimal("1000"))
    purchase = _purchase(context, supplier_id, product_id, quantity=4)

    assert purchase.purchase_number.startswith("PUR-")
    assert purchase.total == Decimal("4000")
    assert purchase.balance == Decimal("4000")
    assert context.suppliers.total_outstanding() == Decimal("4000")

    result = context.suppliers.record_payment(
        supplier_id, {"amount": Decimal("1500"), "payment_method": "Bank"}
    )

    assert result.allocations == [(purchase.id, Decimal("1500"))]
    assert context.suppliers.total_outstanding() == Decimal("2500")
    assert context.suppliers.get_supplier(supplier_id).total_paid == Decimal("1500")

    with pytest.raises(PaymentError):
        context.suppliers.record_payment(supplier_id, {"amount": Decimal("3000")})


def test_supplier_with_debt_cannot_be_archived(context, make_product, make_supplier):
    supplier_id = make_supplier()
    product_id = make_product(quantity=0)
    _purchase(context, supplier_id, product_id)

    with pytest.raises(ValidationError):
        context.suppliers.archive_supplier(supplier_id)
