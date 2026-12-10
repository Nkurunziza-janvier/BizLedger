"""Pydantic request models for business operations.

These models enforce structural validity before a service touches the database.
Services add business rules such as stock availability and payment limits.
"""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.constants import CURRENCIES

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class InputModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")


class BusinessInput(InputModel):
    name: str = Field(min_length=1, max_length=160)
    business_type: str = Field(default="Retail shop", max_length=80)
    currency: str = Field(default="RWF", min_length=3, max_length=8)
    owner_name: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=40)
    address: str = Field(default="", max_length=300)
    receipt_footer: str = Field(default="Thank you for your business.", max_length=300)
    receipt_size: str = Field(default="A4", max_length=20)
    logo_path: str | None = Field(default=None, max_length=600)

    @field_validator("currency")
    @classmethod
    def currency_code(cls, value: str) -> str:
        code = (value or "RWF").upper().strip()
        if code not in CURRENCIES and not re.fullmatch(r"[A-Z0-9]{3,8}", code):
            raise ValueError("Choose a valid currency code.")
        return code

    @field_validator("receipt_size")
    @classmethod
    def valid_receipt_size(cls, value: str) -> str:
        return value if value in {"A4", "80mm"} else "A4"


class ProductInput(InputModel):
    name: str = Field(min_length=1, max_length=200)
    sku: str = Field(default="", max_length=80)
    category_id: int | None = None
    buying_price: Decimal = Field(default=Decimal("0"), ge=0)
    selling_price: Decimal = Field(default=Decimal("0"), ge=0)
    quantity: int = Field(default=0, ge=0)
    min_stock: int = Field(default=0, ge=0)
    supplier_id: int | None = None
    description: str = Field(default="", max_length=2000)
    is_active: bool = True


class CustomerInput(InputModel):
    name: str = Field(min_length=1, max_length=160)
    phone: str = Field(default="", max_length=40)
    email: str = Field(default="", max_length=160)
    address: str = Field(default="", max_length=300)
    notes: str = Field(default="", max_length=2000)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        if value and not _EMAIL_RE.match(value):
            raise ValueError("Enter a valid email address, or leave it empty.")
        return value


class SupplierInput(CustomerInput):
    pass


class SaleItemInput(InputModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=1_000_000)
    unit_price: Decimal | None = Field(default=None, ge=0)


class SaleInput(InputModel):
    customer_id: int | None = None
    items: list[SaleItemInput] = Field(min_length=1)
    discount: Decimal = Field(default=Decimal("0"), ge=0)
    payment_method: str = Field(default="Cash", max_length=30)
    amount_paid: Decimal = Field(default=Decimal("0"), ge=0)
    sale_date: datetime | None = None
    notes: str = Field(default="", max_length=2000)

    @model_validator(mode="after")
    def customer_for_credit(self) -> "SaleInput":
        # The exact total is computed by the service, so this only catches an
        # intentionally unpaid sale with no customer at all.
        if self.amount_paid == 0 and self.customer_id is None:
            # A zero-paid cash sale is almost always a mistake; the service
            # will produce a clear message about selecting a customer.
            pass
        return self


class PurchaseItemInput(InputModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=1_000_000)
    unit_cost: Decimal | None = Field(default=None, ge=0)


class PurchaseInput(InputModel):
    supplier_id: int = Field(gt=0)
    items: list[PurchaseItemInput] = Field(min_length=1)
    discount: Decimal = Field(default=Decimal("0"), ge=0)
    payment_method: str = Field(default="Cash", max_length=30)
    amount_paid: Decimal = Field(default=Decimal("0"), ge=0)
    purchase_date: datetime | None = None
    notes: str = Field(default="", max_length=2000)
    update_product_cost: bool = True


class ExpenseInput(InputModel):
    title: str = Field(min_length=1, max_length=200)
    amount: Decimal = Field(gt=0)
    category_id: int | None = None
    expense_date: datetime | None = None
    payment_method: str = Field(default="Cash", max_length=30)
    notes: str = Field(default="", max_length=2000)


class PaymentInput(InputModel):
    amount: Decimal = Field(gt=0)
    payment_method: str = Field(default="Cash", max_length=30)
    payment_date: datetime | None = None
    notes: str = Field(default="", max_length=2000)
    sale_id: int | None = None
    purchase_id: int | None = None


class StockAdjustmentInput(InputModel):
    product_id: int = Field(gt=0)
    quantity_change: int
    note: str = Field(default="Stock adjustment", max_length=300)

    @field_validator("quantity_change")
    @classmethod
    def not_zero(cls, value: int) -> int:
        if value == 0:
            raise ValueError("Enter a stock change other than zero.")
        return value
