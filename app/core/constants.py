"""Shared enums and simple-language labels."""

from __future__ import annotations

from enum import Enum


class SaleStatus(str, Enum):
    COMPLETED = "completed"
    VOIDED = "voided"
    REFUNDED = "refunded"


class PurchaseStatus(str, Enum):
    COMPLETED = "completed"
    VOIDED = "voided"


class ExpenseStatus(str, Enum):
    ACTIVE = "active"
    VOIDED = "voided"


class PaymentMethod(str, Enum):
    CASH = "Cash"
    MOBILE_MONEY = "Mobile Money"
    BANK = "Bank"
    CARD = "Card"
    OTHER = "Other"


PAYMENT_METHODS = [method.value for method in PaymentMethod]

DEFAULT_EXPENSE_CATEGORIES = [
    "Rent",
    "Transport",
    "Utilities",
    "Salaries",
    "Supplies",
    "Marketing",
    "Maintenance",
    "Taxes",
    "Other",
]

DEFAULT_PRODUCT_CATEGORIES = [
    "General",
    "Clothing",
    "Electronics",
    "Food & Drinks",
    "Beauty",
    "Home",
    "Services",
    "Other",
]

BUSINESS_TYPES = [
    "Retail shop",
    "Clothing shop",
    "Electronics shop",
    "Phone shop",
    "Beauty salon",
    "Barbershop",
    "Restaurant / Cafe",
    "Service business",
    "Repair shop",
    "Freelancer",
    "Other",
]

CURRENCIES = {
    "RWF": {"name": "Rwandan Franc", "symbol": "RWF", "decimals": 0},
    "USD": {"name": "US Dollar", "symbol": "$", "decimals": 2},
    "EUR": {"name": "Euro", "symbol": "€", "decimals": 2},
    "KES": {"name": "Kenyan Shilling", "symbol": "KES", "decimals": 2},
    "UGX": {"name": "Ugandan Shilling", "symbol": "UGX", "decimals": 0},
    "TZS": {"name": "Tanzanian Shilling", "symbol": "TZS", "decimals": 2},
    "GBP": {"name": "British Pound", "symbol": "£", "decimals": 2},
}

RECEIPT_SIZES = ["A4", "80mm"]

LOW_STOCK_LABEL = "Low stock"
OUT_OF_STOCK_LABEL = "Out of stock"
IN_STOCK_LABEL = "In stock"


def stock_status(quantity: int, minimum: int) -> str:
    if quantity <= 0:
        return OUT_OF_STOCK_LABEL
    if minimum > 0 and quantity <= minimum:
        return LOW_STOCK_LABEL
    return IN_STOCK_LABEL
