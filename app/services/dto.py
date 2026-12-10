"""Plain data objects exchanged between services and the UI.

UI pages never depend on ORM objects.  This keeps sessions short, avoids
detached-instance errors and makes background loading straightforward.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=True, slots=True)
class PageResult(Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int

    @property
    def pages(self) -> int:
        if self.page_size <= 0:
            return 1
        return max(1, (self.total + self.page_size - 1) // self.page_size)

    @property
    def has_prev(self) -> bool:
        return self.page > 1

    @property
    def has_next(self) -> bool:
        return self.page < self.pages

    @property
    def start_index(self) -> int:
        return 0 if self.total == 0 else (self.page - 1) * self.page_size + 1

    @property
    def end_index(self) -> int:
        return min(self.total, self.page * self.page_size)


@dataclass(frozen=True, slots=True)
class BusinessProfile:
    id: int
    name: str
    business_type: str
    currency: str
    owner_name: str
    phone: str
    address: str
    logo_path: str | None
    receipt_footer: str
    receipt_size: str
    is_demo: bool
    onboarding_completed: bool

    @property
    def display_owner(self) -> str:
        return self.owner_name or "there"


@dataclass(frozen=True, slots=True)
class CategoryOption:
    id: int
    name: str


@dataclass(frozen=True, slots=True)
class ProductRow:
    id: int
    name: str
    sku: str
    category_id: int | None
    category_name: str
    buying_price: Decimal
    selling_price: Decimal
    quantity: int
    min_stock: int
    supplier_id: int | None
    supplier_name: str
    description: str
    is_active: bool
    status: str
    potential_profit: Decimal
    stock_value: Decimal


@dataclass(frozen=True, slots=True)
class CustomerRow:
    id: int
    name: str
    phone: str
    email: str
    address: str
    notes: str
    total_purchases: Decimal
    total_paid: Decimal
    outstanding: Decimal
    transaction_count: int
    last_activity: datetime | None = None
    is_active: bool = True


@dataclass(frozen=True, slots=True)
class SupplierRow:
    id: int
    name: str
    phone: str
    email: str
    address: str
    notes: str
    total_purchases: Decimal
    total_paid: Decimal
    outstanding: Decimal
    purchase_count: int
    last_activity: datetime | None = None
    is_active: bool = True


@dataclass(frozen=True, slots=True)
class SaleItemRow:
    id: int
    product_id: int | None
    product_name: str
    sku: str
    quantity: int
    unit_price: Decimal
    cost_price: Decimal
    line_total: Decimal


@dataclass(frozen=True, slots=True)
class SaleRow:
    id: int
    receipt_number: str
    sale_date: datetime
    customer_id: int | None
    customer_name: str
    item_count: int
    subtotal: Decimal
    discount: Decimal
    total: Decimal
    amount_paid: Decimal
    balance: Decimal
    payment_method: str
    status: str
    notes: str


@dataclass(frozen=True, slots=True)
class SaleDetail(SaleRow):
    items: list[SaleItemRow] = field(default_factory=list)
    customer_phone: str = ""
    customer_address: str = ""
    payments: list["PaymentRow"] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class PurchaseItemRow:
    id: int
    product_id: int | None
    product_name: str
    sku: str
    quantity: int
    unit_cost: Decimal
    line_total: Decimal


@dataclass(frozen=True, slots=True)
class PurchaseRow:
    id: int
    purchase_number: str
    purchase_date: datetime
    supplier_id: int
    supplier_name: str
    item_count: int
    subtotal: Decimal
    discount: Decimal
    total: Decimal
    amount_paid: Decimal
    balance: Decimal
    payment_method: str
    status: str
    notes: str


@dataclass(frozen=True, slots=True)
class PurchaseDetail(PurchaseRow):
    items: list[PurchaseItemRow] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class PaymentRow:
    id: int
    amount: Decimal
    payment_method: str
    payment_date: datetime
    notes: str
    reference: str


@dataclass(frozen=True, slots=True)
class CustomerDetail:
    customer: CustomerRow
    sales: list[SaleRow]
    payments: list[PaymentRow]


@dataclass(frozen=True, slots=True)
class SupplierDetail:
    supplier: SupplierRow
    purchases: list[PurchaseRow]
    payments: list[PaymentRow]


@dataclass(frozen=True, slots=True)
class ExpenseRow:
    id: int
    title: str
    amount: Decimal
    category_id: int | None
    category_name: str
    expense_date: datetime
    payment_method: str
    notes: str
    status: str


@dataclass(frozen=True, slots=True)
class PaymentResult:
    amount: Decimal
    allocations: list[tuple[int, Decimal]]


@dataclass(frozen=True, slots=True)
class TrendPoint:
    label: str
    value: Decimal
    day: date


@dataclass(frozen=True, slots=True)
class CategorySlice:
    label: str
    value: Decimal


@dataclass(frozen=True, slots=True)
class ActivityItem:
    kind: str
    title: str
    subtitle: str
    amount: Decimal
    occurred_at: datetime
    status: str
    reference_id: int


@dataclass(frozen=True, slots=True)
class StockAlert:
    product_id: int
    name: str
    quantity: int
    min_stock: int


@dataclass(frozen=True, slots=True)
class DashboardData:
    today_sales: Decimal
    yesterday_sales: Decimal
    sales_change: Decimal | None
    today_expenses: Decimal
    estimated_profit: Decimal
    gross_profit: Decimal
    cost_of_goods: Decimal
    customers_owing: Decimal
    owing_customer_count: int
    suppliers_owed: Decimal
    owed_supplier_count: int
    low_stock_count: int
    out_of_stock_count: int
    cost_is_estimate: bool
    sales_trend: list[TrendPoint]
    expense_breakdown: list[CategorySlice]
    recent_activity: list[ActivityItem]
    stock_alerts: list[StockAlert]
    month_sales: Decimal
    month_expenses: Decimal
    month_profit: Decimal
    transaction_count_today: int


@dataclass(frozen=True, slots=True)
class ProductStats:
    total_products: int
    in_stock: int
    low_stock: int
    out_of_stock: int
    stock_value: Decimal
    retail_value: Decimal


@dataclass(frozen=True, slots=True)
class SalesStats:
    today: Decimal
    this_week: Decimal
    this_month: Decimal
    outstanding: Decimal
    today_count: int = 0


@dataclass(frozen=True, slots=True)
class ExpenseStats:
    today: Decimal
    this_week: Decimal
    this_month: Decimal
    today_count: int = 0
