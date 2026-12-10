"""Business expense tracking, totals and category breakdowns."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select

from app.core.constants import PAYMENT_METHODS
from app.core.errors import NotFoundError, ValidationError
from app.core.formatting import start_of_day
from app.core.money import ZERO, money
from app.database.database import Database
from app.models import Category, Expense
from app.schemas import ExpenseInput
from app.services.base import audit, now_or, paginate, validate_input
from app.services.dto import CategorySlice, ExpenseRow, ExpenseStats, PageResult


class ExpenseService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------ reads
    def list_expenses(
        self,
        *,
        search: str = "",
        period: str = "all",
        category_id: int | None = None,
        page: int = 1,
        page_size: int = 25,
        include_voided: bool = False,
    ) -> PageResult[ExpenseRow]:
        filters = []
        if not include_voided:
            filters.append(Expense.status == "active")
        now = datetime.now()
        if period == "today":
            filters.append(Expense.expense_date >= start_of_day(now))
        elif period == "week":
            monday = (now - timedelta(days=now.weekday())).date()
            filters.append(Expense.expense_date >= datetime.combine(monday, time.min))
        elif period == "month":
            filters.append(Expense.expense_date >= datetime(now.year, now.month, 1))
        if category_id:
            filters.append(Expense.category_id == category_id)
        term = (search or "").strip()
        if term:
            pattern = f"%{term}%"
            filters.append(
                or_(
                    Expense.title.ilike(pattern),
                    Expense.notes.ilike(pattern),
                    Category.name.ilike(pattern),
                )
            )
        base = (
            select(Expense, Category.name)
            .outerjoin(Category, Expense.category_id == Category.id)
            .where(*filters)
        )
        count_stmt = (
            select(func.count(Expense.id))
            .outerjoin(Category, Expense.category_id == Category.id)
            .where(*filters)
        )
        with self.db.session() as session:
            total = int(session.scalar(count_stmt) or 0)
            rows = session.execute(
                base.order_by(Expense.expense_date.desc(), Expense.id.desc())
                .offset((max(1, page) - 1) * page_size)
                .limit(page_size)
            ).all()
            items = [self._row(expense, category) for expense, category in rows]
        return PageResult(items=items, total=total, page=max(1, page), page_size=page_size)

    def get_expense(self, expense_id: int) -> ExpenseRow:
        with self.db.session() as session:
            row = session.execute(
                select(Expense, Category.name)
                .outerjoin(Category, Expense.category_id == Category.id)
                .where(Expense.id == expense_id)
            ).first()
            if not row:
                raise NotFoundError("Expense was not found.")
            return self._row(*row)

    def stats(self) -> ExpenseStats:
        now = datetime.now()
        today_start = start_of_day(now)
        monday = datetime.combine((now - timedelta(days=now.weekday())).date(), time.min)
        month_start = datetime(now.year, now.month, 1)
        with self.db.session() as session:
            def total_since(start: datetime) -> Decimal:
                value = session.scalar(
                    select(func.coalesce(func.sum(Expense.amount), 0)).where(
                        Expense.status == "active", Expense.expense_date >= start
                    )
                )
                return money(value or 0)

            count = int(
                session.scalar(
                    select(func.count(Expense.id)).where(
                        Expense.status == "active", Expense.expense_date >= today_start
                    )
                )
                or 0
            )
        return ExpenseStats(
            today=total_since(today_start),
            this_week=total_since(monday),
            this_month=total_since(month_start),
            today_count=count,
        )

    def breakdown(self, start: datetime | None = None, end: datetime | None = None) -> list[CategorySlice]:
        filters = [Expense.status == "active"]
        if start:
            filters.append(Expense.expense_date >= start)
        if end:
            filters.append(Expense.expense_date < end)
        with self.db.session() as session:
            rows = session.execute(
                select(
                    func.coalesce(Category.name, "Uncategorised"),
                    func.coalesce(func.sum(Expense.amount), 0),
                )
                .outerjoin(Category, Expense.category_id == Category.id)
                .where(*filters)
                .group_by(func.coalesce(Category.name, "Uncategorised"))
                .order_by(func.sum(Expense.amount).desc())
            ).all()
            return [CategorySlice(label=label, value=money(value)) for label, value in rows if value]

    # ----------------------------------------------------------------- writes
    def create_expense(self, data: ExpenseInput | dict[str, Any]) -> int:
        payload = validate_input(ExpenseInput, data)
        if payload.payment_method not in PAYMENT_METHODS:
            raise ValidationError("Choose a valid payment method.")
        with self.db.transaction() as session:
            self._validate_category(session, payload.category_id)
            expense = Expense(
                title=payload.title,
                amount=money(payload.amount),
                category_id=payload.category_id,
                expense_date=now_or(payload.expense_date),
                payment_method=payload.payment_method,
                notes=payload.notes,
                status="active",
            )
            session.add(expense)
            session.flush()
            audit(
                session,
                "expense.created",
                entity_type="expense",
                entity_id=expense.id,
                description=f"Expense recorded: {expense.title} — {expense.amount:,.2f}",
            )
            return expense.id

    def update_expense(self, expense_id: int, data: ExpenseInput | dict[str, Any]) -> None:
        payload = validate_input(ExpenseInput, data)
        if payload.payment_method not in PAYMENT_METHODS:
            raise ValidationError("Choose a valid payment method.")
        with self.db.transaction() as session:
            expense = session.get(Expense, expense_id)
            if not expense:
                raise NotFoundError("Expense was not found.")
            if expense.status != "active":
                raise ValidationError("Voided expenses cannot be edited.")
            self._validate_category(session, payload.category_id)
            expense.title = payload.title
            expense.amount = money(payload.amount)
            expense.category_id = payload.category_id
            expense.expense_date = now_or(payload.expense_date)
            expense.payment_method = payload.payment_method
            expense.notes = payload.notes
            audit(
                session,
                "expense.updated",
                entity_type="expense",
                entity_id=expense.id,
                description=f"Expense updated: {expense.title}",
            )

    def void_expense(self, expense_id: int, reason: str = "") -> None:
        with self.db.transaction() as session:
            expense = session.get(Expense, expense_id)
            if not expense:
                raise NotFoundError("Expense was not found.")
            if expense.status == "voided":
                raise ValidationError("This expense is already voided.")
            expense.status = "voided"
            audit(
                session,
                "expense.voided",
                entity_type="expense",
                entity_id=expense.id,
                description=f"Expense voided: {expense.title}. {reason}".strip(),
                details={"reason": reason},
            )

    # --------------------------------------------------------------- internals
    @staticmethod
    def _validate_category(session, category_id: int | None) -> None:  # noqa: ANN001
        if category_id is not None:
            category = session.get(Category, category_id)
            if not category or category.category_type != "expense":
                raise ValidationError("Choose a valid expense category.")

    @staticmethod
    def _row(expense: Expense, category_name: str | None) -> ExpenseRow:
        return ExpenseRow(
            id=expense.id,
            title=expense.title,
            amount=money(expense.amount),
            category_id=expense.category_id,
            category_name=category_name or "Uncategorised",
            expense_date=expense.expense_date,
            payment_method=expense.payment_method,
            notes=expense.notes,
            status=expense.status,
        )
