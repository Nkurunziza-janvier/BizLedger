"""Optional, clearly-flagged demo data for exploring BizLedger.

Demo data is only created when a new business is empty.  The business is
flagged ``is_demo`` so the UI can label it and offer to remove it safely.
"""

from __future__ import annotations

import random
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.core.constants import PAYMENT_METHODS
from app.core.errors import ValidationError
from app.database.database import Database
from app.models import Business, Customer, Product, Supplier
from app.schemas import (
    BusinessInput,
    CustomerInput,
    ExpenseInput,
    PaymentInput,
    ProductInput,
    PurchaseInput,
    PurchaseItemInput,
    SaleInput,
    SaleItemInput,
    SupplierInput,
)
from app.services.business_service import BusinessService
from app.services.customer_service import CustomerService
from app.services.expense_service import ExpenseService
from app.services.product_service import ProductService
from app.services.purchase_service import PurchaseService
from app.services.sales_service import SalesService
from app.services.supplier_service import SupplierService

PRODUCTS = [
    ("Classic Leather Shoes", "SHOES-1", "Clothing", 18000, 32000, 70, 10),
    ("Canvas Sneakers", "SHOES-2", "Clothing", 12000, 24000, 85, 12),
    ("Formal Shirt", "SHIRT-1", "Clothing", 7000, 15000, 120, 15),
    ("Linen Shirt", "SHIRT-2", "Clothing", 9000, 19000, 62, 10),
    ("Leather Belt", "BELT-1", "Clothing", 4500, 10000, 95, 12),
    ("Denim Jeans", "JEANS-1", "Clothing", 14000, 28000, 55, 8),
    ("Summer Dress", "DRESS-1", "Clothing", 12000, 26000, 48, 8),
    ("Evening Dress", "DRESS-2", "Clothing", 22000, 45000, 26, 5),
    ("Handbag", "BAG-1", "Clothing", 15000, 30000, 30, 5),
    ("Cotton T-Shirt", "TSHIRT-1", "Clothing", 4000, 9500, 140, 20),
    ("Light Jacket", "JACKET-1", "Clothing", 18000, 36000, 24, 5),
    ("Leather Sandals", "SANDAL-1", "Clothing", 8000, 17500, 42, 6),
    ("Baseball Cap", "CAP-1", "Clothing", 3000, 7500, 10, 10),
    ("Polarised Sunglasses", "SUNGLASS-1", "Clothing", 5500, 14000, 3, 8),
    ("Leather Wallet", "WALLET-1", "Clothing", 5000, 12000, 0, 6),
    ("Wrist Watch", "WATCH-1", "Electronics", 25000, 52000, 18, 4),
    ("Phone Case", "CASE-1", "Electronics", 2500, 6000, 110, 20),
    ("Fast Charger", "CHARGER-1", "Electronics", 5000, 12000, 75, 12),
    ("Wireless Earphones", "EARPHONE-1", "Electronics", 12000, 26000, 35, 6),
    ("Power Bank", "POWERBANK-1", "Electronics", 9500, 21000, 28, 6),
]

SUPPLIERS = [
    ("Kigali Textiles Ltd", "0788 100 210", "Kigali, Rwanda"),
    ("Nairobi Shoe Imports", "0788 442 118", "Kigali, Rwanda"),
    ("Bright Electronics Supply", "0722 330 904", "Kigali, Rwanda"),
    ("Nyamirambo Accessories", "0733 918 440", "Kigali, Rwanda"),
]

CUSTOMERS = [
    ("Jean Mugisha", "0788 201 330", "Kacyiru, Kigali"),
    ("Patrick Nshimiyimana", "0788 554 120", "Kimironko, Kigali"),
    ("Marie Uwimana", "0722 877 015", "Remera, Kigali"),
    ("Eric Habimana", "0733 410 887", "Nyarutarama, Kigali"),
    ("Claudine Umutoni", "0788 312 006", "Nyamirambo, Kigali"),
    ("Diane Mukamana", "0728 600 144", "Kicukiro, Kigali"),
    ("Samuel Ndayisaba", "0788 776 220", "Gikondo, Kigali"),
    ("Aline Iradukunda", "0733 240 119", "Kanombe, Kigali"),
]


