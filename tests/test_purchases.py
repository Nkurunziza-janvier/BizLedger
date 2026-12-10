"""Purchase tests: stock increases, supplier debt and voiding."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.core.errors import ValidationError


def _sale(context, product_id: int, quantity: int = 1):
    return context.sales.create_sale(
        {
            "items": [{"product_id": product_id, "quantity": quantity}],
            "payment_method": "Cash",
            "amount_paid": Decimal("2000") * quantity,
        }
    )


def test_purchase_increases_stock_and_updates_buying_price(
    context, make_product, make_supplier
):
    supplier_id = make_supplier()
    product_id = make_product(
        quantity=2,
        buying_price=Decimal("800"),
        selling_price=Decimal("1500"),
    )

    purchase = context.purchases.create_purchase(
        {
            "supplier_id": supplier_id,
            "items": [
                {
                    "product_id": product_id,
                    "quantity": 5,
                    "unit_cost": Decimal("900"),
                }
            ],
            "payment_method": "Bank",
            "amount_paid": Decimal("2000"),
        }
    )

    assert purchase.purchase_number.startswith("PUR-")
    assert purchase.total == Decimal("4500")
    assert purchase.amount_paid == Decimal("2000")
    assert purchase.balance == Decimal("2500")
    assert purchase.items[0].unit_cost == Decimal("900")

    product = context.products.get_product(product_id)
    assert product.quantity == 7
    assert product.buying_price == Decimal("900")
    assert product.selling_price == Decimal("1500")


def test_void_purchase_restores_stock(context, make_product, make_supplier):
    supplier_id = make_supplier()
    product_id = make_product(quantity=2)
    purchase = context.purchases.create_purchase(
        {
            "supplier_id": supplier_id,
            "items": [{"product_id": product_id, "quantity": 3}],
            "payment_method": "Cash",
            "amount_paid": Decimal("3000"),
        }
    )
    assert context.products.get_product(product_id).quantity == 5

    context.purchases.void_purchase(purchase.id, "Wrong delivery")

    assert context.products.get_product(product_id).quantity == 2
    detail = context.purchases.get_detail(purchase.id)
    assert detail.status == "voided"
    assert detail.balance == Decimal("0")
    assert context.suppliers.total_outstanding() == Decimal("0")


def test_purchase_cannot_be_voided_after_stock_is_sold(
    context, make_product, make_supplier
):
    supplier_id = make_supplier()
    product_id = make_product(quantity=0)
    purchase = context.purchases.create_purchase(
        {
            "supplier_id": supplier_id,
            "items": [{"product_id": product_id, "quantity": 2}],
            "payment_method": "Cash",
            "amount_paid": Decimal("2000"),
        }
    )
    _sale(context, product_id, quantity=2)

    with pytest.raises(ValidationError):
        context.purchases.void_purchase(purchase.id, "Returned")


def test_purchase_payment_cannot_exceed_total(context, make_product, make_supplier):
    supplier_id = make_supplier()
    product_id = make_product(quantity=0)

    with pytest.raises(ValidationError):
        context.purchases.create_purchase(
            {
                "supplier_id": supplier_id,
                "items": [{"product_id": product_id, "quantity": 1}],
                "payment_method": "Cash",
                "amount_paid": Decimal("999999"),
            }
        )


def test_duplicate_product_in_purchase_is_rejected(context, make_product, make_supplier):
    supplier_id = make_supplier()
    product_id = make_product(quantity=0)

    with pytest.raises(ValidationError):
        context.purchases.create_purchase(
            {
                "supplier_id": supplier_id,
                "items": [
                    {"product_id": product_id, "quantity": 1},
                    {"product_id": product_id, "quantity": 2},
                ],
                "payment_method": "Cash",
                "amount_paid": Decimal("0"),
            }
        )
