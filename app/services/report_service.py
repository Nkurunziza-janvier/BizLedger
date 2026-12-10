"""Report generation backed by real transactions and inventory."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.calculations.profit import calculate_profit
from app.core.formatting import date_range_label
from app.core.money import ZERO, margin_percent, money
from app.database.database import Database
from app.models import Category, Customer, Expense, Product, Purchase, Sale, SaleItem, Supplier
from app.reports.models import ReportColumn, ReportResult, SummaryItem


class ReportService:
    def __init__(self, db: Database) -> None:
        self.db = db

    @staticmethod
    def range_bounds(start: date, end: date) -> tuple[datetime, datetime]:
        if end < start:
            start, end = end, start
        return datetime.combine(start, time.min), datetime.combine(end + timedelta(days=1), time.min)

    def sales_report(
        self, start: date, end: date, *, status: str = "completed", currency: str = "RWF"
    ) -> ReportResult:
        start_dt, end_dt = self.range_bounds(start, end)
        filters = [Sale.sale_date >= start_dt, Sale.sale_date < end_dt]
        if status != "all":
            filters.append(Sale.status == status)
        with self.db.session() as session:
            rows = session.execute(
                select(Sale, Customer.name, func.count(SaleItem.id))
                .outerjoin(Customer, Sale.customer_id == Customer.id)
                .outerjoin(SaleItem, SaleItem.sale_id == Sale.id)
                .where(*filters)
                .group_by(Sale.id)
                .order_by(Sale.sale_date.desc(), Sale.id.desc())
            ).all()
            report_rows = [
                {
                    "date": sale.sale_date,
                    "receipt": sale.receipt_number,
                    "customer": customer_name or "Walk-in customer",
                    "items": int(item_count),
                    "total": money(sale.total),
                    "paid": money(sale.amount_paid),
                    "balance": money(sale.balance),
                    "status": sale.status,
                }
                for sale, customer_name, item_count in rows
            ]
        total = money(sum((row["total"] for row in report_rows), ZERO))
        paid = money(sum((row["paid"] for row in report_rows), ZERO))
        balance = money(sum((row["balance"] for row in report_rows), ZERO))
        count = len(report_rows)
        average = money(total / count) if count else ZERO
        return ReportResult(
            key="sales",
            title="Sales Report",
            subtitle="Every sale recorded in the selected period",
            period_label=date_range_label(start, end),
            currency=currency,
            start_date=start,
            end_date=end,
            columns=[
                ReportColumn("date", "Date", "date"),
                ReportColumn("receipt", "Receipt"),
                ReportColumn("customer", "Customer"),
                ReportColumn("items", "Items", "number", "center"),
                ReportColumn("total", "Total", "money", "right"),
                ReportColumn("paid", "Paid", "money", "right"),
                ReportColumn("balance", "Balance", "money", "right"),
                ReportColumn("status", "Status", "status"),
            ],
            rows=report_rows,
            summary=[
                SummaryItem("Sales", total),
                SummaryItem("Transactions", count, "number"),
                SummaryItem("Average sale", average),
                SummaryItem("Still unpaid", balance, tone="warning" if balance > 0 else "neutral"),
            ],
        )

    def expense_report(self, start: date, end: date, *, currency: str = "RWF") -> ReportResult:
        start_dt, end_dt = self.range_bounds(start, end)
        with self.db.session() as session:
            rows = session.execute(
                select(Expense, Category.name)
                .outerjoin(Category, Expense.category_id == Category.id)
                .where(
                    Expense.status == "active",
                    Expense.expense_date >= start_dt,
                    Expense.expense_date < end_dt,
                )
                .order_by(Expense.expense_date.desc(), Expense.id.desc())
            ).all()
            report_rows = [
                {
                    "date": expense.expense_date,
                    "title": expense.title,
                    "category": category_name or "Uncategorised",
                    "method": expense.payment_method,
                    "amount": money(expense.amount),
                }
                for expense, category_name in rows
            ]
        total = money(sum((row["amount"] for row in report_rows), ZERO))
        by_category: dict[str, Decimal] = {}
        for row in report_rows:
            by_category[row["category"]] = money(by_category.get(row["category"], ZERO) + row["amount"])
        top = max(by_category.items(), key=lambda pair: pair[1]) if by_category else ("—", ZERO)
        return ReportResult(
            key="expenses",
            title="Expense Report",
            subtitle="Where the business spent money",
            period_label=date_range_label(start, end),
            currency=currency,
            start_date=start,
            end_date=end,
            columns=[
                ReportColumn("date", "Date", "date"),
                ReportColumn("title", "Expense"),
                ReportColumn("category", "Category"),
                ReportColumn("method", "Paid by"),
                ReportColumn("amount", "Amount", "money", "right"),
            ],
            rows=report_rows,
            summary=[
                SummaryItem("Total expenses", total, tone="danger" if total > 0 else "neutral"),
                SummaryItem("Expenses recorded", len(report_rows), "number"),
                SummaryItem("Largest category", top[0], "text"),
            ],
            notes=[f"Largest category: {top[0]} ({top[1]:,.0f} {currency})."] if by_category else [],
        )

    def profit_report(self, start: date, end: date, *, currency: str = "RWF") -> ReportResult:
        start_dt, end_dt = self.range_bounds(start, end)
        with self.db.session() as session:
            sales_rows = session.execute(
                select(
                    func.date(Sale.sale_date),
                    func.coalesce(func.sum(Sale.total), 0),
                )
                .where(
                    Sale.status == "completed",
                    Sale.sale_date >= start_dt,
                    Sale.sale_date < end_dt,
                )
                .group_by(func.date(Sale.sale_date))
            ).all()
            cogs_rows = session.execute(
                select(
                    func.date(Sale.sale_date),
                    func.coalesce(func.sum(SaleItem.cost_price * SaleItem.quantity), 0),
                )
                .join(Sale, Sale.id == SaleItem.sale_id)
                .where(
                    Sale.status == "completed",
                    Sale.sale_date >= start_dt,
                    Sale.sale_date < end_dt,
                )
                .group_by(func.date(Sale.sale_date))
            ).all()
            expense_rows = session.execute(
                select(
                    func.date(Expense.expense_date),
                    func.coalesce(func.sum(Expense.amount), 0),
                )
                .where(
                    Expense.status == "active",
                    Expense.expense_date >= start_dt,
                    Expense.expense_date < end_dt,
                )
                .group_by(func.date(Expense.expense_date))
            ).all()
            incomplete = int(
                session.scalar(
                    select(func.count(SaleItem.id))
                    .join(Sale, Sale.id == SaleItem.sale_id)
                    .where(
                        Sale.status == "completed",
                        Sale.sale_date >= start_dt,
                        Sale.sale_date < end_dt,
                        SaleItem.cost_price <= 0,
                    )
                )
                or 0
            )
        revenue_by_day = {str(day): money(value) for day, value in sales_rows}
        cogs_by_day = {str(day): money(value) for day, value in cogs_rows}
        expenses_by_day = {str(day): money(value) for day, value in expense_rows}
        all_days = sorted(set(revenue_by_day) | set(cogs_by_day) | set(expenses_by_day))
        rows: list[dict] = []
        for key in all_days:
            revenue = revenue_by_day.get(key, ZERO)
            cogs = cogs_by_day.get(key, ZERO)
            expenses = expenses_by_day.get(key, ZERO)
            breakdown = calculate_profit(revenue, cogs, expenses, cost_is_estimate=incomplete > 0)
            rows.append(
                {
                    "date": date.fromisoformat(key),
                    "revenue": revenue,
                    "cogs": cogs,
                    "gross": breakdown.gross_profit,
                    "expenses": expenses,
                    "net": breakdown.net_profit,
                    "margin": breakdown.margin,
                }
            )
        revenue = money(sum((row["revenue"] for row in rows), ZERO))
        cogs = money(sum((row["cogs"] for row in rows), ZERO))
        expenses_total = money(sum((row["expenses"] for row in rows), ZERO))
        breakdown = calculate_profit(revenue, cogs, expenses_total, cost_is_estimate=incomplete > 0)
        notes: list[str] = []
        if breakdown.cost_is_estimate:
            notes.append(
                "Some sold products had no buying price. The profit shown is an estimate; "
                "add buying prices to improve accuracy."
            )
        return ReportResult(
            key="profit",
            title="Profit Report",
            subtitle="Sales minus the cost of goods and operating expenses",
            period_label=date_range_label(start, end),
            currency=currency,
            start_date=start,
            end_date=end,
            columns=[
                ReportColumn("date", "Date", "date"),
                ReportColumn("revenue", "Sales", "money", "right"),
                ReportColumn("cogs", "Cost of goods", "money", "right"),
                ReportColumn("gross", "Gross profit", "money", "right"),
                ReportColumn("expenses", "Expenses", "money", "right"),
                ReportColumn("net", "Net profit", "money", "right"),
                ReportColumn("margin", "Margin %", "text", "right"),
            ],
            rows=rows,
            summary=[
                SummaryItem("Sales", revenue),
                SummaryItem("Cost of goods", cogs),
                SummaryItem("Gross profit", breakdown.gross_profit, tone="positive" if breakdown.gross_profit >= 0 else "danger"),
                SummaryItem("Operating expenses", expenses_total, tone="warning" if expenses_total > 0 else "neutral"),
                SummaryItem("Net profit", breakdown.net_profit, tone="positive" if breakdown.net_profit >= 0 else "danger"),
            ],
            notes=notes,
        )

    def customer_debt_report(self, *, currency: str = "RWF") -> ReportResult:
        today = date.today()
        with self.db.session() as session:
            rows = session.execute(
                select(
                    Customer.name,
                    Customer.phone,
                    func.coalesce(func.sum(Sale.total), 0),
                    func.coalesce(func.sum(Sale.balance), 0),
                )
                .join(Sale, Sale.customer_id == Customer.id)
                .where(Sale.status == "completed")
                .group_by(Customer.id)
                .having(func.sum(Sale.balance) > 0)
                .order_by(func.sum(Sale.balance).desc())
            ).all()
            report_rows = [
                {
                    "customer": name,
                    "phone": phone or "—",
                    "purchases": money(total),
                    "outstanding": money(balance),
                }
                for name, phone, total, balance in rows
            ]
        total = money(sum((row["outstanding"] for row in report_rows), ZERO))
        return ReportResult(
            key="customer_debt",
            title="Money Owed to Me",
            subtitle="Customers with an outstanding balance",
            period_label=f"As at {today.strftime('%d %b %Y')}",
            currency=currency,
            start_date=today,
            end_date=today,
            columns=[
                ReportColumn("customer", "Customer"),
                ReportColumn("phone", "Phone"),
                ReportColumn("purchases", "Total purchases", "money", "right"),
                ReportColumn("outstanding", "Outstanding", "money", "right"),
            ],
            rows=report_rows,
            summary=[
                SummaryItem("Total owed to you", total, tone="warning" if total > 0 else "neutral"),
                SummaryItem("Customers owing", len(report_rows), "number"),
            ],
        )

    def supplier_debt_report(self, *, currency: str = "RWF") -> ReportResult:
        today = date.today()
        with self.db.session() as session:
            rows = session.execute(
                select(
                    Supplier.name,
                    Supplier.phone,
                    func.coalesce(func.sum(Purchase.total), 0),
                    func.coalesce(func.sum(Purchase.balance), 0),
                )
                .join(Purchase, Purchase.supplier_id == Supplier.id)
                .where(Purchase.status == "completed")
                .group_by(Supplier.id)
                .having(func.sum(Purchase.balance) > 0)
                .order_by(func.sum(Purchase.balance).desc())
            ).all()
            report_rows = [
                {
                    "supplier": name,
                    "phone": phone or "—",
                    "purchases": money(total),
                    "outstanding": money(balance),
                }
                for name, phone, total, balance in rows
            ]
        total = money(sum((row["outstanding"] for row in report_rows), ZERO))
        return ReportResult(
            key="supplier_debt",
            title="Money I Owe",
            subtitle="Suppliers waiting to be paid",
            period_label=f"As at {today.strftime('%d %b %Y')}",
            currency=currency,
            start_date=today,
            end_date=today,
            columns=[
                ReportColumn("supplier", "Supplier"),
                ReportColumn("phone", "Phone"),
                ReportColumn("purchases", "Total purchases", "money", "right"),
                ReportColumn("outstanding", "You owe", "money", "right"),
            ],
            rows=report_rows,
            summary=[
                SummaryItem("Total you owe", total, tone="danger" if total > 0 else "neutral"),
                SummaryItem("Suppliers to pay", len(report_rows), "number"),
            ],
        )

    def inventory_report(self, *, currency: str = "RWF") -> ReportResult:
        today = date.today()
        with self.db.session() as session:
            products = session.execute(
                select(Product, Category.name)
                .outerjoin(Category, Product.category_id == Category.id)
                .where(Product.is_active.is_(True))
                .order_by(Product.quantity.asc(), Product.name)
            ).all()
            report_rows = []
            for product, category_name in products:
                status = (
                    "Out of stock"
                    if product.quantity <= 0
                    else "Low stock"
                    if product.min_stock > 0 and product.quantity <= product.min_stock
                    else "In stock"
                )
                report_rows.append(
                    {
                        "product": product.name,
                        "sku": product.sku,
                        "category": category_name or "Uncategorised",
                        "quantity": product.quantity,
                        "buying": money(product.buying_price),
                        "selling": money(product.selling_price),
                        "value": money(product.quantity * product.buying_price),
                        "status": status,
                    }
                )
        stock_value = money(sum((row["value"] for row in report_rows), ZERO))
        out = sum(1 for row in report_rows if row["status"] == "Out of stock")
        low = sum(1 for row in report_rows if row["status"] == "Low stock")
        return ReportResult(
            key="inventory",
            title="Inventory Report",
            subtitle="Current stock, cost value and warning levels",
            period_label=f"As at {today.strftime('%d %b %Y')}",
            currency=currency,
            start_date=today,
            end_date=today,
            columns=[
                ReportColumn("product", "Product"),
                ReportColumn("sku", "SKU"),
                ReportColumn("category", "Category"),
                ReportColumn("quantity", "In stock", "number", "center"),
                ReportColumn("buying", "Buying price", "money", "right"),
                ReportColumn("selling", "Selling price", "money", "right"),
                ReportColumn("value", "Stock value", "money", "right"),
                ReportColumn("status", "Status", "status"),
            ],
            rows=report_rows,
            summary=[
                SummaryItem("Products", len(report_rows), "number"),
                SummaryItem("Stock value at cost", stock_value),
                SummaryItem("Low stock", low, "number", tone="warning" if low else "neutral"),
                SummaryItem("Out of stock", out, "number", tone="danger" if out else "neutral"),
            ],
        )

    def product_performance_report(
        self, start: date, end: date, *, currency: str = "RWF"
    ) -> ReportResult:
        start_dt, end_dt = self.range_bounds(start, end)
        with self.db.session() as session:
            rows = session.execute(
                select(
                    SaleItem.product_name,
                    SaleItem.sku,
                    func.coalesce(func.sum(SaleItem.quantity), 0),
                    func.coalesce(func.sum(SaleItem.line_total), 0),
                    func.coalesce(func.sum(SaleItem.cost_price * SaleItem.quantity), 0),
                )
                .join(Sale, Sale.id == SaleItem.sale_id)
                .where(
                    Sale.status == "completed",
                    Sale.sale_date >= start_dt,
                    Sale.sale_date < end_dt,
                )
                .group_by(SaleItem.product_name, SaleItem.sku)
                .order_by(func.sum(SaleItem.quantity).desc())
            ).all()
            report_rows = []
            for name, sku, quantity, revenue, cogs in rows:
                profit = money(revenue - cogs)
                report_rows.append(
                    {
                        "product": name,
                        "sku": sku or "—",
                        "quantity": int(quantity),
                        "revenue": money(revenue),
                        "profit": profit,
                        "margin": margin_percent(profit, revenue),
                    }
                )
        total_units = sum(row["quantity"] for row in report_rows)
        total_revenue = money(sum((row["revenue"] for row in report_rows), ZERO))
        top = report_rows[0]["product"] if report_rows else "—"
        return ReportResult(
            key="product_performance",
            title="Product Performance",
            subtitle="Your best-selling products in the selected period",
            period_label=date_range_label(start, end),
            currency=currency,
            start_date=start,
            end_date=end,
            columns=[
                ReportColumn("product", "Product"),
                ReportColumn("sku", "SKU"),
                ReportColumn("quantity", "Sold", "number", "center"),
                ReportColumn("revenue", "Sales", "money", "right"),
                ReportColumn("profit", "Gross profit", "money", "right"),
                ReportColumn("margin", "Margin %", "text", "right"),
            ],
            rows=report_rows,
            summary=[
                SummaryItem("Units sold", total_units, "number"),
                SummaryItem("Sales value", total_revenue),
                SummaryItem("Top product", top, "text"),
            ],
            notes=["Gross profit by product excludes sale-level discounts."],
        )
