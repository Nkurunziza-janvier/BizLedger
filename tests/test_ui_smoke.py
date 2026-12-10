"""Offscreen smoke tests for the Qt shell and every page."""

from __future__ import annotations

import os
from decimal import Decimal

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from app.ui.dialogs.detail_dialogs import SaleDetailDialog
from app.ui.dialogs.expense_dialog import ExpenseDialog
from app.ui.dialogs.payment_dialog import PaymentDialog
from app.ui.dialogs.purchase_dialog import PurchaseDialog
from app.ui.dialogs.sale_dialog import SaleDialog
from app.ui.icons import app_icon, logo_pixmap
from app.ui.i18n import LanguageManager
from app.ui.main_window import PAGE_CLASSES, MainWindow
from app.ui.theme import ThemeManager


@pytest.fixture()
def window(context, qapp):
    theme = ThemeManager(qapp, "light")
    win = MainWindow(context, theme)
    yield win
    win.close()
    win.deleteLater()
    qapp.processEvents()


def test_every_page_opens(window):
    for key in PAGE_CLASSES:
        window.navigate(key)
        assert window._active_key == key
        assert window.stack.currentWidget() is window.pages[key]


def test_theme_switch_repaints_pages(window):
    window.navigate("dashboard")

    window.apply_theme("dark")
    assert window.theme_manager.mode == "dark"

    window.apply_theme("light")
    assert window.theme_manager.mode == "light"


def _add_first_result(dialog) -> None:
    dialog.editor.refresh_search()
    dialog.editor.results.setCurrentRow(0)
    dialog.editor.add_selected()


def test_sale_dialog_saves_and_reduces_stock(context, qapp, make_product):
    product_id = make_product(quantity=10)
    dialog = SaleDialog(context)
    _add_first_result(dialog)
    dialog._save()

    assert dialog.created_sale is not None
    assert dialog.created_sale.total == Decimal("2000")
    assert context.products.get_product(product_id).quantity == 9
    dialog.deleteLater()


def test_purchase_dialog_saves_and_increases_stock(
    context, qapp, make_product, make_supplier
):
    make_supplier()
    product_id = make_product(quantity=2)
    dialog = PurchaseDialog(context)
    _add_first_result(dialog)
    dialog._save()

    assert dialog.created_purchase is not None
    assert context.products.get_product(product_id).quantity == 3
    dialog.deleteLater()


def test_expense_dialog_saves(context, qapp):
    dialog = ExpenseDialog(context)
    dialog.title_input.setText("Cleaning supplies")
    dialog.amount_input.setText("4500")
    dialog._save()

    assert dialog.expense_id is not None
    assert context.expenses.stats().today == Decimal("4500")
    dialog.deleteLater()


def test_payment_dialog_clears_customer_debt(context, qapp, make_product, make_customer):
    customer_id = make_customer()
    product_id = make_product()
    context.sales.create_sale(
        {
            "customer_id": customer_id,
            "items": [{"product_id": product_id, "quantity": 2}],
            "payment_method": "Cash",
            "amount_paid": Decimal("1000"),
        }
    )
    customer = context.customers.get_customer(customer_id)
    dialog = PaymentDialog(context, customer=customer)
    dialog._save()

    assert context.customers.total_outstanding() == Decimal("0")
    assert context.customers.get_customer(customer_id).total_paid == Decimal("4000")
    dialog.deleteLater()


def test_currency_change_propagates_to_open_pages(window):
    window.navigate("dashboard")
    dashboard = window.pages["dashboard"]

    window.context.business.update_business(
        {
            "name": "Test Shop",
            "business_type": "Retail shop",
            "currency": "USD",
        }
    )
    window.refresh_chrome()

    assert window.currency == "USD"
    assert dashboard.currency == "USD"


def test_language_switch_updates_shell_and_persists(window):
    assert window.language_manager.language == "en"
    window.language_manager.set_language("rw")
    assert window.language_manager.language == "rw"
    assert window.context.business.get_setting("language") == "rw"
    assert window.nav_buttons["dashboard"].text() == "Imbonerahamwe"
    assert window.nav_buttons["settings"].text() == "Igenamiterere"

    window.language_manager.set_language("en")
    assert window.nav_buttons["dashboard"].text() == "Dashboard"


def test_logo_is_crisp_at_desktop_sizes(qapp):
    for size in (16, 34, 64, 256):
        pixmap = logo_pixmap(size)
        assert not pixmap.isNull()
        assert pixmap.width() == size * 2
    assert not app_icon().isNull()


def test_language_manager_leaves_unknown_business_text_unchanged(qapp):
    manager = LanguageManager("rw")
    assert manager.text("A customer-created business name") == "A customer-created business name"