class DemoService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.business = BusinessService(db)
        self.products = ProductService(db)
        self.customers = CustomerService(db)
        self.suppliers = SupplierService(db)
        self.sales = SalesService(db)
        self.purchases = PurchaseService(db)
        self.expenses = ExpenseService(db)

    def is_empty(self) -> bool:
        return self.business.get_profile() is None

    def seed(self, *, business_name: str = "Kigali Fashion Store", owner: str = "Aline Uwase") -> None:
        if not self.is_empty():
            raise ValidationError(
                "Demo data can only be added to an empty BizLedger installation."
            )
        rng = random.Random(42)
        profile = self.business.create_business(
            BusinessInput(
                name=business_name,
                business_type="Clothing shop",
                currency="RWF",
                owner_name=owner,
                phone="0788 123 456",
                address="KG 11 Ave, Remera, Kigali",
                receipt_footer="Thank you for shopping with us. Murakoze!",
                receipt_size="A4",
            )
        )
        self._mark_demo(profile.id)

        supplier_ids = [
            self.suppliers.create_supplier(
                SupplierInput(name=name, phone=phone, address=address)
            )
            for name, phone, address in SUPPLIERS
        ]
        customer_ids = [
            self.customers.create_customer(
                CustomerInput(name=name, phone=phone, address=address)
            )
            for name, phone, address in CUSTOMERS
        ]
        expense_categories = {
            option.name: option.id for option in self.business.categories("expense")
        }
        product_categories = {
            option.name: option.id for option in self.business.categories("product")
        }
        product_ids: list[int] = []
        for index, (name, sku, category, buying, selling, quantity, minimum) in enumerate(PRODUCTS):
            product_ids.append(
                self.products.create_product(
                    ProductInput(
                        name=name,
                        sku=sku,
                        category_id=product_categories.get(category),
                        buying_price=Decimal(buying),
                        selling_price=Decimal(selling),
                        quantity=quantity,
                        min_stock=minimum,
                        supplier_id=supplier_ids[index % len(supplier_ids)],
                        description=f"{name} — quality stock for everyday customers.",
                    )
                )
            )

        now = datetime.now().replace(microsecond=0)
        # Supplier purchases create realistic payables and replenish stock.
        for offset, supplier_index in enumerate((0, 1, 2, 3, 0, 2)):
            purchase_day = now - timedelta(days=26 - offset * 3)
            item_indexes = [
                (offset * 3) % len(PRODUCTS),
                (offset * 3 + 4) % len(PRODUCTS),
            ]
            items = []
            for item_index in item_indexes:
                product_id = product_ids[item_index]
                items.append(
                    PurchaseItemInput(
                        product_id=product_id,
                        quantity=12 + offset * 2,
                        unit_cost=Decimal(PRODUCTS[item_index][3]),
                    )
                )
            total = sum(
                Decimal(PRODUCTS[item_indexes[i]][3]) * items[i].quantity
                for i in range(len(items))
            )
            paid = (total * Decimal("0.4")).quantize(Decimal("1"))
            self.purchases.create_purchase(
                PurchaseInput(
                    supplier_id=supplier_ids[supplier_index],
                    items=items,
                    payment_method=PAYMENT_METHODS[offset % len(PAYMENT_METHODS)],
                    amount_paid=paid,
                    purchase_date=purchase_day.replace(hour=10, minute=30),
                    notes="Stock replenishment",
                )
            )

        # Sales across the past five weeks, with a guaranteed active today.
        sale_plan: list[tuple[datetime, bool]] = []
        for day_offset in range(35, 0, -1):
            day = now - timedelta(days=day_offset)
            daily_count = rng.choices([0, 1, 2, 3, 4], weights=[2, 3, 4, 4, 2])[0]
            for _ in range(daily_count):
                sale_plan.append(
                    (
                        day.replace(
                            hour=rng.randint(9, 18),
                            minute=rng.choice([0, 10, 15, 25, 35, 45]),
                        ),
                        False,
                    )
                )
        for hour in (9, 11, 13, 16):
            sale_plan.append((now.replace(hour=hour, minute=15), True))
        sale_plan.sort(key=lambda pair: pair[0])

        for sale_at, is_today in sale_plan:
            chosen = rng.sample(range(len(PRODUCTS)), k=rng.choice([1, 1, 2]))
            items = []
            for index in chosen:
                product = self.products.get_product(product_ids[index])
                max_qty = max(1, min(3, product.quantity))
                if product.quantity <= 0:
                    continue
                items.append(
                    SaleItemInput(
                        product_id=product_ids[index],
                        quantity=rng.randint(1, max_qty),
                        unit_price=product.selling_price,
                    )
                )
            if not items:
                continue
            total_estimate = sum(
                item.quantity * (item.unit_price or Decimal(0)) for item in items
            )
            credit_roll = rng.random()
            customer_id = rng.choice(customer_ids) if credit_roll > 0.35 else None
            if customer_id and credit_roll > 0.72:
                paid = (
                    total_estimate * Decimal(str(rng.choice([0, 0.3, 0.5])))
                ).quantize(Decimal("1"))
            else:
                paid = total_estimate
            try:
                detail = self.sales.create_sale(
                    SaleInput(
                        customer_id=customer_id,
                        items=items,
                        discount=Decimal("0"),
                        payment_method=rng.choice(PAYMENT_METHODS),
                        amount_paid=paid,
                        sale_date=sale_at,
                        notes="",
                    )
                )
                if is_today and detail.balance > 0:
                    pass
            except Exception:
                # Demo generation is best-effort per sale; stock or validation
                # edge cases must not abort the entire onboarding flow.
                continue

        # A few payments against old credit sales so history is populated.
        for customer_id in customer_ids[:5]:
            try:
                row = self.customers.get_customer(customer_id)
                if row.outstanding > 0:
                    amount = min(row.outstanding, row.outstanding / Decimal("2"))
                    self.customers.record_payment(
                        customer_id,
                        PaymentInput(
                            amount=amount.quantize(Decimal("1")),
                            payment_method="Mobile Money",
                            notes="Part payment received",
                            payment_date=now - timedelta(days=rng.randint(1, 7)),
                        ),
                    )
            except Exception:
                continue

        expense_titles = [
            ("Shop rent", "Rent", 180000),
            ("Electricity and water", "Utilities", 32000),
            ("Motorbike transport", "Transport", 8500),
            ("Packaging bags", "Supplies", 15000),
            ("Instagram promotion", "Marketing", 25000),
            ("Counter repairs", "Maintenance", 18000),
            ("Staff lunch", "Other", 28000),
            ("Internet subscription", "Utilities", 22000),
        ]
        for day_offset in range(30, 0, -2):
            title, category, base_amount = rng.choice(expense_titles)
            day = now - timedelta(days=day_offset)
            self.expenses.create_expense(
                ExpenseInput(
                    title=title,
                    amount=Decimal(base_amount + rng.randint(-1500, 4500)),
                    category_id=expense_categories.get(category),
                    expense_date=day.replace(hour=rng.randint(9, 17), minute=20),
                    payment_method=rng.choice(["Cash", "Mobile Money", "Bank"]),
                    notes="",
                )
            )
        for title, category, base_amount in expense_titles[:3]:
            self.expenses.create_expense(
                ExpenseInput(
                    title=title,
                    amount=Decimal(base_amount),
                    category_id=expense_categories.get(category),
                    expense_date=now.replace(hour=10, minute=5),
                    payment_method="Mobile Money",
                    notes="",
                )
            )

        # A supplier payment so the payable history is complete.
        try:
            debt_row = self.suppliers.list_debts(page_size=1).items
            if debt_row:
                amount = min(debt_row[0].outstanding, Decimal("60000"))
                self.suppliers.record_payment(
                    debt_row[0].id,
                    PaymentInput(
                        amount=amount,
                        payment_method="Bank",
                        notes="Bank transfer",
                        payment_date=now - timedelta(days=2),
                    ),
                )
        except Exception:
            pass

    def _mark_demo(self, business_id: int) -> None:
        with self.db.transaction() as session:
            business = session.scalar(select(Business).where(Business.id == business_id))
            if business:
                business.is_demo = True

    def clear_demo(self) -> None:
        """Remove demo content by deleting the database file (caller restarts)."""
        profile = self.business.get_profile()
        if not profile or not profile.is_demo:
            raise ValidationError("This business is not a demo.")
        if self.db.db_path is None:
            raise ValidationError("The demo database cannot be cleared.")
        self.db.checkpoint()
        self.db.dispose()
        self.db.db_path.unlink(missing_ok=True)
        for suffix in ("-wal", "-shm"):
            from pathlib import Path

            Path(str(self.db.db_path) + suffix).unlink(missing_ok=True)
