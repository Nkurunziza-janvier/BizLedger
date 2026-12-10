"""Composition root for database-backed business services."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.config import AppPaths
from app.database.database import Database
from app.services.backup_service import BackupService
from app.services.business_service import BusinessService
from app.services.customer_service import CustomerService
from app.services.dashboard_service import DashboardService
from app.services.demo_service import DemoService
from app.services.expense_service import ExpenseService
from app.services.product_service import ProductService
from app.services.purchase_service import PurchaseService
from app.services.report_service import ReportService
from app.services.sales_service import SalesService
from app.services.supplier_service import SupplierService


@dataclass(slots=True)
class AppContext:
    db: Database
    paths: AppPaths
    business: BusinessService = field(init=False)
    products: ProductService = field(init=False)
    customers: CustomerService = field(init=False)
    suppliers: SupplierService = field(init=False)
    sales: SalesService = field(init=False)
    purchases: PurchaseService = field(init=False)
    expenses: ExpenseService = field(init=False)
    dashboard: DashboardService = field(init=False)
    reports: ReportService = field(init=False)
    backup: BackupService = field(init=False)
    demo: DemoService = field(init=False)

    def __post_init__(self) -> None:
        self.business = BusinessService(self.db)
        self.products = ProductService(self.db)
        self.customers = CustomerService(self.db)
        self.suppliers = SupplierService(self.db)
        self.sales = SalesService(self.db)
        self.purchases = PurchaseService(self.db)
        self.expenses = ExpenseService(self.db)
        self.dashboard = DashboardService(self.db)
        self.reports = ReportService(self.db)
        self.backup = BackupService(self.db, self.paths, self.business)
        self.demo = DemoService(self.db)

    @classmethod
    def open(cls, paths: AppPaths) -> "AppContext":
        database = Database(paths.db_path)
        database.initialize()
        return cls(db=database, paths=paths)