def test_sale_dialog_partial_payment_and_customer_requirement(
    context, qapp, make_product, make_customer
):
    product_id = make_product(quantity=10, selling_price=Decimal("5000"))
    customer_id = make_customer(name="Alice")

    # Walk-in customer cannot leave an unpaid balance
    dialog = SaleDialog(context)
    _add_first_result(dialog)
    dialog.payment_mode.set_current("partial", emit=True)
    dialog.amount_input.setText("1500")
    dialog._save()
    assert dialog.created_sale is None
    assert not dialog.customer_field.error.isHidden()
    assert "customer" in dialog.customer_field.error.text().lower()

    # Selecting the customer allows recording the partial payment
    idx = dialog.customer_input.findData(customer_id)
    assert idx >= 0
    dialog.customer_input.setCurrentIndex(idx)
    dialog._save()

    assert dialog.created_sale is not None
    assert dialog.created_sale.total == Decimal("5000")
    assert dialog.created_sale.amount_paid == Decimal("1500")
    assert dialog.created_sale.balance == Decimal("3500")
    assert context.products.get_product(product_id).quantity == 9
    dialog.deleteLater()


def test_payment_dialog_targets_specific_sale_balance(
    context, qapp, make_product, make_customer
):
    customer_id = make_customer(name="Bob")
    product_id = make_product(quantity=10, selling_price=Decimal("2000"))
    sale_one = context.sales.create_sale(
        {
            "customer_id": customer_id,
            "items": [{"product_id": product_id, "quantity": 2}],
            "payment_method": "Cash",
            "amount_paid": Decimal("1000"),
        }
    )
    sale_two = context.sales.create_sale(
        {
            "customer_id": customer_id,
            "items": [{"product_id": product_id, "quantity": 1}],
            "payment_method": "Cash",
            "amount_paid": Decimal("500"),
        }
    )
    customer = context.customers.get_customer(customer_id)
    assert customer.outstanding == Decimal("4500")

    dialog = PaymentDialog(context, customer=customer, sale_id=sale_two.id)
    assert dialog._target_balance == Decimal("1500")
    assert dialog.amount_input.text() == "1500"
    # Pay a partial amount on sale_two
    dialog.amount_input.setText("700")
    dialog._save()

    updated_two = context.sales.get_sale_detail(sale_two.id)
    assert updated_two.amount_paid == Decimal("1200")
    assert updated_two.balance == Decimal("800")
    assert len(updated_two.payments) == 1
    assert context.sales.get_sale_detail(sale_one.id).balance == Decimal("3000")
    dialog.deleteLater()


def test_sale_detail_dialog_exposes_payment_for_credit_sales(
    context, qapp, make_product, make_customer
):
    customer_id = make_customer(name="Claire")
    product_id = make_product(quantity=5, selling_price=Decimal("3000"))
    sale = context.sales.create_sale(
        {
            "customer_id": customer_id,
            "items": [{"product_id": product_id, "quantity": 1}],
            "payment_method": "Cash",
            "amount_paid": Decimal("1000"),
        }
    )
    detail = SaleDetailDialog(context, sale)
    assert not detail.pay_button.isHidden()
    detail.deleteLater()

    paid_sale = context.sales.create_sale(
        {
            "customer_id": customer_id,
            "items": [{"product_id": product_id, "quantity": 1}],
            "payment_method": "Cash",
            "amount_paid": Decimal("3000"),
        }
    )
    paid_detail = SaleDetailDialog(context, paid_sale)
    assert paid_detail.pay_button.isHidden()
    paid_detail.deleteLater()


def test_sale_dialog_preserves_decimals_for_usd_and_fits_screen(
    context, qapp, make_product
):
    context.business.update_business(
        {
            "name": "USD Shop",
            "business_type": "Retail shop",
            "currency": "USD",
        }
    )
    make_product(quantity=10, selling_price=Decimal("12.50"))
    dialog = SaleDialog(context)
    _add_first_result(dialog)
    assert dialog.amount_input.text() == "12.50"
    dialog.fit_to_screen()
    avail = dialog._available_geometry()
    assert dialog.width() <= avail.width()
    assert dialog.height() <= avail.height()
    dialog._save()
    assert dialog.created_sale is not None
    assert dialog.created_sale.total == Decimal("12.50")
    assert dialog.created_sale.balance == Decimal("0.00")
    dialog.deleteLater()


def test_dashboard_kpi_cards_navigate_to_pages(window):
    window.navigate("dashboard")
    dashboard = window.pages["dashboard"]

    dashboard.owing_card.clicked.emit()
    assert window._active_key == "customer_debt"

    dashboard.owed_card.clicked.emit()
    assert window._active_key == "supplier_debt"

    dashboard.sales_card.clicked.emit()
    assert window._active_key == "sales"

    dashboard.stock_card.clicked.emit()
    assert window._active_key == "products"
