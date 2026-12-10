"""Suppliers, money owed and supplier payment allocation."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select

from app.core.errors import NotFoundError, PaymentError, ValidationError
from app.core.money import ZERO, money
from app.database.database import Database
from app.models import Purchase, Supplier, SupplierPayment
from app.schemas import PaymentInput, SupplierInput
from app.services.base import audit, now_or, paginate, validate_input
from app.services.dto import (
    PageResult,
    PaymentResult,
    PaymentRow,
    PurchaseRow,
    SupplierDetail,
    SupplierRow,
)


class SupplierService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------ reads
    def list_suppliers(
        self,
        *,
        search: str = "",
        page: int = 1,
        page_size: int = 25,
        include_archived: bool = False,
    ) -> PageResult[SupplierRow]:
        filters = [] if include_archived else [Supplier.is_active.is_(True)]
        term = (search or "").strip()
        if term:
            pattern = f"%{term}%"
            filters.append(
                or_(
                    Supplier.name.ilike(pattern),
                    Supplier.phone.ilike(pattern),
                    Supplier.email.ilike(pattern),
                )
            )
        with self.db.session() as session:
            total = int(session.scalar(select(func.count(Supplier.id)).where(*filters)) or 0)
            suppliers = session.scalars(
                paginate(
                    select(Supplier).where(*filters).order_by(Supplier.name), page, page_size
                )
            ).all()
            aggregates = self._aggregates(session, [supplier.id for supplier in suppliers])
            items = [self._row(supplier, aggregates.get(supplier.id, {})) for supplier in suppliers]
        return PageResult(items=items, total=total, page=max(1, page), page_size=page_size)

    def list_debts(
        self,
        *,
        search: str = "",
        page: int = 1,
        page_size: int = 25,
    ) -> PageResult[SupplierRow]:
        term = (search or "").strip()
        with self.db.session() as session:
            aggregates = self._aggregates(session, None)
            rows = [
                (supplier, aggregates.get(supplier.id, {}))
                for supplier in session.scalars(
                    select(Supplier).where(Supplier.is_active.is_(True))
                ).all()
                if aggregates.get(supplier.id, {}).get("outstanding", ZERO) > ZERO
            ]
            if term:
                pattern = term.lower()
                rows = [
                    pair
                    for pair in rows
                    if pattern in pair[0].name.lower() or pattern in (pair[0].phone or "").lower()
                ]
            rows.sort(key=lambda pair: pair[1].get("outstanding", ZERO), reverse=True)
            total = len(rows)
            page = max(1, page)
            start = (page - 1) * page_size
            items = [self._row(supplier, values) for supplier, values in rows[start : start + page_size]]
        return PageResult(items=items, total=total, page=page, page_size=page_size)

    def total_outstanding(self) -> Decimal:
        with self.db.session() as session:
            value = session.scalar(
                select(func.coalesce(func.sum(Purchase.balance), 0)).where(
                    Purchase.status == "completed", Purchase.balance > 0
                )
            )
        return money(value or 0)

    def owed_supplier_count(self) -> int:
        with self.db.session() as session:
            count = session.scalar(
                select(func.count(func.distinct(Purchase.supplier_id))).where(
                    Purchase.status == "completed", Purchase.balance > 0
                )
            )
        return int(count or 0)

    def get_supplier(self, supplier_id: int) -> SupplierRow:
        with self.db.session() as session:
            supplier = session.get(Supplier, supplier_id)
            if not supplier:
                raise NotFoundError("Supplier was not found.")
            values = self._aggregates(session, [supplier_id]).get(supplier_id, {})
            return self._row(supplier, values)

    def get_detail(self, supplier_id: int) -> SupplierDetail:
        with self.db.session() as session:
            supplier = session.get(Supplier, supplier_id)
            if not supplier:
                raise NotFoundError("Supplier was not found.")
            values = self._aggregates(session, [supplier_id]).get(supplier_id, {})
            row = self._row(supplier, values)
            purchases = session.scalars(
                select(Purchase)
                .where(Purchase.supplier_id == supplier_id)
                .order_by(Purchase.purchase_date.desc())
                .limit(500)
            ).all()
            purchase_rows = [
                PurchaseRow(
                    id=purchase.id,
                    purchase_number=purchase.purchase_number,
                    purchase_date=purchase.purchase_date,
                    supplier_id=supplier_id,
                    supplier_name=supplier.name,
                    item_count=len(purchase.items),
                    subtotal=money(purchase.subtotal),
                    discount=money(purchase.discount),
                    total=money(purchase.total),
                    amount_paid=money(purchase.amount_paid),
                    balance=money(purchase.balance),
                    payment_method=purchase.payment_method,
                    status=purchase.status,
                    notes=purchase.notes,
                )
                for purchase in purchases
            ]
            payments = session.scalars(
                select(SupplierPayment)
                .where(SupplierPayment.supplier_id == supplier_id)
                .order_by(SupplierPayment.payment_date.desc())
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
                        session.get(Purchase, payment.purchase_id).purchase_number
                        if payment.purchase_id
                        else "On account"
                    ),
                )
                for payment in payments
            ]
        return SupplierDetail(supplier=row, purchases=purchase_rows, payments=payment_rows)

    # ----------------------------------------------------------------- writes
    def create_supplier(self, data: SupplierInput | dict[str, Any]) -> int:
        payload = validate_input(SupplierInput, data)
        with self.db.transaction() as session:
            supplier = Supplier(
                name=payload.name,
                phone=payload.phone,
                email=payload.email,
                address=payload.address,
                notes=payload.notes,
            )
            session.add(supplier)
            session.flush()
            audit(
                session,
                "supplier.created",
                entity_type="supplier",
                entity_id=supplier.id,
                description=f"Supplier added: {supplier.name}",
            )
            return supplier.id

    def update_supplier(self, supplier_id: int, data: SupplierInput | dict[str, Any]) -> None:
        payload = validate_input(SupplierInput, data)
        with self.db.transaction() as session:
            supplier = session.get(Supplier, supplier_id)
            if not supplier:
                raise NotFoundError("Supplier was not found.")
            supplier.name = payload.name
            supplier.phone = payload.phone
            supplier.email = payload.email
            supplier.address = payload.address
            supplier.notes = payload.notes
            audit(
                session,
                "supplier.updated",
                entity_type="supplier",
                entity_id=supplier.id,
                description=f"Supplier updated: {supplier.name}",
            )

    def archive_supplier(self, supplier_id: int) -> None:
        with self.db.transaction() as session:
            supplier = session.get(Supplier, supplier_id)
            if not supplier:
                raise NotFoundError("Supplier was not found.")
            outstanding = session.scalar(
                select(func.coalesce(func.sum(Purchase.balance), 0)).where(
                    Purchase.supplier_id == supplier_id, Purchase.status == "completed"
                )
            ) or 0
            if money(outstanding) > ZERO:
                raise ValidationError(
                    "You still owe this supplier money. Record the payment before archiving them."
                )
            supplier.is_active = False
            audit(
                session,
                "supplier.archived",
                entity_type="supplier",
                entity_id=supplier.id,
                description=f"Supplier archived: {supplier.name}",
            )

    def record_payment(
        self, supplier_id: int, data: PaymentInput | dict[str, Any]
    ) -> PaymentResult:
        payload = validate_input(PaymentInput, data)
        amount = money(payload.amount)
        if amount <= ZERO:
            raise PaymentError("Enter a payment amount greater than zero.")
        payment_date = now_or(payload.payment_date)
        with self.db.transaction() as session:
            supplier = session.get(Supplier, supplier_id)
            if not supplier or not supplier.is_active:
                raise NotFoundError("Supplier was not found.")
            query = (
                select(Purchase)
                .where(
                    Purchase.supplier_id == supplier_id,
                    Purchase.status == "completed",
                    Purchase.balance > 0,
                )
                .order_by(Purchase.purchase_date.asc(), Purchase.id.asc())
            )
            if payload.purchase_id is not None:
                query = query.where(Purchase.id == payload.purchase_id)
            purchases = list(session.scalars(query).all())
            if not purchases:
                raise PaymentError("You have no outstanding balance with this supplier.")
            total_due = money(sum((purchase.balance for purchase in purchases), ZERO))
            if amount > total_due:
                raise PaymentError(
                    f"Payment cannot be more than the outstanding balance ({total_due:,.2f})."
                )

            remaining = amount
            allocations: list[tuple[int, Decimal]] = []
            for purchase in purchases:
                if remaining <= ZERO:
                    break
                allocation = min(remaining, money(purchase.balance))
                if allocation <= ZERO:
                    continue
                purchase.amount_paid = money(purchase.amount_paid + allocation)
                purchase.balance = money(purchase.balance - allocation)
                session.add(
                    SupplierPayment(
                        supplier_id=supplier_id,
                        purchase_id=purchase.id,
                        amount=allocation,
                        payment_method=payload.payment_method,
                        payment_date=payment_date,
                        notes=payload.notes,
                    )
                )
                allocations.append((purchase.id, allocation))
                remaining = money(remaining - allocation)
            if remaining > ZERO:
                raise PaymentError("The payment could not be fully allocated.")
            audit(
                session,
                "supplier.payment",
                entity_type="supplier",
                entity_id=supplier_id,
                description=f"Payment made to {supplier.name}: {amount:,.2f}",
                details={"allocations": allocations, "method": payload.payment_method},
            )
            return PaymentResult(amount=amount, allocations=allocations)

    # --------------------------------------------------------------- internals
    @staticmethod
    def _aggregates(session, supplier_ids: list[int] | None) -> dict[int, dict]:  # noqa: ANN001
        purchase_query = select(
            Purchase.supplier_id,
            func.coalesce(func.sum(Purchase.total), 0),
            func.coalesce(func.sum(Purchase.amount_paid), 0),
            func.coalesce(func.sum(Purchase.balance), 0),
            func.count(Purchase.id),
            func.max(Purchase.purchase_date),
        ).where(Purchase.status == "completed")
        if supplier_ids is not None:
            if not supplier_ids:
                return {}
            purchase_query = purchase_query.where(Purchase.supplier_id.in_(supplier_ids))
        purchase_query = purchase_query.group_by(Purchase.supplier_id)

        result: dict[int, dict] = {}
        for sid, total, paid, balance, count, last in session.execute(purchase_query).all():
            # Purchase.amount_paid already includes every allocated supplier
            # payment, so adding SupplierPayment rows would double count them.
            result[sid] = {
                "total_purchases": money(total),
                "total_paid": money(paid),
                "outstanding": money(balance),
                "purchase_count": int(count),
                "last_activity": last,
            }
        return result

    @staticmethod
    def _row(supplier: Supplier, values: dict) -> SupplierRow:
        return SupplierRow(
            id=supplier.id,
            name=supplier.name,
            phone=supplier.phone,
            email=supplier.email,
            address=supplier.address,
            notes=supplier.notes,
            total_purchases=money(values.get("total_purchases", 0)),
            total_paid=money(values.get("total_paid", 0)),
            outstanding=money(values.get("outstanding", 0)),
            purchase_count=int(values.get("purchase_count", 0)),
            last_activity=values.get("last_activity"),
            is_active=supplier.is_active,
        )
