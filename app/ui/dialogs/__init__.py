"""Dialog exports."""

from app.ui.dialogs.base import BaseDialog
from app.ui.dialogs.detail_dialogs import CustomerDetailDialog, SaleDetailDialog, SupplierDetailDialog
from app.ui.dialogs.expense_dialog import ExpenseDialog
from app.ui.dialogs.global_search import GlobalSearchDialog
from app.ui.dialogs.onboarding import OnboardingWizard
from app.ui.dialogs.party_dialog import CustomerDialog, SupplierDialog
from app.ui.dialogs.payment_dialog import PaymentDialog
from app.ui.dialogs.product_dialog import ProductDialog, StockAdjustDialog
from app.ui.dialogs.purchase_dialog import PurchaseDialog
from app.ui.dialogs.receipt_dialog import ReceiptDialog
from app.ui.dialogs.sale_dialog import SaleDialog

__all__ = [
    "BaseDialog",
    "CustomerDetailDialog",
    "CustomerDialog",
    "ExpenseDialog",
    "GlobalSearchDialog",
    "OnboardingWizard",
    "PaymentDialog",
    "ProductDialog",
    "PurchaseDialog",
    "ReceiptDialog",
    "SaleDetailDialog",
    "SaleDialog",
    "StockAdjustDialog",
    "SupplierDetailDialog",
    "SupplierDialog",
]
