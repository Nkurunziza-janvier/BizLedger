"""Dashboard aggregates calculated from real transactions only."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.calculations.profit import calculate_profit
from app.core.formatting import start_of_day
from app.core.money import ZERO, money, percent_change
from app.database.database import Database
from app.models import Category, Customer, Expense, Product, Purchase, Sale, SaleItem
from app.services.dto import (
    ActivityItem,
    CategorySlice,
    DashboardData,
    StockAlert,
    TrendPoint,
)


class DashboardService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def load(self) -> DashboardData:
        now = datetime.now()
        today = start_of_day(now)
        tomorrow = today + timedelta(days=1)
        yesterday = today - timedelta(days=1)
        month_start = datetime(now.year, now.month, 1)

        with self.db.session() as session:
            today_sales = self._sales_total(session, today, tomorrow)
            yesterday_sales = self._sales_total(session, yesterday, today)
            today_revenue, today_cogs, today_estimate = self._revenue_and_cogs(
                session, today, tomorrow
            )
            month_revenue, month_cogs, month_estimate = self._revenue_and_cogs(
                session, month_start, tomorrow
            )
            today_expenses = self._expense_total(session, today, tomorrow)
            month_expenses = self._expense_total(session, month_start, tomorrow)
            month_sales = self._sales_total(session, month_start, tomorrow)

            customer_owing = money(
                session.scalar(
                    select(func.coalesce(func.sum(Sale.balance), 0)).where(
                        Sale.status == "completed", Sale.balance > 0
                    )
                )
                or 0
            )
            owing_count = int(
                session.scalar(
                    select(func.count(func.distinct(Sale.customer_id))).where(
                        Sale.status == "completed",
                        Sale.balance > 0,
                        Sale.customer_id.is_not(None),
                    )
                )
                or 0
            )
            suppliers_owed = money(
                session.scalar(
                    select(func.coalesce(func.sum(Purchase.balance), 0)).where(
                        Purchase.status == "completed", Purchase.balance > 0
                    )
                )
                or 0
            )
            owed_supplier_count = int(
                session.scalar(
                    select(func.count(func.distinct(Purchase.supplier_id))).where(
                        Purchase.status == "completed", Purchase.balance > 0
                    )
                )
                or 0
            )
            low_stock = int(
                session.scalar(
                    select(func.count(Product.id)).where(
                        Product.is_active.is_(True),
                        Product.quantity > 0,
                        Product.min_stock > 0,
                        Product.quantity <= Product.min_stock,
                    )
                )
                or 0
            )
            out_of_stock = int(
                session.scalar(
                    select(func.count(Product.id)).where(
                        Product.is_active.is_(True), Product.quantity <= 0
                    )
                )
                or 0
            )
            transaction_count = int(
                session.scalar(
                    select(func.count(Sale.id)).where(
                        Sale.status == "completed",
                        Sale.sale_date >= today,
                        Sale.sale_date < tomorrow,
                    )
                )
                or 0
            )

            trend = self._sales_trend(session, today)
            breakdown = self._expense_breakdown(session, month_start, tomorrow)
            recent = self._recent_activity(session)
            alerts = self._stock_alerts(session)

        today_profit = calculate_profit(
            today_revenue,
            today_cogs,
            today_expenses,
            cost_is_estimate=today_estimate,
        )
        month_profit_breakdown = calculate_profit(
            month_revenue,
            month_cogs,
            month_expenses,
            cost_is_estimate=month_estimate,
        )
        return DashboardData(
            today_sales=today_sales,
            yesterday_sales=yesterday_sales,
            sales_change=percent_change(today_sales, yesterday_sales),
            today_expenses=today_expenses,
            estimated_profit=today_profit.net_profit,
            gross_profit=today_profit.gross_profit,
            cost_of_goods=today_profit.cost_of_goods,
            customers_owing=customer_owing,
            owing_customer_count=owing_count,
            suppliers_owed=suppliers_owed,
            owed_supplier_count=owed_supplier_count,
            low_stock_count=low_stock,
            out_of_stock_count=out_of_stock,
            cost_is_estimate=today_profit.cost_is_estimate,
            sales_trend=trend,
            expense_breakdown=breakdown,
            recent_activity=recent,
            stock_alerts=alerts,
            month_sales=month_sales,
            month_expenses=month_expenses,
            month_profit=month_profit_breakdown.net_profit,
            transaction_count_today=transaction_count,
        )

    @staticmethod
    def _sales_total(session, start: datetime, end: datetime) -> Decimal:  # noqa: ANN001
        value = session.scalar(
            select(func.coalesce(func.sum(Sale.total), 0)).where(
                Sale.status == "completed",
                Sale.sale_date >= start,
                Sale.sale_date < end,
            )
        )
        return money(value or 0)

    @staticmethod
    def _expense_total(session, start: datetime, end: datetime) -> Decimal:  # noqa: ANN001
        value = session.scalar(
            select(func.coalesce(func.sum(Expense.amount), 0)).where(
                Expense.status == "active",
                Expense.expense_date >= start,
                Expense.expense_date < end,
            )
        )
        return money(value or 0)

    @staticmethod
    def _revenue_and_cogs(session, start: datetime, end: datetime) -> tuple[Decimal, Decimal, bool]:  # noqa: ANN001
        revenue = session.scalar(
            select(func.coalesce(func.sum(Sale.total), 0)).where(
                Sale.status == "completed",
                Sale.sale_date >= start,
                Sale.sale_date < end,
            )
        ) or 0
        cogs = session.scalar(
            select(
                func.coalesce(
                    func.sum(SaleItem.cost_price * SaleItem.quantity),
                    0,
                )
            )
            .join(Sale, Sale.id == SaleItem.sale_id)
            .where(
                Sale.status == "completed",
                Sale.sale_date >= start,
                Sale.sale_date < end,
            )
        ) or 0
        incomplete = int(
            session.scalar(
                select(func.count(SaleItem.id))
                .join(Sale, Sale.id == SaleItem.sale_id)
                .where(
                    Sale.status == "completed",
                    Sale.sale_date >= start,
                    Sale.sale_date < end,
                    SaleItem.cost_price <= 0,
                )
            )
            or 0
        )
        return money(revenue), money(cogs), incomplete > 0

    @staticmethod
    def _sales_trend(session, today: datetime) -> list[TrendPoint]:  # noqa: ANN001
        start_day = today.date() - timedelta(days=6)
        start = datetime.combine(start_day, time.min)
        rows = session.execute(
            select(
                func.date(Sale.sale_date),
                func.coalesce(func.sum(Sale.total), 0),
            )
            .where(
                Sale.status == "completed",
                Sale.sale_date >= start,
            )
            .group_by(func.date(Sale.sale_date))
        ).all()
        values = {str(day): money(total) for day, total in rows}
        points: list[TrendPoint] = []
        for offset in range(7):
            day = start_day + timedelta(days=offset)
            points.append(
                TrendPoint(
                    label=day.strftime("%a"),
                    value=values.get(day.isoformat(), ZERO),
                    day=day,
                )
            )
        return points

    @staticmethod
    def _expense_breakdown(session, start: datetime, end: datetime) -> list[CategorySlice]:  # noqa: ANN001
        rows = session.execute(
            select(
                func.coalesce(Category.name, "Uncategorised"),
                func.coalesce(func.sum(Expense.amount), 0),
            )
            .outerjoin(Category, Expense.category_id == Category.id)
            .where(
                Expense.status == "active",
                Expense.expense_date >= start,
                Expense.expense_date < end,
            )
            .group_by(func.coalesce(Category.name, "Uncategorised"))
            .order_by(func.sum(Expense.amount).desc())
        ).all()
        return [CategorySlice(label=label, value=money(value)) for label, value in rows if value > 0]

    @staticmethod
    def _recent_activity(session) -> list[ActivityItem]:  # noqa: ANN001
        sales = session.execute(
            select(Sale, Customer.name)
            .outerjoin(Customer, Sale.customer_id == Customer.id)
            .where(Sale.status == "completed")
            .order_by(Sale.sale_date.desc(), Sale.id.desc())
            .limit(5)
        ).all()
        expenses = session.execute(
            select(Expense, Category.name)
            .outerjoin(Category, Expense.category_id == Category.id)
            .where(Expense.status == "active")
            .order_by(Expense.expense_date.desc(), Expense.id.desc())
            .limit(5)
        ).all()
        items = [
            ActivityItem(
                kind="sale",
                title=f"Sale {sale.receipt_number}",
                subtitle=customer_name or "Walk-in customer",
                amount=money(sale.total),
                occurred_at=sale.sale_date,
                status=sale.status,
                reference_id=sale.id,
            )
            for sale, customer_name in sales
        ]
        items.extend(
            ActivityItem(
                kind="expense",
                title=expense.title,
                subtitle=category_name or "Uncategorised",
                amount=-money(expense.amount),
                occurred_at=expense.expense_date,
                status=expense.status,
                reference_id=expense.id,
            )
            for expense, category_name in expenses
        )
        items.sort(key=lambda item: item.occurred_at, reverse=True)
        return items[:7]

    @staticmethod
    def _stock_alerts(session) -> list[StockAlert]:  # noqa: ANN001
        products = session.scalars(
            select(Product)
            .where(
                Product.is_active.is_(True),
                (Product.quantity <= 0)
                | ((Product.min_stock > 0) & (Product.quantity <= Product.min_stock)),
            )
            .order_by(Product.quantity.asc(), Product.name)
            .limit(6)
        ).all()
        return [
            StockAlert(
                product_id=product.id,
                name=product.name,
                quantity=product.quantity,
                min_stock=product.min_stock,
            )
            for product in products
        ]
