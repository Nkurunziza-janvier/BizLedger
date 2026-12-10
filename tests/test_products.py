"""Product catalogue, stock and inventory status tests."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.core.errors import ValidationError


def test_product_gets_a_generated_sku_and_movement(context, make_product):
    product_id = make_product(name="Rice", sku="", quantity=10)
    product = context.products.get_product(product_id)

    assert product.sku == f"SKU-{product_id:05d}"
    assert product.quantity == 10
    assert product.stock_value == Decimal("10000")


def test_duplicate_sku_is_rejected_case_insensitively(context, make_product):
    make_product(name="First", sku="ABC-001")

    with pytest.raises(ValidationError):
        make_product(name="Second", sku="abc-001")


def test_stock_adjustments_and_negative_guard(context, make_product):
    product_id = make_product(quantity=5)

    assert context.products.adjust_stock(product_id, -2, "Damaged") == 3
    assert context.products.get_product(product_id).quantity == 3
    assert context.products.adjust_stock(product_id, 4, "Restock") == 7

    with pytest.raises(ValidationError):
        context.products.adjust_stock(product_id, -100, "Typo")
    with pytest.raises(ValidationError):
        context.products.adjust_stock(product_id, 0, "Nothing")


def test_stats_count_low_and_out_of_stock(context, make_product):
    make_product(
        name="Low item",
        sku="LOW-1",
        quantity=2,
        min_stock=5,
        buying_price=Decimal("1000"),
        selling_price=Decimal("1500"),
    )
    make_product(
        name="Out item",
        sku="OUT-1",
        quantity=0,
        min_stock=1,
        buying_price=Decimal("1000"),
        selling_price=Decimal("1500"),
    )

    stats = context.products.stats()
    assert stats.total_products == 2
    assert stats.low_stock == 1
    assert stats.out_of_stock == 1
    assert stats.in_stock == 0
    assert stats.stock_value == Decimal("2000")
    assert stats.retail_value == Decimal("3000")


def test_search_for_sale_only_returns_available_products(context, make_product):
    make_product(name="Sold out", sku="SO-1", quantity=0)
    make_product(name="Available", sku="AV-1", quantity=3)

    results = context.products.search_for_sale()

    assert [product.name for product in results] == ["Available"]


def test_archive_and_restore_product(context, make_product):
    product_id = make_product(name="Archive me", sku="ARCH-1")

    context.products.archive_product(product_id)
    assert context.products.get_product(product_id).is_active is False
    assert context.products.list_products().total == 0
    assert context.products.list_products(status="archived").total == 1

    context.products.restore_product(product_id)
    assert context.products.get_product(product_id).is_active is True
    assert context.products.list_products().total == 1
