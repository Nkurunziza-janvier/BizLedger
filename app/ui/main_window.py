"""Application shell: sidebar navigation, top bar, pages and quick actions.

The window owns no business logic. Every number shown comes from the service
layer through the individual pages, and every mutation is delegated to a
dialog that calls a service.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app import APP_NAME, __version__
from app.core.formatting import initials
from app.services.context import AppContext
from app.ui.common import confirm, show_error
from app.ui.components.buttons import IconButton, set_icon
from app.ui.dialogs.detail_dialogs import (
    CustomerDetailDialog,
    SaleDetailDialog,
    SupplierDetailDialog,
)
from app.ui.dialogs.expense_dialog import ExpenseDialog
from app.ui.dialogs.global_search import GlobalSearchDialog
from app.ui.dialogs.party_dialog import CustomerDialog, SupplierDialog
from app.ui.dialogs.product_dialog import ProductDialog
from app.ui.dialogs.purchase_dialog import PurchaseDialog
from app.ui.dialogs.receipt_dialog import ReceiptDialog
from app.ui.dialogs.sale_dialog import SaleDialog
from app.ui.icons import app_icon, icon, logo_pixmap
from app.ui.i18n import LanguageManager
from app.ui.pages.base import PageBase
from app.ui.pages.customer_debt import CustomerDebtPage
from app.ui.pages.customers import CustomersPage
from app.ui.pages.dashboard import DashboardPage
from app.ui.pages.expenses import ExpensesPage
from app.ui.pages.products import ProductsPage
from app.ui.pages.reports import ReportsPage
from app.ui.pages.sales import SalesPage
from app.ui.pages.settings import SettingsPage
from app.ui.pages.supplier_debt import SupplierDebtPage
from app.ui.pages.suppliers import SuppliersPage
from app.ui.theme import ThemeManager

logger = logging.getLogger(__name__)

NAV_GROUPS: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "Overview",
        [
            ("dashboard", "Dashboard", "dashboard"),
            ("sales", "Sales", "sales"),
            ("expenses", "Expenses", "expenses"),
        ],
    ),
    (
        "People",
        [
            ("customers", "Customers", "customers"),
            ("customer_debt", "Money owed to me", "wallet"),
            ("suppliers", "Suppliers", "suppliers"),
            ("supplier_debt", "Money I owe", "bank"),
        ],
    ),
    ("Catalogue", [("products", "Products", "products")]),
    ("Insights", [("reports", "Reports", "reports")]),
]

PAGE_CLASSES: dict[str, type[PageBase]] = {
    "dashboard": DashboardPage,
    "sales": SalesPage,
    "expenses": ExpensesPage,
    "customers": CustomersPage,
    "customer_debt": CustomerDebtPage,
    "suppliers": SuppliersPage,
    "supplier_debt": SupplierDebtPage,
    "products": ProductsPage,
    "reports": ReportsPage,
    "settings": SettingsPage,
}


class MainWindow(QMainWindow):
    def __init__(self, context: AppContext, theme: ThemeManager) -> None:
        super().__init__()
        self.context = context
        self.theme_manager = theme
        self.language_manager = LanguageManager(
            context.business.get_setting("language", "en"), self
        )
        self.currency = (
            context.business.get_profile().currency
            if context.business.get_profile()
            else "RWF"
        )
        self.pages: dict[str, PageBase] = {}
        self.nav_buttons: dict[str, QPushButton] = {}
        self._active_key: str | None = None

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.setMinimumSize(1120, 740)
        self.resize(1360, 880)

        root = QWidget()
        root.setObjectName("AppRoot")
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.sidebar = self._build_sidebar()
        root_layout.addWidget(self.sidebar)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        self.topbar = self._build_topbar()
        content_layout.addWidget(self.topbar)

        self.stack = QStackedWidget()
        self.stack.setObjectName("PageArea")
        content_layout.addWidget(self.stack, 1)
        root_layout.addWidget(content, 1)
        self.setCentralWidget(root)

        self.statusBar().showMessage("Ready")
        self.statusBar().setSizeGripEnabled(False)

        self.theme_manager.theme_changed.connect(self._on_theme_changed)
        self.language_manager.language_changed.connect(self._on_language_changed)
        self._install_shortcuts()
        self.refresh_chrome()
        self.language_manager.apply(self)
        self.navigate("dashboard")
        QTimer.singleShot(50, self.refresh_chrome)

    def _on_language_changed(self, language: str) -> None:
        """Refresh every existing screen immediately after a language change."""
        try:
            self.context.business.set_setting("language", language)
        except Exception:  # noqa: BLE001 - UI remains usable if preferences fail
            logger.warning("Could not remember the language", exc_info=True)
        self.language_manager.apply(self)
        for page in self.pages.values():
            self.language_manager.apply(page)
            try:
                page.refresh()
            except Exception:  # noqa: BLE001
                logger.exception("Could not refresh page after language change")
        self.refresh_chrome()
        self.language_manager.apply(self)
        for page in self.pages.values():
            self.language_manager.apply(page)

    # ------------------------------------------------------------------ chrome
    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(238)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(5)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(4, 0, 4, 0)
        brand_row.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(logo_pixmap(34))
        brand_row.addWidget(logo)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        brand = QLabel(APP_NAME)
        brand.setProperty("role", "brand")
        self.brand_sub = QLabel("Business manager")
        self.brand_sub.setProperty("role", "brandSub")
        brand_text.addWidget(brand)
        brand_text.addWidget(self.brand_sub)
        brand_row.addLayout(brand_text, 1)
        layout.addLayout(brand_row)

        self.demo_badge = QLabel("SAMPLE DATA")
        self.demo_badge.setProperty("tone", "demo")
        self.demo_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.demo_badge.setToolTip(
            "This installation contains sample data. Remove it from Settings "
            "when you are ready to use your real business information."
        )
        self.demo_badge.setVisible(False)
        layout.addWidget(self.demo_badge)
        layout.addSpacing(8)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        for group_name, items in NAV_GROUPS:
            section = QLabel(group_name.upper())
            section.setProperty("role", "navSection")
            layout.addWidget(section)
            layout.addSpacing(2)
            for key, label, icon_name in items:
                button = self._nav_button(key, label, icon_name)
                layout.addWidget(button)

        layout.addStretch(1)
        divider = QFrame()
        divider.setObjectName("Divider")
        divider.setFixedHeight(1)
        divider.setStyleSheet("background: #1A2C23;")
        layout.addWidget(divider)
        layout.addSpacing(4)
        layout.addWidget(self._nav_button("settings", "Settings", "settings"))

        version = QLabel(f"Version {__version__}  ·  Offline")
        version.setStyleSheet("color: #6F857A; font-size: 10px;")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(4)
        layout.addWidget(version)
        return sidebar

    def _nav_button(self, key: str, label: str, icon_name: str) -> QPushButton:
        button = QPushButton(label)
        button.setObjectName("NavButton")
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setIcon(icon(icon_name, "#A7BDB3", 18))
        button.setIconSize(QSize(18, 18))
        button.setToolTip(label)
        button.clicked.connect(lambda _checked=False, k=key: self.navigate(k))
        self.nav_group.addButton(button)
        self.nav_buttons[key] = button
        return button

    def _build_topbar(self) -> QFrame:
        palette = self.theme_manager.palette
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(66)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(22, 11, 22, 11)
        layout.setSpacing(12)

        self.search_button = QPushButton("Search products, customers, sales…")
        self.search_button.setObjectName("TopSearch")
        self.search_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.search_button.setIcon(icon("search", palette.faint, 17))
        self.search_button.setIconSize(QSize(17, 17))
        self.search_button.setMinimumWidth(320)
        self.search_button.setMaximumWidth(430)
        self.search_button.setMinimumHeight(38)
        self.search_button.setToolTip("Search everything  (Ctrl+K)")
        self.search_button.clicked.connect(self.open_search)
        layout.addWidget(self.search_button)
        layout.addStretch(1)

        stock_wrap = QWidget()
        stock_layout = QHBoxLayout(stock_wrap)
        stock_layout.setContentsMargins(0, 0, 0, 0)
        stock_layout.setSpacing(3)
        self.bell_button = IconButton(
            "bell",
            tooltip="Stock alerts",
            color=palette.muted,
            size=18,
            button_size=34,
        )
        self.bell_button.clicked.connect(self._show_stock_alerts)
        stock_layout.addWidget(self.bell_button)
        self.stock_badge = QLabel("0")
        self.stock_badge.setProperty("tone", "warning")
        self.stock_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stock_badge.setToolTip("Products that need attention")
        self.stock_badge.setVisible(False)
        stock_layout.addWidget(self.stock_badge)
        layout.addWidget(stock_wrap)

        self.theme_button = IconButton(
            "moon" if self.theme_manager.mode == "light" else "sun",
            tooltip=(
                "Switch to dark mode"
                if self.theme_manager.mode == "light"
                else "Switch to light mode"
            ),
            color=palette.muted,
            size=18,
            button_size=34,
        )
        self.theme_button.clicked.connect(self.toggle_theme)
        layout.addWidget(self.theme_button)

        self.top_settings_button = IconButton(
            "settings",
            tooltip="Settings",
            color=palette.muted,
            size=18,
            button_size=34,
        )
        self.top_settings_button.clicked.connect(self.show_settings)
        layout.addWidget(self.top_settings_button)

        profile = self.context.business.get_profile()
        avatar_name = (
            profile.owner_name or profile.name if profile else "BizLedger"
        )
        self.avatar = QLabel(initials(avatar_name))
        self.avatar.setObjectName("Avatar")
        self.avatar.setFixedSize(34, 34)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.avatar.setToolTip(avatar_name)
        layout.addWidget(self.avatar)
        return bar

    # ------------------------------------------------------------------ pages
    def _ensure_page(self, key: str) -> PageBase | None:
        page = self.pages.get(key)
        if page is not None:
            return page
        page_class = PAGE_CLASSES.get(key)
        if page_class is None:
            return None
        try:
            page = page_class(
                self.context,
                palette=self.theme_manager.palette,
                window=self,
            )
        except Exception as exc:  # noqa: BLE001 - keep the shell usable
            logger.exception("Could not create page %s", key)
            show_error(self, exc, title="Could not open this page")
            return None
        page.message.connect(self._show_status)
        self.pages[key] = page
        self.stack.addWidget(page)
        self.language_manager.apply(page)
        return page

    def navigate(self, key: str) -> None:
        if key not in PAGE_CLASSES:
            return
        page = self._ensure_page(key)
        if page is None:
            return
        self._active_key = key
        self.stack.setCurrentWidget(page)
        for nav_key, button in self.nav_buttons.items():
            button.setChecked(nav_key == key)
        try:
            page.on_show()
        except Exception as exc:  # noqa: BLE001
            logger.exception("Could not refresh page %s", key)
            show_error(self, exc, title="Could not update this page")

    def refresh_current(self) -> None:
        if self._active_key and self._active_key in self.pages:
            try:
                self.pages[self._active_key].refresh()
            except Exception:  # noqa: BLE001 - page shows its own errors
                logger.exception("Could not refresh the current page")
        self.refresh_chrome()

    def _show_status(self, text: str) -> None:
        self.statusBar().showMessage(text, 4000)

    def refresh_chrome(self) -> None:
        profile = self.context.business.get_profile()
        if profile is not None:
            self.currency = profile.currency
            # Keep already-created pages in sync when the currency changes.
            for page in self.pages.values():
                page.currency = self.currency
            self.setWindowTitle(f"{profile.name} — {APP_NAME}")
            self.brand_sub.setText(profile.name)
            display_name = profile.owner_name or profile.name
            self.avatar.setText(initials(display_name))
            self.avatar.setToolTip(display_name)
            self.demo_badge.setVisible(profile.is_demo)
        try:
            stats = self.context.products.stats()
            count = stats.low_stock + stats.out_of_stock
        except Exception:  # noqa: BLE001 - chrome must never break the app
            logger.warning("Could not load stock alerts", exc_info=True)
            count = 0
        self.stock_badge.setText(str(count))
        self.stock_badge.setVisible(count > 0)
        self.bell_button.setToolTip(
            "All products are above their warning level"
            if count == 0
            else f"{count} product{'s' if count != 1 else ''} need attention"
        )

    # ------------------------------------------------------------------ theme
    def apply_theme(self, mode: str) -> None:
        mode = "dark" if mode == "dark" else "light"
        try:
            self.context.business.set_setting("theme", mode)
        except Exception:  # noqa: BLE001
            logger.warning("Could not remember the theme", exc_info=True)
        if self.theme_manager.mode == mode:
            self._on_theme_changed(mode)
            return
        self.theme_manager.set_mode(mode)

    def toggle_theme(self) -> None:
        self.apply_theme("light" if self.theme_manager.mode == "dark" else "dark")

    def _on_theme_changed(self, mode: str) -> None:
        palette = self.theme_manager.palette
        for key, page in self.pages.items():
            try:
                page.apply_palette(palette)
            except Exception:  # noqa: BLE001
                logger.exception("Could not restyle page %s", key)
        self._refresh_chrome_icons()
        settings = self.pages.get("settings")
        if settings is not None and hasattr(settings, "theme_control"):
            settings.theme_control.set_current(mode)
        current = self.pages.get(self._active_key) if self._active_key else None
        if current is not None and self._active_key != "settings":
            try:
                current.refresh()
            except Exception:  # noqa: BLE001
                logger.exception("Could not repaint the current page")

    def _refresh_chrome_icons(self) -> None:
        palette = self.theme_manager.palette
        dark = self.theme_manager.mode == "dark"
        set_icon(self.search_button, "search", palette.faint)
        set_icon(self.bell_button, "bell", palette.muted)
        set_icon(self.top_settings_button, "settings", palette.muted)
        set_icon(
            self.theme_button,
            "sun" if dark else "moon",
            palette.muted,
        )
        self.theme_button.setToolTip(
            "Switch to light mode" if dark else "Switch to dark mode"
        )

    # --------------------------------------------------------------- shortcuts
    def _install_shortcuts(self) -> None:
        shortcuts = (
            ("Ctrl+K", self.open_search),
            ("Ctrl+N", self.new_sale),
            ("Ctrl+Shift+E", self.new_expense),
            ("Ctrl+Shift+C", self.new_customer),
            ("Ctrl+Shift+P", self.new_product),
        )
        for sequence, callback in shortcuts:
            shortcut = QShortcut(QKeySequence(sequence), self)
            shortcut.activated.connect(callback)

    # ------------------------------------------------------------ navigation API
    def show_dashboard(self) -> None:
        self.navigate("dashboard")

    def show_sales(self) -> None:
        self.navigate("sales")

    def show_expenses(self) -> None:
        self.navigate("expenses")

    def show_customers(self) -> None:
        self.navigate("customers")

    def show_customer_debt(self) -> None:
        self.navigate("customer_debt")

    def show_suppliers(self) -> None:
        self.navigate("suppliers")

    def show_supplier_debt(self) -> None:
        self.navigate("supplier_debt")

    def show_products(self) -> None:
        self.navigate("products")

    def show_reports(self) -> None:
        self.navigate("reports")

    def show_settings(self) -> None:
        self.navigate("settings")

    # --------------------------------------------------------------- quick actions
    def new_sale(self) -> None:
        try:
            product_count = self.context.products.stats().total_products
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not start a sale")
            return
        if product_count == 0:
            if confirm(
                self,
                "Add a product first",
                "You need at least one product before recording a sale. "
                "Add a product now?",
                accept_text="Add product",
            ):
                self.new_product()
            return
        dialog = SaleDialog(self.context, parent=self)
        if not dialog.exec():
            return
        self.refresh_chrome()
        sale = dialog.created_sale
        if sale is not None:
            receipt = ReceiptDialog(self.context, sale, parent=self)
            receipt.exec()
            if receipt.restart_sale:
                QTimer.singleShot(0, self.new_sale)
        self.refresh_current()

    def new_purchase(self) -> None:
        try:
            supplier_count = self.context.suppliers.list_suppliers(page_size=1).total
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not start a purchase")
            return
        if supplier_count == 0:
            if confirm(
                self,
                "Add a supplier first",
                "Purchases are recorded against a supplier. Add one now?",
                accept_text="Add supplier",
            ):
                self.new_supplier()
            return
        dialog = PurchaseDialog(self.context, parent=self)
        if dialog.exec():
            self.refresh_current()

    def new_expense(self) -> None:
        if ExpenseDialog(self.context, parent=self).exec():
            self.refresh_current()

    def new_customer(self) -> None:
        dialog = CustomerDialog(self.context, parent=self)
        if dialog.exec():
            self.refresh_current()
            self._show_status("Customer added")

    def new_supplier(self) -> None:
        dialog = SupplierDialog(self.context, parent=self)
        if dialog.exec():
            self.refresh_current()
            self._show_status("Supplier added")

    def new_product(self) -> None:
        dialog = ProductDialog(self.context, parent=self)
        if dialog.exec():
            self.refresh_current()
            self._show_status("Product added")

    # ------------------------------------------------------------------ search
    def open_search(self) -> None:
        dialog = GlobalSearchDialog(self.context, parent=self)
        if not dialog.exec() or not dialog.selected:
            return
        kind, entity_id = dialog.selected
        try:
            if kind == "customer":
                detail = CustomerDetailDialog(self.context, entity_id, parent=self)
                detail.exec()
                if detail.changed:
                    self.refresh_current()
            elif kind == "supplier":
                detail = SupplierDetailDialog(self.context, entity_id, parent=self)
                detail.exec()
                if detail.changed:
                    self.refresh_current()
            elif kind == "sale":
                sale = self.context.sales.get_sale_detail(entity_id)
                detail = SaleDetailDialog(self.context, sale, parent=self)
                detail.exec()
                if detail.changed:
                    self.refresh_current()
            elif kind == "expense":
                self.navigate("expenses")
                self._show_status("Search for the expense in the list to edit it")
            elif kind == "product":
                self.navigate("products")
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not open that record")

    # -------------------------------------------------------------- stock alerts
    def _show_stock_alerts(self) -> None:
        try:
            data = self.context.dashboard.load()
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not load stock alerts")
            return
        menu = QMenu(self)
        alerts = data.stock_alerts
        if not alerts:
            action = menu.addAction("All products are above their warning level")
            action.setEnabled(False)
        else:
            heading = menu.addAction(
                f"{len(alerts)} product{'s' if len(alerts) != 1 else ''} need attention"
            )
            heading.setEnabled(False)
            for alert in alerts[:8]:
                if alert.quantity <= 0:
                    label = f"{alert.name} — out of stock"
                else:
                    label = f"{alert.name} — {alert.quantity:,} left"
                item = menu.addAction(label)
                item.triggered.connect(self.show_products)
            if len(alerts) > 8:
                extra = menu.addAction(f"+ {len(alerts) - 8} more…")
                extra.triggered.connect(self.show_products)
        menu.addSeparator()
        open_products = menu.addAction("Open products")
        open_products.triggered.connect(self.show_products)
        menu.exec(
            self.bell_button.mapToGlobal(
                self.bell_button.rect().bottomLeft()
            )
        )

    # ------------------------------------------------------------------ closing
    def closeEvent(self, event) -> None:  # noqa: N802
        try:
            self.context.db.checkpoint()
        except Exception:  # noqa: BLE001
            logger.warning("Could not checkpoint the database on exit", exc_info=True)
        super().closeEvent(event)
