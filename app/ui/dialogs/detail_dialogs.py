"""Read-only detail views for sales, customers and suppliers."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.formatting import format_date, format_datetime
from app.core.money import format_money
from app.reports.pdf import export_receipt_pdf
from app.services.context import AppContext
from app.services.dto import CustomerRow, SaleDetail, SupplierRow
from app.ui.common import confirm, ensure_extension, ask_save_file, print_file, safe_filename, show_error
from app.ui.components.buttons import make_button
from app.ui.components.tables import status_tone
from app.ui.dialogs.base import BaseDialog
from app.ui.dialogs.party_dialog import CustomerDialog, SupplierDialog
from app.ui.dialogs.payment_dialog import PaymentDialog


def _table(columns: list[str], widths: list[int | None]) -> QTableWidget:
    table = QTableWidget(0, len(columns))
    table.setHorizontalHeaderLabels(columns)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(38)
    table.horizontalHeader().setFixedHeight(34)
    table.horizontalHeader().setHighlightSections(False)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.setFrameShape(QTableWidget.Shape.NoFrame)
    table.setWordWrap(False)
    for index, width in enumerate(widths):
        if width is None:
            table.horizontalHeader().setSectionResizeMode(index, QHeaderView.ResizeMode.Stretch)
        else:
            table.setColumnWidth(index, width)
            table.horizontalHeader().setSectionResizeMode(index, QHeaderView.ResizeMode.Fixed)
    return table


def _fill(table: QTableWidget, rows: list[list[str]]) -> None:
    table.setRowCount(len(rows))
    for row_index, values in enumerate(rows):
        for column_index, value in enumerate(values):
            item = QTableWidgetItem(value)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            if column_index >= 2:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row_index, column_index, item)


class _Stat(QFrame):
    def __init__(self, label: str, value: str, *, tone: str = "neutral", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SoftCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(2)
        caption = QLabel(label.upper())
        caption.setProperty("role", "kpiLabel")
        layout.addWidget(caption)
        amount = QLabel(value)
        amount.setStyleSheet("font-size: 17px; font-weight: 700;")
        layout.addWidget(amount)
        if tone != "neutral":
            color = {"positive": "#0E7A57", "danger": "#B42318", "warning": "#B45309"}.get(tone)
            if color:
                amount.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {color};")


class SaleDetailDialog(BaseDialog):
    def __init__(self, context: AppContext, sale: SaleDetail, *, parent: QWidget | None = None) -> None:
        super().__init__(
            f"Sale {sale.receipt_number}",
            f"{format_datetime(sale.sale_date)}  ·  {sale.customer_name}",
            width=720,
            height=560,
            min_width=560,
            scrollable=True,
            parent=parent,
        )
        self.context = context
        self.sale = sale
        self.changed = False
        self.currency = context.business.get_profile().currency  # type: ignore[union-attr]

        self.stats = QHBoxLayout()
        self.stats.setSpacing(10)
        self.body.addLayout(self.stats)

        status_row = QHBoxLayout()
        self.status_badge = QLabel("")
        status_row.addWidget(self.status_badge)
        status_row.addWidget(QLabel(f"Payment: {sale.payment_method}"))
        status_row.addStretch(1)
        self.body.addLayout(status_row)

        self.tabs = QTabWidget()
        self.items_table = _table(["Product", "Qty", "Unit price", "Line total"], [None, 60, 120, 120])
        self.items_table.setMinimumHeight(180)
        self.payments_table = _table(["Date", "Amount", "Method", "Note"], [130, 120, 110, None])
        self.payments_table.setMinimumHeight(180)
        self.tabs.addTab(self.items_table, "Items")
        self.tabs.addTab(self.payments_table, "Payments")
        self.body.addWidget(self.tabs, 1)

        if sale.notes:
            notes = QLabel(f"Note: {sale.notes}")
            notes.setProperty("role", "muted")
            notes.setWordWrap(True)
            self.body.addWidget(notes)

        close = make_button("Close")
        close.clicked.connect(self.accept)
        self.pdf_button = make_button("Save PDF", icon_name="download")
        self.pdf_button.clicked.connect(self._save_pdf)
        self.print_button = make_button("Print", icon_name="printer", role="soft")
        self.print_button.clicked.connect(self._print)
        self.pay_button = make_button("Record payment", role="primary", icon_name="wallet")
        self.pay_button.clicked.connect(self._record_payment)
        self.void_button = make_button("Void sale", role="dangerSoft", icon_name="x")
        self.void_button.clicked.connect(self._void)

        self.add_footer(self.print_button)
        self.add_footer(self.pdf_button)
        self.add_footer(self.void_button)
        self.add_footer(self.pay_button)
        self.add_footer(close)
        self._render()

    def _render(self) -> None:
        while self.stats.count():
            item = self.stats.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        sale = self.sale
        self.stats.addWidget(_Stat("Total", format_money(sale.total, self.currency)))
        self.stats.addWidget(_Stat("Paid", format_money(sale.amount_paid, self.currency), tone="positive"))
        self.stats.addWidget(
            _Stat(
                "Balance",
                format_money(sale.balance, self.currency),
                tone="danger" if sale.balance > 0 else "neutral",
            )
        )
        self.status_badge.setText(sale.status.replace("_", " ").title())
        self.status_badge.setProperty("tone", status_tone(sale.status))
        self.status_badge.style().unpolish(self.status_badge)
        self.status_badge.style().polish(self.status_badge)

        _fill(
            self.items_table,
            [
                [
                    item.product_name,
                    f"{item.quantity:,}",
                    format_money(item.unit_price, self.currency),
                    format_money(item.line_total, self.currency),
                ]
                for item in sale.items
            ],
        )
        _fill(
            self.payments_table,
            [
                [
                    format_datetime(payment.payment_date),
                    format_money(payment.amount, self.currency),
                    payment.payment_method,
                    payment.notes or "—",
                ]
                for payment in sale.payments
            ],
        )
        self.tabs.setTabText(0, f"Items ({len(sale.items)})")
        self.tabs.setTabText(1, f"Payments ({len(sale.payments)})")

        can_pay = (
            sale.status == "completed"
            and sale.balance > 0
            and sale.customer_id is not None
        )
        self.pay_button.setVisible(can_pay)
        self.void_button.setVisible(sale.status == "completed" and not sale.payments)

    def _record_payment(self) -> None:
        if self.sale.customer_id is None:
            show_error(self, "This sale has no customer account attached.")
            return
        try:
            customer = self.context.customers.get_customer(self.sale.customer_id)
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not load customer")
            return
        dialog = PaymentDialog(
            self.context, customer=customer, sale_id=self.sale.id, parent=self
        )
        if dialog.exec():
            self.changed = True
            self.sale = self.context.sales.get_sale_detail(self.sale.id)
            self._render()

    def _business_and_sale(self):
        business = self.context.business.get_profile()
        if not business:
            show_error(self, "The business profile is missing.")
            return None
        return business

    def _default_path(self):
        from pathlib import Path

        return self.context.paths.exports_dir / f"receipt-{safe_filename(self.sale.receipt_number, 'sale')}.pdf"

    def _save_pdf(self) -> None:
        business = self._business_and_sale()
        if not business:
            return
        path = ask_save_file(
            self,
            "Save receipt PDF",
            str(self._default_path()),
            name_filter="PDF documents (*.pdf)",
        )
        if not path:
            return
        path = ensure_extension(path, ".pdf")
        try:
            export_receipt_pdf(business, self.sale, path)
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not save the receipt")
            return
        from app.ui.common import open_path

        open_path(path)

    def _print(self) -> None:
        business = self._business_and_sale()
        if not business:
            return
        try:
            path = export_receipt_pdf(business, self.sale, self._default_path())
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not create the receipt")
            return
        print_file(self, path)

    def _void(self) -> None:
        if not confirm(
            self,
            "Void this sale?",
            "The sale will be marked as voided and the stock will be returned. "
            "The record is kept for your history. This cannot be undone.",
            accept_text="Void sale",
        ):
            return
        reason, ok = QInputDialog.getText(
            self, "Reason for voiding", "Why are you voiding this sale? (optional)"
        )
        if not ok:
            return
        try:
            self.context.sales.void_sale(self.sale.id, reason.strip())
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not void the sale")
            return
        self.changed = True
        self.accept()


class CustomerDetailDialog(BaseDialog):
    def __init__(self, context: AppContext, customer_id: int, *, parent: QWidget | None = None) -> None:
        detail = context.customers.get_detail(customer_id)
        customer = detail.customer
        super().__init__(
            customer.name,
            "  ·  ".join(part for part in (customer.phone, customer.email, customer.address) if part)
            or "Customer account",
            width=800,
            height=560,
            min_width=580,
            scrollable=True,
            parent=parent,
        )
        self.context = context
        self.customer_id = customer_id
        self.changed = False
        self.currency = context.business.get_profile().currency  # type: ignore[union-attr]
        self._detail = detail

        self.stats = QHBoxLayout()
        self.stats.setSpacing(10)
        self.body.addLayout(self.stats)

        self.tabs = QTabWidget()
        self.sales_table = _table(["Date", "Receipt", "Total", "Paid", "Balance", "Status"], [110, 120, 110, 100, None, 90])
        self.sales_table.setToolTip("Double-click an unpaid sale to record a payment for it")
        self.sales_table.cellDoubleClicked.connect(self._sale_double_clicked)
        self.payments_table = _table(["Date", "Amount", "Method", "Against", "Note"], [130, 110, 110, 110, None])
        self.tabs.addTab(self.sales_table, "Purchases")
        self.tabs.addTab(self.payments_table, "Payments")
        self.body.addWidget(self.tabs, 1)

        self.tabs.currentChanged.connect(self._refresh_tables)
        close = make_button("Close")
        close.clicked.connect(self.accept)
        self.edit_button = make_button("Edit", icon_name="edit")
        self.edit_button.clicked.connect(self._edit)
        self.pay_button = make_button("Record payment", role="primary", icon_name="wallet")
        self.pay_button.clicked.connect(self._pay)
        self.add_footer(self.edit_button)
        self.add_footer(self.pay_button)
        self.add_footer(close)
        self._render()

    def _render(self) -> None:
        while self.stats.count():
            item = self.stats.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        customer = self._detail.customer
        self.stats.addWidget(_Stat("Total purchases", format_money(customer.total_purchases, self.currency)))
        self.stats.addWidget(_Stat("Total paid", format_money(customer.total_paid, self.currency), tone="positive"))
        self.stats.addWidget(
            _Stat(
                "Outstanding",
                format_money(customer.outstanding, self.currency),
                tone="danger" if customer.outstanding > 0 else "neutral",
            )
        )
        self.pay_button.setEnabled(customer.outstanding > 0)
        self._refresh_tables()

    def _refresh_tables(self) -> None:
        _fill(
            self.sales_table,
            [
                [
                    format_date(sale.sale_date),
                    sale.receipt_number,
                    format_money(sale.total, self.currency),
                    format_money(sale.amount_paid, self.currency),
                    format_money(sale.balance, self.currency),
                    sale.status.title(),
                ]
                for sale in self._detail.sales
            ],
        )
        _fill(
            self.payments_table,
            [
                [
                    format_date(payment.payment_date),
                    format_money(payment.amount, self.currency),
                    payment.payment_method,
                    payment.reference,
                    payment.notes or "—",
                ]
                for payment in self._detail.payments
            ],
        )

    def _reload(self) -> None:
        self._detail = self.context.customers.get_detail(self.customer_id)
        self._render()

    def _sale_double_clicked(self, row: int, _column: int) -> None:
        if row < 0 or row >= len(self._detail.sales):
            return
        sale = self._detail.sales[row]
        if sale.status != "completed" or sale.balance <= 0:
            return
        dialog = PaymentDialog(
            self.context, customer=self._detail.customer, sale_id=sale.id, parent=self
        )
        if dialog.exec():
            self.changed = True
            self._reload()

    def _pay(self) -> None:
        dialog = PaymentDialog(self.context, customer=self._detail.customer, parent=self)
        if dialog.exec():
            self.changed = True
            self._reload()

    def _edit(self) -> None:
        dialog = CustomerDialog(self.context, record=self._detail.customer, parent=self)
        if dialog.exec():
            self.changed = True
            self._reload()


class SupplierDetailDialog(BaseDialog):
    def __init__(self, context: AppContext, supplier_id: int, *, parent: QWidget | None = None) -> None:
        detail = context.suppliers.get_detail(supplier_id)
        supplier = detail.supplier
        super().__init__(
            supplier.name,
            "  ·  ".join(part for part in (supplier.phone, supplier.email, supplier.address) if part)
            or "Supplier account",
            width=800,
            height=560,
            min_width=580,
            scrollable=True,
            parent=parent,
        )
        self.context = context
        self.supplier_id = supplier_id
        self.changed = False
        self.currency = context.business.get_profile().currency  # type: ignore[union-attr]
        self._detail = detail

        self.stats = QHBoxLayout()
        self.stats.setSpacing(10)
        self.body.addLayout(self.stats)

        self.tabs = QTabWidget()
        self.purchases_table = _table(["Date", "Purchase", "Total", "Paid", "Balance", "Status"], [110, 120, 110, 100, None, 90])
        self.payments_table = _table(["Date", "Amount", "Method", "Against", "Note"], [130, 110, 110, 110, None])
        self.tabs.addTab(self.purchases_table, "Purchases")
        self.tabs.addTab(self.payments_table, "Payments")
        self.body.addWidget(self.tabs, 1)
        self.tabs.currentChanged.connect(self._refresh_tables)

        close = make_button("Close")
        close.clicked.connect(self.accept)
        self.purchase_button = make_button("New purchase", icon_name="cart")
        self.purchase_button.clicked.connect(self._new_purchase)
        self.edit_button = make_button("Edit", icon_name="edit")
        self.edit_button.clicked.connect(self._edit)
        self.pay_button = make_button("Pay supplier", role="primary", icon_name="wallet")
        self.pay_button.clicked.connect(self._pay)
        self.add_footer(close)
        self.add_footer(self.edit_button)
        self.add_footer(self.purchase_button)
        self.add_footer(self.pay_button)
        self._render()

    def _render(self) -> None:
        while self.stats.count():
            item = self.stats.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        supplier = self._detail.supplier
        self.stats.addWidget(_Stat("Total purchases", format_money(supplier.total_purchases, self.currency)))
        self.stats.addWidget(_Stat("Total paid", format_money(supplier.total_paid, self.currency), tone="positive"))
        self.stats.addWidget(
            _Stat(
                "You owe",
                format_money(supplier.outstanding, self.currency),
                tone="danger" if supplier.outstanding > 0 else "neutral",
            )
        )
        self.pay_button.setEnabled(supplier.outstanding > 0)
        self._refresh_tables()

    def _refresh_tables(self) -> None:
        _fill(
            self.purchases_table,
            [
                [
                    format_date(purchase.purchase_date),
                    purchase.purchase_number,
                    format_money(purchase.total, self.currency),
                    format_money(purchase.amount_paid, self.currency),
                    format_money(purchase.balance, self.currency),
                    purchase.status.title(),
                ]
                for purchase in self._detail.purchases
            ],
        )
        _fill(
            self.payments_table,
            [
                [
                    format_date(payment.payment_date),
                    format_money(payment.amount, self.currency),
                    payment.payment_method,
                    payment.reference,
                    payment.notes or "—",
                ]
                for payment in self._detail.payments
            ],
        )

    def _reload(self) -> None:
        self._detail = self.context.suppliers.get_detail(self.supplier_id)
        self._render()

    def _sale_double_clicked(self, row: int, _column: int) -> None:
        if row < 0 or row >= len(self._detail.sales):
            return
        sale = self._detail.sales[row]
        if sale.status != "completed" or sale.balance <= 0:
            return
        dialog = PaymentDialog(
            self.context, customer=self._detail.customer, sale_id=sale.id, parent=self
        )
        if dialog.exec():
            self.changed = True
            self._reload()

    def _pay(self) -> None:
        dialog = PaymentDialog(self.context, supplier=self._detail.supplier, parent=self)
        if dialog.exec():
            self.changed = True
            self._reload()

    def _edit(self) -> None:
        dialog = SupplierDialog(self.context, record=self._detail.supplier, parent=self)
        if dialog.exec():
            self.changed = True
            self._reload()

    def _new_purchase(self) -> None:
        from app.ui.dialogs.purchase_dialog import PurchaseDialog

        dialog = PurchaseDialog(self.context, parent=self)
        if dialog.exec():
            self.changed = True
            self._reload()
