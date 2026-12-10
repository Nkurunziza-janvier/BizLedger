"""Sale completion and receipt actions."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.formatting import format_datetime
from app.core.money import format_money
from app.reports.pdf import export_receipt_pdf
from app.services.context import AppContext
from app.services.dto import SaleDetail
from app.ui.common import ask_save_file, ensure_extension, open_path, print_file, safe_filename, show_error
from app.ui.components.buttons import make_button
from app.ui.dialogs.base import BaseDialog
from app.ui.icons import icon


class ReceiptDialog(BaseDialog):
    def __init__(
        self,
        context: AppContext,
        sale: SaleDetail,
        *,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            "Sale completed",
            "The sale was saved and stock has been updated.",
            width=560,
            min_width=460,
            scrollable=True,
            parent=parent,
        )
        self.context = context
        self.sale = sale
        self.business = context.business.get_profile()
        self.currency = self.business.currency if self.business else "RWF"
        self.restart_sale = False
        self.last_pdf: Path | None = None

        hero = QHBoxLayout()
        hero.setSpacing(14)
        bubble = QFrame()
        bubble.setObjectName("StatIcon")
        bubble.setProperty("tone", "positive")
        bubble.setFixedSize(48, 48)
        bubble_layout = QHBoxLayout(bubble)
        bubble_layout.setContentsMargins(0, 0, 0, 0)
        bubble_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label = QLabel()
        icon_label.setPixmap(icon("check", "#0E7A57", 24).pixmap(24, 24))
        bubble_layout.addWidget(icon_label)
        hero.addWidget(bubble)
        text = QVBoxLayout()
        text.setSpacing(2)
        total = QLabel(format_money(sale.total, self.currency))
        total.setStyleSheet("font-size: 26px; font-weight: 700;")
        text.addWidget(total)
        detail = QLabel(
            f"Receipt {sale.receipt_number}  ·  {format_datetime(sale.sale_date)}\n"
            f"{sale.customer_name}  ·  {sale.payment_method}"
        )
        detail.setProperty("role", "muted")
        text.addWidget(detail)
        hero.addLayout(text, 1)
        self.body.addLayout(hero)

        if sale.balance > 0:
            warning = QLabel(
                f"Balance still owed: {format_money(sale.balance, self.currency)}"
            )
            warning.setProperty("tone", "warning")
            self.body.addWidget(warning, alignment=Qt.AlignmentFlag.AlignLeft)
        else:
            paid = QLabel("Paid in full")
            paid.setProperty("tone", "positive")
            self.body.addWidget(paid, alignment=Qt.AlignmentFlag.AlignLeft)

        items = QFrame()
        items.setObjectName("SoftCard")
        items_layout = QVBoxLayout(items)
        items_layout.setContentsMargins(12, 10, 12, 10)
        items_layout.setSpacing(6)
        header = QLabel("Items sold")
        header.setProperty("role", "cardTitle")
        items_layout.addWidget(header)
        for line in sale.items:
            row = QHBoxLayout()
            name = QLabel(f"{line.product_name}  × {line.quantity}")
            name.setProperty("role", "muted")
            row.addWidget(name, 1)
            value = QLabel(format_money(line.line_total, self.currency))
            row.addWidget(value)
            items_layout.addLayout(row)
        divider = QFrame()
        divider.setObjectName("Divider")
        divider.setFixedHeight(1)
        items_layout.addWidget(divider)
        for label, value in (
            ("Subtotal", sale.subtotal),
            ("Discount", sale.discount),
            ("Total", sale.total),
            ("Paid", sale.amount_paid),
            ("Balance", sale.balance),
        ):
            if label in {"Subtotal", "Discount"} and value <= 0:
                continue
            row = QHBoxLayout()
            caption = QLabel(label)
            caption.setProperty("role", "muted")
            row.addWidget(caption, 1)
            amount = QLabel(format_money(value, self.currency))
            if label == "Total":
                amount.setStyleSheet("font-weight: 700;")
            row.addWidget(amount)
            items_layout.addLayout(row)
        self.body.addWidget(items)

        print_button = make_button("Print receipt", icon_name="printer", role="soft")
        print_button.clicked.connect(self._print)
        pdf_button = make_button("Save PDF", icon_name="download")
        pdf_button.clicked.connect(self._save_pdf)
        new_button = make_button("New sale", icon_name="plus")
        new_button.clicked.connect(self._new_sale)
        done = make_button("Done", role="primary", icon_name="check")
        done.clicked.connect(self.accept)
        self.add_footer(print_button)
        self.add_footer(pdf_button)
        self.add_footer(new_button)
        self.add_footer(done)

    def _generate(self) -> Path | None:
        if not self.business:
            show_error(self, "The business profile is missing.")
            return None
        filename = f"receipt-{safe_filename(self.sale.receipt_number, 'sale')}.pdf"
        target = self.context.paths.exports_dir / filename
        try:
            self.last_pdf = export_receipt_pdf(self.business, self.sale, target)
            return self.last_pdf
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not create the receipt")
            return None

    def _print(self) -> None:
        path = self._generate()
        if path:
            print_file(self, path)

    def _save_pdf(self) -> None:
        if not self.business:
            return
        suggested = str(
            self.context.paths.exports_dir
            / f"receipt-{safe_filename(self.sale.receipt_number, 'sale')}.pdf"
        )
        path = ask_save_file(
            self, "Save receipt PDF", suggested, name_filter="PDF documents (*.pdf)"
        )
        if not path:
            return
        path = ensure_extension(path, ".pdf")
        try:
            export_receipt_pdf(self.business, self.sale, path)
            self.last_pdf = Path(path)
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not save the receipt")
            return
        open_path(path)

    def _new_sale(self) -> None:
        self.restart_sale = True
        self.accept()
