"""Supplier purchases that increase stock and create payables."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select

from app.calculations.sale_calculator import SaleLine, calculate_sale
from app.core.constants import PAYMENT_METHODS
from app.core.errors import NotFoundError, ValidationError
from app.core.money import ZERO, money
from app.database.database import Database
from app.models import Product, Purchase, PurchaseItem, StockMovement, Supplier, SupplierPayment
from app.schemas import PurchaseInput
from app.services.base import audit, now_or, validate_input
from app.services.dto import PageResult, PurchaseDetail, PurchaseItemRow, PurchaseRow


class PurchaseService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------ reads
    def list_purchases(
        self,
        *,
        search: str = "",
        supplier_id: int | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> PageResult[PurchaseRow]:
        filters = []
        if supplier_id is not None:
            filters.append(Purchase.supplier_id == supplier_id)
        term = (search or "").strip()
        if term:
            pattern = f"%{term}%"
            filters.append(
                or_(
                    Purchase.purchase_number.ilike(pattern),
                    Purchase.notes.ilike(pattern),
                    Supplier.name.ilike(pattern),
                )
            )
        base = (
            select(Purchase, Supplier.name)
            .join(Supplier, Purchase.supplier_id == Supplier.id)
            .where(*filters)
        )
        count_stmt = (
            select(func.count(Purchase.id))
            .join(Supplier, Purchase.supplier_id == Supplier.id)
            .where(*filters)
        )
        with self.db.session() as session:
            total = int(session.scalar(count_stmt) or 0)
            rows = session.execute(
                base.order_by(Purchase.purchase_date.desc(), Purchase.id.desc())
                .offset((max(1, page) - 1) * page_size)
                .limit(page_size)
            ).all()
            ids = [purchase.id for purchase, _ in rows]
            counts = self._item_counts(session, ids)
            items = [
                self._purchase_row(purchase, supplier_name, counts.get(purchase.id, 0))
                for purchase, supplier_name in rows
            ]
        return PageResult(items=items, total=total, page=max(1, page), page_size=page_size)

    def get_detail(self, purchase_id: int) -> PurchaseDetail:
        with self.db.session() as session:
            purchase = session.get(Purchase, purchase_id)
            if not purchase:
                raise NotFoundError("Purchase was not found.")
            supplier = session.get(Supplier, purchase.supplier_id)
            row = self._purchase_row(purchase, supplier.name if supplier else "", len(purchase.items))
            item_rows = [
                PurchaseItemRow(
                    id=item.id,
                    product_id=item.product_id,
                    product_name=item.product_name,
                    sku=item.sku,
                    quantity=item.quantity,
                    unit_cost=money(item.unit_cost),
                    line_total=money(item.line_total),
                )
                for item in sorted(purchase.items, key=lambda item: item.id)
            ]
            return PurchaseDetail(
                id=row.id,
                purchase_number=row.purchase_number,
                purchase_date=row.purchase_date,
                supplier_id=row.supplier_id,
                supplier_name=row.supplier_name,
                item_count=row.item_count,
                subtotal=row.subtotal,
                discount=row.discount,
                total=row.total,
                amount_paid=row.amount_paid,
                balance=row.balance,
                payment_method=row.payment_method,
                status=row.status,
                notes=row.notes,
                items=item_rows,
            )

    # ----------------------------------------------------------------- writes
    def create_purchase(self, data: PurchaseInput | dict[str, Any]) -> PurchaseDetail:
        payload = validate_input(PurchaseInput, data)
        if payload.payment_method not in PAYMENT_METHODS:
            raise ValidationError("Choose a valid payment method.")
        if len({item.product_id for item in payload.items}) != len(payload.items):
            raise ValidationError("The same product was added more than once. Merge the quantities first.")
        purchase_date = now_or(payload.purchase_date)
        with self.db.transaction() as session:
            supplier = session.get(Supplier, payload.supplier_id)
            if not supplier or not supplier.is_active:
                raise ValidationError("Choose a valid supplier.")
            products = {
                product.id: product
                for product in session.scalars(
                    select(Product)
                    .where(Product.id.in_([item.product_id for item in payload.items]))
                    .with_for_update()
                ).all()
            }
            lines: list[SaleLine] = []
            for item in payload.items:
                product = products.get(item.product_id)
                if not product or not product.is_active:
                    raise ValidationError("One of the selected products is no longer available.")
                unit_cost = money(item.unit_cost if item.unit_cost is not None else product.buying_price)
                lines.append(
                    SaleLine(
                        product_id=product.id,
                        product_name=product.name,
                        sku=product.sku,
                        quantity=item.quantity,
                        unit_price=unit_cost,
                        cost_price=unit_cost,
                    )
                )
            try:
                totals = calculate_sale(lines, payload.discount)
            except ValueError as exc:
                raise ValidationError(str(exc)) from exc
            amount_paid = money(payload.amount_paid)
            if amount_paid > totals.total:
                raise ValidationError("Amount paid cannot be more than the purchase total.")
            balance = money(totals.total - amount_paid)

            purchase = Purchase(
                purchase_number="",
                supplier_id=supplier.id,
                purchase_date=purchase_date,
                subtotal=totals.subtotal,
                discount=totals.discount,
                total=totals.total,
                amount_paid=amount_paid,
                balance=balance,
                payment_method=payload.payment_method,
                status="completed",
                notes=payload.notes,
            )
            session.add(purchase)
            session.flush()
            purchase.purchase_number = f"PUR-{purchase.id:06d}"

            for line in lines:
                product = products[line.product_id]
                session.add(
                    PurchaseItem(
                        purchase_id=purchase.id,
                        product_id=product.id,
                        product_name=line.product_name,
                        sku=line.sku,
                        quantity=line.quantity,
                        unit_cost=line.unit_price,
                        line_total=line.line_total,
                    )
                )
                product.quantity += line.quantity
                if payload.update_product_cost and line.unit_price > ZERO:
                    product.buying_price = line.unit_price
                session.add(
                    StockMovement(
                        product_id=product.id,
                        movement_type="purchase",
                        quantity_change=line.quantity,
                        quantity_after=product.quantity,
                        reference_type="purchase",
                        reference_id=purchase.id,
                        note=f"Purchase {purchase.purchase_number}",
                    )
                )
            audit(
                session,
                "purchase.created",
                entity_type="purchase",
                entity_id=purchase.id,
                description=f"Purchase {purchase.purchase_number}: {totals.total:,.2f}",
                details={
                    "supplier": supplier.name,
                    "total": str(totals.total),
                    "paid": str(amount_paid),
                    "balance": str(balance),
                },
            )
            return PurchaseDetail(
                id=purchase.id,
                purchase_number=purchase.purchase_number,
                purchase_date=purchase.purchase_date,
                supplier_id=supplier.id,
                supplier_name=supplier.name,
                item_count=len(lines),
                subtotal=totals.subtotal,
                discount=totals.discount,
                total=totals.total,
                amount_paid=amount_paid,
                balance=balance,
                payment_method=purchase.payment_method,
                status=purchase.status,
                notes=purchase.notes,
                items=[
                    PurchaseItemRow(
                        id=0,
                        product_id=line.product_id,
                        product_name=line.product_name,
                        sku=line.sku,
                        quantity=line.quantity,
                        unit_cost=line.unit_price,
                        line_total=line.line_total,
                    )
                    for line in lines
                ],
            )

    def void_purchase(self, purchase_id: int, reason: str = "") -> None:
        with self.db.transaction() as session:
            purchase = session.get(Purchase, purchase_id)
            if not purchase:
                raise NotFoundError("Purchase was not found.")
            if purchase.status != "completed":
                raise ValidationError("Only completed purchases can be voided.")
            payment_count = int(
                session.scalar(
                    select(func.count(SupplierPayment.id)).where(
                        SupplierPayment.purchase_id == purchase.id
                    )
                )
                or 0
            )
            if payment_count:
                raise ValidationError(
                    "This purchase has supplier payments recorded and cannot be voided."
                )
            products = {
                product.id: product
                for product in session.scalars(
                    select(Product).where(
                        Product.id.in_([item.product_id for item in purchase.items if item.product_id])
                    ).with_for_update()
                ).all()
            }
            for item in purchase.items:
                if not item.product_id or item.product_id not in products:
                    continue
                product = products[item.product_id]
                if product.quantity < item.quantity:
                    raise ValidationError(
                        f"Cannot void this purchase: stock for {product.name} has already "
                        "been sold. Void related sales first, or adjust stock manually."
                    )
            for item in purchase.items:
                product = products.get(item.product_id) if item.product_id else None
                if product:
                    product.quantity -= item.quantity
                    session.add(
                        StockMovement(
                            product_id=product.id,
                            movement_type="purchase_void",
                            quantity_change=-item.quantity,
                            quantity_after=product.quantity,
                            reference_type="purchase",
                            reference_id=purchase.id,
                            note=f"Voided purchase {purchase.purchase_number}",
                        )
                    )
            purchase.status = "voided"
            purchase.balance = ZERO
            audit(
                session,
                "purchase.voided",
                entity_type="purchase",
                entity_id=purchase.id,
                description=f"Purchase {purchase.purchase_number} voided. {reason}".strip(),
                details={"reason": reason},
            )

    # --------------------------------------------------------------- internals
    @staticmethod
    def _item_counts(session, ids: list[int]) -> dict[int, int]:  # noqa: ANN001
        if not ids:
            return {}
        return dict(
            session.execute(
                select(PurchaseItem.purchase_id, func.count(PurchaseItem.id))
                .where(PurchaseItem.purchase_id.in_(ids))
                .group_by(PurchaseItem.purchase_id)
            ).all()
        )

    @staticmethod
    def _purchase_row(purchase: Purchase, supplier_name: str, item_count: int) -> PurchaseRow:
        return PurchaseRow(
            id=purchase.id,
            purchase_number=purchase.purchase_number,
            purchase_date=purchase.purchase_date,
            supplier_id=purchase.supplier_id,
            supplier_name=supplier_name,
            item_count=int(item_count),
            subtotal=money(purchase.subtotal),
            discount=money(purchase.discount),
            total=money(purchase.total),
            amount_paid=money(purchase.amount_paid),
            balance=money(purchase.balance),
            payment_method=purchase.payment_method,
            status=purchase.status,
            notes=purchase.notes,
        )
