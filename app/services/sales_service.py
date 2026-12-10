"""Sales workflow, stock deduction, credit balances and voiding."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select

from app.calculations.sale_calculator import SaleLine, calculate_sale
from app.core.constants import PAYMENT_METHODS
from app.core.errors import InsufficientStockError, NotFoundError, ValidationError
from app.core.formatting import end_of_day, start_of_day
from app.core.money import ZERO, money
from app.database.database import Database
from app.models import Customer, CustomerPayment, Product, Sale, SaleItem, StockMovement
from app.schemas import SaleInput
from app.services.base import audit, now_or, paginate, validate_input
from app.services.dto import (
    PageResult,
    PaymentRow,
    SaleDetail,
    SaleItemRow,
    SaleRow,
    SalesStats,
)


class SalesService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------ reads
    def list_sales(
        self,
        *,
        search: str = "",
        period: str = "all",
        status: str = "all",
        customer_id: int | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> PageResult[SaleRow]:
        filters = []
        now = datetime.now()
        if period == "today":
            filters.append(Sale.sale_date >= start_of_day(now))
        elif period == "week":
            monday = (now - timedelta(days=now.weekday())).date()
            filters.append(Sale.sale_date >= datetime.combine(monday, time.min))
        elif period == "month":
            filters.append(Sale.sale_date >= datetime(now.year, now.month, 1))
        elif period == "credit":
            filters.append(Sale.status == "completed")
            filters.append(Sale.balance > 0)
        if status != "all":
            filters.append(Sale.status == status)
        if customer_id is not None:
            filters.append(Sale.customer_id == customer_id)
        term = (search or "").strip()
        if term:
            pattern = f"%{term}%"
            filters.append(
                or_(
                    Sale.receipt_number.ilike(pattern),
                    Sale.notes.ilike(pattern),
                    Customer.name.ilike(pattern),
                    Customer.phone.ilike(pattern),
                )
            )

        base = (
            select(Sale, Customer.name)
            .outerjoin(Customer, Sale.customer_id == Customer.id)
            .where(*filters)
        )
        count_stmt = (
            select(func.count(Sale.id))
            .outerjoin(Customer, Sale.customer_id == Customer.id)
            .where(*filters)
        )
        with self.db.session() as session:
            total = int(session.scalar(count_stmt) or 0)
            rows = session.execute(
                base.order_by(Sale.sale_date.desc(), Sale.id.desc()).offset(
                    (max(1, page) - 1) * page_size
                ).limit(page_size)
            ).all()
            ids = [row[0].id for row in rows]
            counts = self._item_counts(session, ids)
            items = [
                self._sale_row(sale, customer_name, counts.get(sale.id, 0))
                for sale, customer_name in rows
            ]
        return PageResult(items=items, total=total, page=max(1, page), page_size=page_size)

    def get_sale_detail(self, sale_id: int) -> SaleDetail:
        with self.db.session() as session:
            sale = session.get(Sale, sale_id)
            if not sale:
                raise NotFoundError("Sale was not found.")
            customer = session.get(Customer, sale.customer_id) if sale.customer_id else None
            counts = self._item_counts(session, [sale.id])
            row = self._sale_row(sale, customer.name if customer else "Walk-in customer", counts.get(sale.id, 0))
            item_rows = [
                SaleItemRow(
                    id=item.id,
                    product_id=item.product_id,
                    product_name=item.product_name,
                    sku=item.sku,
                    quantity=item.quantity,
                    unit_price=money(item.unit_price),
                    cost_price=money(item.cost_price),
                    line_total=money(item.line_total),
                )
                for item in sorted(sale.items, key=lambda item: item.id)
            ]
            payments = session.scalars(
                select(CustomerPayment)
                .where(CustomerPayment.sale_id == sale.id)
                .order_by(CustomerPayment.payment_date.desc(), CustomerPayment.id.desc())
            ).all()
            payment_rows = [
                PaymentRow(
                    id=payment.id,
                    amount=money(payment.amount),
                    payment_method=payment.payment_method,
                    payment_date=payment.payment_date,
                    notes=payment.notes,
                    reference=sale.receipt_number,
                )
                for payment in payments
            ]
            return SaleDetail(
                id=row.id,
                receipt_number=row.receipt_number,
                sale_date=row.sale_date,
                customer_id=row.customer_id,
                customer_name=row.customer_name,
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
                customer_phone=customer.phone if customer else "",
                customer_address=customer.address if customer else "",
                payments=payment_rows,
            )

    def stats(self) -> SalesStats:
        now = datetime.now()
        today = start_of_day(now)
        monday = datetime.combine((now - timedelta(days=now.weekday())).date(), time.min)
        month_start = datetime(now.year, now.month, 1)
        with self.db.session() as session:
            def total_since(start: datetime) -> Decimal:
                value = session.scalar(
                    select(func.coalesce(func.sum(Sale.total), 0)).where(
                        Sale.status == "completed", Sale.sale_date >= start
                    )
                )
                return money(value or 0)

            today_total = total_since(today)
            week_total = total_since(monday)
            month_total = total_since(month_start)
            outstanding = session.scalar(
                select(func.coalesce(func.sum(Sale.balance), 0)).where(
                    Sale.status == "completed", Sale.balance > 0
                )
            ) or 0
            today_count = session.scalar(
                select(func.count(Sale.id)).where(
                    Sale.status == "completed", Sale.sale_date >= today
                )
            ) or 0
        return SalesStats(
            today=today_total,
            this_week=week_total,
            this_month=month_total,
            outstanding=money(outstanding),
            today_count=int(today_count),
        )

    # ----------------------------------------------------------------- writes
    def create_sale(self, data: SaleInput | dict[str, Any]) -> SaleDetail:
        payload = validate_input(SaleInput, data)
        if payload.payment_method not in PAYMENT_METHODS:
            raise ValidationError("Choose a valid payment method.")
        if len({item.product_id for item in payload.items}) != len(payload.items):
            raise ValidationError("The same product was added more than once. Merge the quantities first.")

        sale_date = now_or(payload.sale_date)
        with self.db.transaction() as session:
            customer: Customer | None = None
            if payload.customer_id is not None:
                customer = session.get(Customer, payload.customer_id)
                if not customer or not customer.is_active:
                    raise ValidationError("Choose a valid customer.")

            product_ids = [item.product_id for item in payload.items]
            products = {
                product.id: product
                for product in session.scalars(
                    select(Product).where(Product.id.in_(product_ids)).with_for_update()
                ).all()
            }
            lines: list[SaleLine] = []
            for item in payload.items:
                product = products.get(item.product_id)
                if not product or not product.is_active:
                    raise ValidationError("One of the selected products is no longer available.")
                if item.quantity > product.quantity:
                    raise InsufficientStockError(
                        f"Not enough stock for {product.name}. "
                        f"Available: {product.quantity}, requested: {item.quantity}."
                    )
                unit_price = money(item.unit_price if item.unit_price is not None else product.selling_price)
                if unit_price < ZERO:
                    raise ValidationError("Price cannot be negative.")
                lines.append(
                    SaleLine(
                        product_id=product.id,
                        product_name=product.name,
                        sku=product.sku,
                        quantity=item.quantity,
                        unit_price=unit_price,
                        cost_price=money(product.buying_price),
                    )
                )

            try:
                totals = calculate_sale(lines, payload.discount)
            except ValueError as exc:
                raise ValidationError(str(exc)) from exc

            amount_paid = money(payload.amount_paid)
            if amount_paid > totals.total:
                raise ValidationError("Amount paid cannot be more than the sale total.")
            balance = money(totals.total - amount_paid)
            if balance > ZERO and customer is None:
                raise ValidationError(
                    "Choose a customer when part or all of the sale is not paid."
                )

            sale = Sale(
                receipt_number="",
                customer_id=customer.id if customer else None,
                sale_date=sale_date,
                subtotal=totals.subtotal,
                discount=totals.discount,
                total=totals.total,
                amount_paid=amount_paid,
                balance=balance,
                payment_method=payload.payment_method,
                status="completed",
                notes=payload.notes,
            )
            session.add(sale)
            session.flush()
            sale.receipt_number = f"INV-{sale.id:06d}"

            for line in lines:
                product = products[line.product_id]
                session.add(
                    SaleItem(
                        sale_id=sale.id,
                        product_id=line.product_id,
                        product_name=line.product_name,
                        sku=line.sku,
                        quantity=line.quantity,
                        unit_price=line.unit_price,
                        cost_price=line.cost_price,
                        line_total=line.line_total,
                    )
                )
                product.quantity -= line.quantity
                session.add(
                    StockMovement(
                        product_id=product.id,
                        movement_type="sale",
                        quantity_change=-line.quantity,
                        quantity_after=product.quantity,
                        reference_type="sale",
                        reference_id=sale.id,
                        note=f"Sale {sale.receipt_number}",
                    )
                )

            audit(
                session,
                "sale.created",
                entity_type="sale",
                entity_id=sale.id,
                description=f"Sale {sale.receipt_number}: {totals.total:,.2f}",
                details={
                    "total": str(totals.total),
                    "paid": str(amount_paid),
                    "balance": str(balance),
                    "items": len(lines),
                },
            )
            customer_name = customer.name if customer else "Walk-in customer"
            detail = SaleDetail(
                id=sale.id,
                receipt_number=sale.receipt_number,
                sale_date=sale.sale_date,
                customer_id=sale.customer_id,
                customer_name=customer_name,
                item_count=len(lines),
                subtotal=totals.subtotal,
                discount=totals.discount,
                total=totals.total,
                amount_paid=amount_paid,
                balance=balance,
                payment_method=sale.payment_method,
                status=sale.status,
                notes=sale.notes,
                items=[
                    SaleItemRow(
                        id=0,
                        product_id=line.product_id,
                        product_name=line.product_name,
                        sku=line.sku,
                        quantity=line.quantity,
                        unit_price=line.unit_price,
                        cost_price=line.cost_price,
                        line_total=line.line_total,
                    )
                    for line in lines
                ],
                customer_phone=customer.phone if customer else "",
                customer_address=customer.address if customer else "",
            )
            return detail

    def void_sale(self, sale_id: int, reason: str = "") -> None:
        with self.db.transaction() as session:
            sale = session.get(Sale, sale_id)
            if not sale:
                raise NotFoundError("Sale was not found.")
            if sale.status != "completed":
                raise ValidationError("Only completed sales can be voided.")
            payment_count = int(
                session.scalar(
                    select(func.count(CustomerPayment.id)).where(
                        CustomerPayment.sale_id == sale.id
                    )
                )
                or 0
            )
            if payment_count:
                raise ValidationError(
                    "This sale has customer payments recorded. It cannot be voided "
                    "because the payment history would no longer match. Record a refund instead."
                )
            products = {
                product.id: product
                for product in session.scalars(
                    select(Product).where(
                        Product.id.in_([item.product_id for item in sale.items if item.product_id])
                    ).with_for_update()
                ).all()
            }
            for item in sale.items:
                product = products.get(item.product_id) if item.product_id else None
                if product:
                    product.quantity += item.quantity
                    session.add(
                        StockMovement(
                            product_id=product.id,
                            movement_type="sale_void",
                            quantity_change=item.quantity,
                            quantity_after=product.quantity,
                            reference_type="sale",
                            reference_id=sale.id,
                            note=f"Voided sale {sale.receipt_number}",
                        )
                    )
            sale.status = "voided"
            sale.balance = ZERO
            audit(
                session,
                "sale.voided",
                entity_type="sale",
                entity_id=sale.id,
                description=f"Sale {sale.receipt_number} voided. {reason}".strip(),
                details={"reason": reason},
            )

    # --------------------------------------------------------------- internals
    @staticmethod
    def _item_counts(session, sale_ids: list[int]) -> dict[int, int]:  # noqa: ANN001
        if not sale_ids:
            return {}
        return dict(
            session.execute(
                select(SaleItem.sale_id, func.count(SaleItem.id))
                .where(SaleItem.sale_id.in_(sale_ids))
                .group_by(SaleItem.sale_id)
            ).all()
        )

    @staticmethod
    def _sale_row(sale: Sale, customer_name: str | None, item_count: int) -> SaleRow:
        return SaleRow(
            id=sale.id,
            receipt_number=sale.receipt_number,
            sale_date=sale.sale_date,
            customer_id=sale.customer_id,
            customer_name=customer_name or "Walk-in customer",
            item_count=int(item_count),
            subtotal=money(sale.subtotal),
            discount=money(sale.discount),
            total=money(sale.total),
            amount_paid=money(sale.amount_paid),
            balance=money(sale.balance),
            payment_method=sale.payment_method,
            status=sale.status,
            notes=sale.notes,
        )
