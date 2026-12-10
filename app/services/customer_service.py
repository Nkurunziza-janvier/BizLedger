"""Customers, outstanding balances and customer payment allocation."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, func, or_, select

from app.core.errors import NotFoundError, PaymentError, ValidationError
from app.core.money import ZERO, money
from app.database.database import Database
from app.models import Customer, CustomerPayment, Sale, SaleItem
from app.schemas import CustomerInput, PaymentInput
from app.services.base import audit, now_or, paginate, validate_input
from app.services.dto import (
    CustomerDetail,
    CustomerRow,
    PageResult,
    PaymentResult,
    PaymentRow,
    SaleRow,
)


class CustomerService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------ reads
    def list_customers(
        self,
        *,
        search: str = "",
        page: int = 1,
        page_size: int = 25,
        include_archived: bool = False,
    ) -> PageResult[CustomerRow]:
        term = (search or "").strip()
        filters = [] if include_archived else [Customer.is_active.is_(True)]
        if term:
            pattern = f"%{term}%"
            filters.append(
                or_(
                    Customer.name.ilike(pattern),
                    Customer.phone.ilike(pattern),
                    Customer.email.ilike(pattern),
                )
            )
        with self.db.session() as session:
            total = int(session.scalar(select(func.count(Customer.id)).where(*filters)) or 0)
            customers = session.scalars(
                paginate(select(Customer).where(*filters).order_by(Customer.name), page, page_size)
            ).all()
            aggregates = self._aggregates(session, [customer.id for customer in customers])
            items = [self._row(customer, aggregates.get(customer.id, {})) for customer in customers]
        return PageResult(items=items, total=total, page=max(1, page), page_size=page_size)

    def list_debts(
        self,
        *,
        search: str = "",
        page: int = 1,
        page_size: int = 25,
    ) -> PageResult[CustomerRow]:
        term = (search or "").strip()
        with self.db.session() as session:
            aggregates = self._aggregates(session, None)
            debtors = [
                (customer, aggregates.get(customer.id, {}))
                for customer in session.scalars(
                    select(Customer).where(Customer.is_active.is_(True))
                ).all()
                if aggregates.get(customer.id, {}).get("outstanding", ZERO) > ZERO
            ]
            if term:
                pattern = term.lower()
                debtors = [
                    pair
                    for pair in debtors
                    if pattern in pair[0].name.lower() or pattern in (pair[0].phone or "").lower()
                ]
            debtors.sort(key=lambda pair: pair[1].get("outstanding", ZERO), reverse=True)
            total = len(debtors)
            page = max(1, page)
            start = (page - 1) * page_size
            selected = debtors[start : start + page_size]
            items = [self._row(customer, values) for customer, values in selected]
        return PageResult(items=items, total=total, page=page, page_size=page_size)

    def total_outstanding(self) -> Decimal:
        with self.db.session() as session:
            value = session.scalar(
                select(func.coalesce(func.sum(Sale.balance), 0)).where(
                    Sale.status == "completed", Sale.balance > 0
                )
            )
        return money(value or 0)

    def debtor_count(self) -> int:
        with self.db.session() as session:
            count = session.scalar(
                select(func.count(func.distinct(Sale.customer_id))).where(
                    Sale.status == "completed",
                    Sale.balance > 0,
                    Sale.customer_id.is_not(None),
                )
            )
        return int(count or 0)

    def get_customer(self, customer_id: int) -> CustomerRow:
        with self.db.session() as session:
            customer = session.get(Customer, customer_id)
            if not customer:
                raise NotFoundError("Customer was not found.")
            values = self._aggregates(session, [customer_id]).get(customer_id, {})
            return self._row(customer, values)

    def get_detail(self, customer_id: int) -> CustomerDetail:
        with self.db.session() as session:
            customer = session.get(Customer, customer_id)
            if not customer:
                raise NotFoundError("Customer was not found.")
            values = self._aggregates(session, [customer_id]).get(customer_id, {})
            row = self._row(customer, values)
            item_counts = dict(
                session.execute(
                    select(SaleItem.sale_id, func.count(SaleItem.id))
                    .join(Sale, Sale.id == SaleItem.sale_id)
                    .where(Sale.customer_id == customer_id)
                    .group_by(SaleItem.sale_id)
                ).all()
            )
            sales = session.scalars(
                select(Sale)
                .where(Sale.customer_id == customer_id)
                .order_by(Sale.sale_date.desc())
                .limit(500)
            ).all()
            sale_rows = [
                SaleRow(
                    id=sale.id,
                    receipt_number=sale.receipt_number,
                    sale_date=sale.sale_date,
                    customer_id=customer_id,
                    customer_name=customer.name,
                    item_count=int(item_counts.get(sale.id, 0)),
                    subtotal=money(sale.subtotal),
                    discount=money(sale.discount),
                    total=money(sale.total),
                    amount_paid=money(sale.amount_paid),
                    balance=money(sale.balance),
                    payment_method=sale.payment_method,
                    status=sale.status,
                    notes=sale.notes,
                )
                for sale in sales
            ]
            payments = session.scalars(
                select(CustomerPayment)
                .where(CustomerPayment.customer_id == customer_id)
                .order_by(CustomerPayment.payment_date.desc())
                .limit(500)
            ).all()
            payment_rows = [
                PaymentRow(
                    id=payment.id,
                    amount=money(payment.amount),
                    payment_method=payment.payment_method,
                    payment_date=payment.payment_date,
                    notes=payment.notes,
                    reference=(
                        session.get(Sale, payment.sale_id).receipt_number
                        if payment.sale_id
                        else "On account"
                    ),
                )
                for payment in payments
            ]
        return CustomerDetail(customer=row, sales=sale_rows, payments=payment_rows)

    # ----------------------------------------------------------------- writes
    def create_customer(self, data: CustomerInput | dict[str, Any]) -> int:
        payload = validate_input(CustomerInput, data)
        with self.db.transaction() as session:
            customer = Customer(
                name=payload.name,
                phone=payload.phone,
                email=payload.email,
                address=payload.address,
                notes=payload.notes,
            )
            session.add(customer)
            session.flush()
            audit(
                session,
                "customer.created",
                entity_type="customer",
                entity_id=customer.id,
                description=f"Customer added: {customer.name}",
            )
            return customer.id

    def update_customer(self, customer_id: int, data: CustomerInput | dict[str, Any]) -> None:
        payload = validate_input(CustomerInput, data)
        with self.db.transaction() as session:
            customer = session.get(Customer, customer_id)
            if not customer:
                raise NotFoundError("Customer was not found.")
            customer.name = payload.name
            customer.phone = payload.phone
            customer.email = payload.email
            customer.address = payload.address
            customer.notes = payload.notes
            audit(
                session,
                "customer.updated",
                entity_type="customer",
                entity_id=customer.id,
                description=f"Customer updated: {customer.name}",
            )

    def archive_customer(self, customer_id: int) -> None:
        with self.db.transaction() as session:
            customer = session.get(Customer, customer_id)
            if not customer:
                raise NotFoundError("Customer was not found.")
            outstanding = session.scalar(
                select(func.coalesce(func.sum(Sale.balance), 0)).where(
                    Sale.customer_id == customer_id, Sale.status == "completed"
                )
            ) or 0
            if money(outstanding) > ZERO:
                raise ValidationError(
                    "This customer still owes money. Record the payment before archiving them."
                )
            customer.is_active = False
            audit(
                session,
                "customer.archived",
                entity_type="customer",
                entity_id=customer.id,
                description=f"Customer archived: {customer.name}",
            )

    def record_payment(
        self, customer_id: int, data: PaymentInput | dict[str, Any]
    ) -> PaymentResult:
        payload = validate_input(PaymentInput, data)
        amount = money(payload.amount)
        if amount <= ZERO:
            raise PaymentError("Enter a payment amount greater than zero.")
        payment_date = now_or(payload.payment_date)
        with self.db.transaction() as session:
            customer = session.get(Customer, customer_id)
            if not customer or not customer.is_active:
                raise NotFoundError("Customer was not found.")
            query = (
                select(Sale)
                .where(
                    Sale.customer_id == customer_id,
                    Sale.status == "completed",
                    Sale.balance > 0,
                )
                .order_by(Sale.sale_date.asc(), Sale.id.asc())
                .with_for_update()
            )
            if payload.sale_id is not None:
                query = query.where(Sale.id == payload.sale_id)
            sales = list(session.scalars(query).all())
            if not sales:
                raise PaymentError("This customer has no outstanding balance.")
            total_due = money(sum((sale.balance for sale in sales), ZERO))
            if amount > total_due:
                raise PaymentError(
                    f"Payment cannot be more than the outstanding balance "
                    f"({total_due:,.2f})."
                )

            remaining = amount
            allocations: list[tuple[int, Decimal]] = []
            for sale in sales:
                if remaining <= ZERO:
                    break
                allocation = min(remaining, money(sale.balance))
                if allocation <= ZERO:
                    continue
                sale.amount_paid = money(sale.amount_paid + allocation)
                sale.balance = money(sale.balance - allocation)
                session.add(
                    CustomerPayment(
                        customer_id=customer_id,
                        sale_id=sale.id,
                        amount=allocation,
                        payment_method=payload.payment_method,
                        payment_date=payment_date,
                        notes=payload.notes,
                    )
                )
                allocations.append((sale.id, allocation))
                remaining = money(remaining - allocation)

            if remaining > ZERO:
                raise PaymentError("The payment could not be fully allocated.")
            audit(
                session,
                "customer.payment",
                entity_type="customer",
                entity_id=customer_id,
                description=f"Payment received from {customer.name}: {amount:,.2f}",
                details={"allocations": allocations, "method": payload.payment_method},
            )
            return PaymentResult(amount=amount, allocations=allocations)

    # --------------------------------------------------------------- internals
    @staticmethod
    def _aggregates(session, customer_ids: list[int] | None) -> dict[int, dict]:  # noqa: ANN001
        sales_query = select(
            Sale.customer_id,
            func.coalesce(func.sum(Sale.total), 0),
            func.coalesce(func.sum(Sale.amount_paid), 0),
            func.coalesce(func.sum(Sale.balance), 0),
            func.count(Sale.id),
            func.max(Sale.sale_date),
        ).where(Sale.status == "completed", Sale.customer_id.is_not(None))
        if customer_ids is not None:
            if not customer_ids:
                return {}
            sales_query = sales_query.where(Sale.customer_id.in_(customer_ids))
        sales_query = sales_query.group_by(Sale.customer_id)

        result: dict[int, dict] = {}
        for cid, total, paid, balance, count, last in session.execute(sales_query).all():
            # Sale.amount_paid already includes every allocated customer payment,
            # so it is the single source of truth for money received. Adding the
            # CustomerPayment rows on top would count instalments twice.
            result[cid] = {
                "total_purchases": money(total),
                "total_paid": money(paid),
                "outstanding": money(balance),
                "transaction_count": int(count),
                "last_activity": last,
            }
        return result

    @staticmethod
    def _row(customer: Customer, values: dict) -> CustomerRow:
        return CustomerRow(
            id=customer.id,
            name=customer.name,
            phone=customer.phone,
            email=customer.email,
            address=customer.address,
            notes=customer.notes,
            total_purchases=money(values.get("total_purchases", 0)),
            total_paid=money(values.get("total_paid", 0)),
            outstanding=money(values.get("outstanding", 0)),
            transaction_count=int(values.get("transaction_count", 0)),
            last_activity=values.get("last_activity"),
            is_active=customer.is_active,
        )
