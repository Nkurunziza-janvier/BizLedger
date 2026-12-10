"""Shared pytest fixtures backed by an isolated temporary database."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.config import AppPaths
from app.services.context import AppContext


@pytest.fixture()
def context(tmp_path):
    paths = AppPaths.create(tmp_path / "data")
    ctx = AppContext.open(paths)
    ctx.business.create_business(
        {
            "name": "Test Shop",
            "business_type": "Retail shop",
            "currency": "RWF",
            "owner_name": "Test Owner",
        }
    )
    try:
        yield ctx
    finally:
        ctx.db.dispose()


@pytest.fixture()
def make_product(context):
    def _make(**overrides):
        data = {
            "name": "Shoes",
            "sku": "SH-001",
            "buying_price": Decimal("1000"),
            "selling_price": Decimal("2000"),
            "quantity": 10,
            "min_stock": 2,
        }
        data.update(overrides)
        return context.products.create_product(data)

    return _make


@pytest.fixture()
def make_customer(context):
    def _make(**overrides):
        data = {"name": "Jean", "phone": "0788000000"}
        data.update(overrides)
        return context.customers.create_customer(data)

    return _make


@pytest.fixture()
def make_supplier(context):
    def _make(**overrides):
        data = {"name": "ABC Supplier", "phone": "0788111111"}
        data.update(overrides)
        return context.suppliers.create_supplier(data)

    return _make
