"""Business overview: KPIs, charts, recent activity and stock alerts."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.formatting import format_time_ago
from app.core.money import ZERO, format_money, format_percent, margin_percent
from app.services.dto import DashboardData
from app.ui.common import show_error
from app.ui.components.buttons import make_button
from app.ui.components.cards import Card, StatCard
from app.ui.components.page import SectionHeader
from app.ui.dialogs.detail_dialogs import SaleDetailDialog
from app.ui.icons import icon
from app.ui.pages.base import PageBase
from app.ui.theme import Palette
from app.ui.widgets.charts import DonutChart, LineChart


def _clear_layout(layout) -> None:  # noqa: ANN001
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget:
            widget.deleteLater()
        child = item.layout()
        if child:
            _clear_layout(child)


class DashboardPage(PageBase):
    def __init__(self, context, *, palette: Palette, window=None, parent=None) -> None:
        super().__init__(context, palette=palette, window=window, parent=parent)
        profile = context.business.get_profile()
        greeting = (
            "Good morning"
            if datetime.now().hour < 12
            else ("Good afternoon" if datetime.now().hour < 17 else "Good evening")
        )
        owner = profile.display_owner if profile else "there"
        self.header.title_label.setText(f"{greeting}, {owner}")
        self.header.set_subtitle(
            f"{profile.name if profile else 'Your business'}  ·  "
            f"{datetime.now().strftime('%A, %d %B %Y')}"
        )

        self.purchase_button = make_button("New purchase", icon_name="cart")
        self.purchase_button.clicked.connect(lambda: self._call("new_purchase"))
        self.expense_button = make_button("Add expense", icon_name="expenses")
        self.expense_button.clicked.connect(lambda: self._call("new_expense"))
        self.sale_button = make_button("Record sale", role="primary", icon_name="plus")
        self.sale_button.clicked.connect(lambda: self._call("new_sale"))
        self.header.add_action(self.purchase_button)
        self.header.add_action(self.expense_button)
        self.header.add_action(self.sale_button)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setObjectName("PageScroll")
        content = QWidget()
        content.setObjectName("ScrollContent")
        self.content_layout = QVBoxLayout(content)
        self.content_layout.setContentsMargins(0, 0, 6, 8)
        self.content_layout.setSpacing(14)
        scroll.setWidget(content)
        self.layout.addWidget(scroll, 1)

        # ----------------------------------------------------------- month band
        self.month_band = QFrame()
        self.month_band.setObjectName("SoftCard")
        month_layout = QHBoxLayout(self.month_band)
        month_layout.setContentsMargins(18, 12, 18, 12)
        month_layout.setSpacing(26)
        self.month_labels: dict[str, QLabel] = {}
        for key, label in (
            ("sales", "Sales this month"),
            ("expenses", "Expenses this month"),
            ("profit", "Profit this month"),
            ("margin", "Net margin"),
        ):
            column = QVBoxLayout()
            column.setSpacing(2)
            caption = QLabel(label.upper())
            caption.setProperty("role", "kpiLabel")
            value = QLabel("—")
            value.setStyleSheet("font-weight: 700; font-size: 15px;")
            column.addWidget(caption)
            column.addWidget(value)
            month_layout.addLayout(column)
            self.month_labels[key] = value
        month_layout.addStretch(1)
        self.month_hint = QLabel("")
        self.month_hint.setProperty("role", "muted")
        month_layout.addWidget(self.month_hint)
        self.reports_link = make_button("Open reports", role="link", icon_name="reports")
        self.reports_link.clicked.connect(lambda: self._call("show_reports"))
        month_layout.addWidget(self.reports_link)
        self.content_layout.addWidget(self.month_band)

        # ----------------------------------------------------------------- KPIs
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        self.sales_card = StatCard(
            "Today's sales", "sales", "positive", palette, clickable=True
        )
        self.sales_card.setToolTip("Open Sales")
        self.sales_card.clicked.connect(lambda: self._call("show_sales"))

        self.expense_card = StatCard(
            "Today's expenses", "expenses", "danger", palette, clickable=True
        )
        self.expense_card.setToolTip("Open Expenses")
        self.expense_card.clicked.connect(lambda: self._call("show_expenses"))

        self.profit_card = StatCard(
            "Estimated profit", "trend-up", "info", palette, clickable=True
        )
        self.profit_card.setToolTip("Open Reports")
        self.profit_card.clicked.connect(lambda: self._call("show_reports"))

        self.owing_card = StatCard(
            "Customers owing", "wallet", "warning", palette, clickable=True
        )
        self.owing_card.setToolTip("Open Money owed to me")
        self.owing_card.clicked.connect(lambda: self._call("show_customer_debt"))

        self.owed_card = StatCard(
            "You owe suppliers", "bank", "danger", palette, clickable=True
        )
        self.owed_card.setToolTip("Open Money I owe")
        self.owed_card.clicked.connect(lambda: self._call("show_supplier_debt"))

        self.stock_card = StatCard(
            "Low stock", "products", "warning", palette, clickable=True
        )
        self.stock_card.setToolTip("Open Products")
        self.stock_card.clicked.connect(lambda: self._call("show_products"))

        self._kpi_cards = [
            self.sales_card,
            self.expense_card,
            self.profit_card,
            self.owing_card,
            self.owed_card,
            self.stock_card,
        ]
        for index, card in enumerate(self._kpi_cards):
            grid.addWidget(card, index // 3, index % 3)
        self.content_layout.addLayout(grid)

        # --------------------------------------------------------------- charts
        charts = QHBoxLayout()
        charts.setSpacing(12)
        sales_chart_card = Card(padding=16, spacing=8)
        sales_header = SectionHeader("Sales trend", "Last 7 days")
        self.trend_total_badge = QLabel("")
        self.trend_total_badge.setProperty("tone", "positive")
        self.trend_total_badge.setVisible(False)
        sales_header.add_action(self.trend_total_badge)
        sales_chart_card.content.addWidget(sales_header)
        self.sales_chart = LineChart(palette, currency=self.currency)
        sales_chart_card.content.addWidget(self.sales_chart, 1)
        charts.addWidget(sales_chart_card, 3)

        expense_card = Card(padding=16, spacing=8)
        expense_header = SectionHeader("Expenses breakdown", "By category this month")
        expense_card.content.addWidget(expense_header)
        self.donut = DonutChart(palette, currency=self.currency)
        expense_card.content.addWidget(self.donut, 1)
        charts.addWidget(expense_card, 2)
        self.content_layout.addLayout(charts)

        # --------------------------------------------------------------- bottom
        bottom = QHBoxLayout()
        bottom.setSpacing(12)
        recent_card = Card(padding=16, spacing=10)
        recent_header = SectionHeader(
            "Recent transactions", "Click a sale to view details or record payment"
        )
        self.view_sales = make_button("View all", role="link")
        self.view_sales.clicked.connect(lambda: self._call("show_sales"))
        recent_header.add_action(self.view_sales)
        recent_card.content.addWidget(recent_header)
        self.recent_layout = QVBoxLayout()
        self.recent_layout.setSpacing(4)
        recent_card.content.addLayout(self.recent_layout)
        recent_card.content.addStretch(1)
        bottom.addWidget(recent_card, 3)

        alerts_card = Card(padding=16, spacing=10)
        alerts_header = SectionHeader("Stock alerts", "Products that need attention")
        self.view_products = make_button("Manage", role="link")
        self.view_products.clicked.connect(lambda: self._call("show_products"))
        alerts_header.add_action(self.view_products)
        alerts_card.content.addWidget(alerts_header)
        self.alerts_layout = QVBoxLayout()
        self.alerts_layout.setSpacing(4)
        alerts_card.content.addLayout(self.alerts_layout)
        alerts_card.content.addStretch(1)
        bottom.addWidget(alerts_card, 2)
        self.content_layout.addLayout(bottom)
        self.content_layout.addStretch(1)
        self.refresh()

    def _call(self, method: str) -> None:
        if self.window and hasattr(self.window, method):
            getattr(self.window, method)()

    def apply_palette(self, palette: Palette) -> None:
        super().apply_palette(palette)
        for card in self._kpi_cards:
            card.set_palette(palette)
        self.sales_chart.set_palette(palette)
        self.donut.set_palette(palette)

    def refresh(self) -> None:
        try:
            data = self.context.dashboard.load()
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not load the dashboard")
            return
        self._render(data)

    def _render(self, data: DashboardData) -> None:
        currency = self.currency
        self.sales_card.set_money(data.today_sales, currency)
        if data.sales_change is not None:
            direction = "vs yesterday"
            self.sales_card.set_meta_tone("positive" if data.sales_change >= 0 else "danger")
            self.sales_card.set_meta(
                f"{format_percent(data.sales_change)} {direction} · "
                f"{data.transaction_count_today} sale{'s' if data.transaction_count_today != 1 else ''}",
            )
        elif data.transaction_count_today > 0:
            self.sales_card.set_meta_tone("positive")
            self.sales_card.set_meta(
                f"{data.transaction_count_today} sale"
                f"{'s' if data.transaction_count_today != 1 else ''} today"
            )
        else:
            self.sales_card.set_meta_tone("neutral")
            self.sales_card.set_meta("No sales recorded today")

        self.expense_card.set_money(data.today_expenses, currency)
        self.expense_card.set_meta("Money spent today")

        self.profit_card.set_value(format_money(data.estimated_profit, currency))
        if data.cost_is_estimate:
            self.profit_card.set_meta("Estimate — some cost prices are missing")
            self.profit_card.set_meta_tone("warning")
        else:
            self.profit_card.set_meta("After cost of goods and expenses")
            self.profit_card.set_meta_tone(
                "positive" if data.estimated_profit >= 0 else "danger"
            )

        self.owing_card.set_money(data.customers_owing, currency)
        self.owing_card.set_meta_tone("warning" if data.customers_owing > 0 else "positive")
        self.owing_card.set_meta(
            f"{data.owing_customer_count} customer"
            f"{'s' if data.owing_customer_count != 1 else ''} to follow up"
            if data.owing_customer_count > 0
            else "All customer balances cleared"
        )

        self.owed_card.set_money(data.suppliers_owed, currency)
        self.owed_card.set_meta_tone("danger" if data.suppliers_owed > 0 else "positive")
        self.owed_card.set_meta(
            f"{data.owed_supplier_count} supplier"
            f"{'s' if data.owed_supplier_count != 1 else ''} to pay"
            if data.owed_supplier_count > 0
            else "No unpaid supplier bills"
        )

        alert_total = data.low_stock_count + data.out_of_stock_count
        self.stock_card.set_value(
            f"{alert_total:,} product{'s' if alert_total != 1 else ''}"
        )
        self.stock_card.set_meta(
            f"{data.low_stock_count} low · {data.out_of_stock_count} out of stock"
            if alert_total > 0
            else "All inventory levels healthy"
        )
        self.stock_card.set_meta_tone(
            "danger" if data.out_of_stock_count else ("warning" if data.low_stock_count else "positive")
        )

        self.month_labels["sales"].setText(format_money(data.month_sales, currency))
        self.month_labels["expenses"].setText(format_money(data.month_expenses, currency))
        self.month_labels["profit"].setText(format_money(data.month_profit, currency))
        self.month_labels["profit"].setStyleSheet(
            f"font-weight: 700; font-size: 15px; color: "
            f"{self.palette.success if data.month_profit >= 0 else self.palette.danger};"
        )
        net_margin = margin_percent(data.month_profit, data.month_sales)
        self.month_labels["margin"].setText(format_percent(net_margin))
        self.month_hint.setText(
            "Profit estimate includes missing cost prices"
            if data.cost_is_estimate
            else "Sales − cost of goods − expenses"
        )

        trend_total = sum((pt.value for pt in data.sales_trend), ZERO)
        self.trend_total_badge.setText(f"7d: {format_money(trend_total, currency)}")
        self.trend_total_badge.setVisible(trend_total > ZERO)

        self.sales_chart.set_points(data.sales_trend)
        self.sales_chart.set_currency(currency)
        self.donut.set_slices(data.expense_breakdown)
        self.donut.set_currency(currency)

        _clear_layout(self.recent_layout)
        if not data.recent_activity:
            empty = QLabel("No sales or expenses yet.\nRecord your first sale to get started.")
            empty.setProperty("role", "muted")
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setMinimumHeight(120)
            self.recent_layout.addWidget(empty)
        for item in data.recent_activity:
            self.recent_layout.addWidget(self._activity_row(item))

        _clear_layout(self.alerts_layout)
        if not data.stock_alerts:
            empty = QLabel("All products are above their warning level.")
            empty.setProperty("role", "muted")
            empty.setWordWrap(True)
            empty.setMinimumHeight(120)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.alerts_layout.addWidget(empty)
        for alert in data.stock_alerts:
            self.alerts_layout.addWidget(self._alert_row(alert))

    def _open_sale(self, sale_id: int) -> None:
        try:
            sale = self.context.sales.get_sale_detail(sale_id)
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not open the sale")
            return
        dialog = SaleDetailDialog(self.context, sale, parent=self)
        dialog.exec()
        if dialog.changed:
            self.refresh()
            if self.window and hasattr(self.window, "refresh_chrome"):
                self.window.refresh_chrome()

    def _activity_row(self, item) -> QWidget:  # noqa: ANN001
        is_sale = item.kind == "sale"
        row = QPushButton()
        row.setObjectName("ActivityRow")
        row.setFlat(True)
        if is_sale:
            row.setCursor(Qt.CursorShape.PointingHandCursor)
            row.setToolTip("Open sale details or record payment")
            row.clicked.connect(lambda _=False, sid=item.reference_id: self._open_sale(sid))
        else:
            row.setCursor(Qt.CursorShape.PointingHandCursor)
            row.setToolTip("Open Expenses")
            row.clicked.connect(lambda _=False: self._call("show_expenses"))

        layout = QHBoxLayout(row)
        layout.setContentsMargins(6, 5, 6, 5)
        layout.setSpacing(10)
        bubble = QFrame()
        bubble.setObjectName("StatIcon")
        bubble.setProperty("tone", "positive" if is_sale else "danger")
        bubble.setFixedSize(32, 32)
        bubble_layout = QHBoxLayout(bubble)
        bubble_layout.setContentsMargins(0, 0, 0, 0)
        bubble_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label = QLabel()
        icon_color = self.palette.success if is_sale else self.palette.danger
        icon_label.setPixmap(
            icon("sales" if is_sale else "expenses", icon_color, 15).pixmap(15, 15)
        )
        bubble_layout.addWidget(icon_label)
        layout.addWidget(bubble)

        text = QVBoxLayout()
        text.setSpacing(1)
        title = QLabel(item.title)
        title.setStyleSheet("font-weight: 600;")
        text.addWidget(title)
        subtitle = QLabel(f"{item.subtitle}  ·  {format_time_ago(item.occurred_at)}")
        subtitle.setProperty("role", "muted")
        text.addWidget(subtitle)
        layout.addLayout(text, 1)

        amount = QLabel(format_money(item.amount, self.currency, signed=True))
        amount.setStyleSheet(f"font-weight: 700; color: {icon_color};")
        layout.addWidget(amount)
        return row

    def _alert_row(self, alert) -> QWidget:  # noqa: ANN001
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(2, 5, 2, 5)
        layout.setSpacing(8)
        text_col = QVBoxLayout()
        text_col.setSpacing(1)
        name = QLabel(alert.name)
        name.setStyleSheet("font-weight: 600;")
        name.setWordWrap(True)
        text_col.addWidget(name)
        if alert.min_stock > 0:
            sub = QLabel(f"Warning level: {alert.min_stock:,}")
            sub.setProperty("role", "faint")
            text_col.addWidget(sub)
        layout.addLayout(text_col, 1)
        label = QLabel(
            "Out of stock" if alert.quantity <= 0 else f"{alert.quantity} left"
        )
        label.setProperty("tone", "danger" if alert.quantity <= 0 else "warning")
        layout.addWidget(label)
        return row
