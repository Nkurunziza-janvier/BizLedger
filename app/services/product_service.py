"""Product catalogue, inventory status and stock movement operations."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import uuid4

from sqlalchemy import and_, func, or_, select

from app.core.constants import (
    IN_STOCK_LABEL,
    LOW_STOCK_LABEL,
    OUT_OF_STOCK_LABEL,
    stock_status,
)
from app.core.errors import NotFoundError, ValidationError
from app.core.money import ZERO, money
from app.database.database import Database
from app.models import Category, Product, StockMovement, Supplier
from app.schemas import ProductInput, StockAdjustmentInput
from app.services.base import audit, paginate, validate_input
from app.services.dto import PageResult, ProductRow, ProductStats


class ProductService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------ reads
    def list_products(
        self,
        *,
        search: str = "",
        status: str = "all",
        category_id: int | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> PageResult[ProductRow]:
        filters = []
        if status == "archived":
            filters.append(Product.is_active.is_(False))
        else:
            filters.append(Product.is_active.is_(True))
            if status == "low":
                filters.append(
                    and_(
                        Product.quantity > 0,
                        Product.min_stock > 0,
                        Product.quantity <= Product.min_stock,
                    )
                )
            elif status == "out":
                filters.append(Product.quantity <= 0)
            elif status == "in":
                filters.append(Product.quantity > 0)

        term = (search or "").strip()
        if term:
            pattern = f"%{term}%"
            filters.append(or_(Product.name.ilike(pattern), Product.sku.ilike(pattern)))
        if category_id:
            filters.append(Product.category_id == category_id)

        base = (
            select(Product, Category.name, Supplier.name)
            .outerjoin(Category, Product.category_id == Category.id)
            .outerjoin(Supplier, Product.supplier_id == Supplier.id)
            .where(*filters)
        )
        count_stmt = select(func.count(Product.id)).where(*filters)
        with self.db.session() as session:
            total = int(session.scalar(count_stmt) or 0)
            rows = session.execute(
                paginate(base.order_by(Product.name).offset(0), page, page_size)
            ).all()
            items = [self._row(*row) for row in rows]
        return PageResult(items=items, total=total, page=max(1, page), page_size=page_size)

    def get_product(self, product_id: int) -> ProductRow:
        with self.db.session() as session:
            row = session.execute(
                select(Product, Category.name, Supplier.name)
                .outerjoin(Category, Product.category_id == Category.id)
                .outerjoin(Supplier, Product.supplier_id == Supplier.id)
                .where(Product.id == product_id)
            ).first()
            if not row:
                raise NotFoundError("Product was not found.")
            return self._row(*row)

    def search_for_sale(self, term: str = "", limit: int = 40) -> list[ProductRow]:
        filters = [Product.is_active.is_(True), Product.quantity > 0]
        term = (term or "").strip()
        if term:
            pattern = f"%{term}%"
            filters.append(or_(Product.name.ilike(pattern), Product.sku.ilike(pattern)))
        with self.db.session() as session:
            rows = session.execute(
                select(Product, Category.name, Supplier.name)
                .outerjoin(Category, Product.category_id == Category.id)
                .outerjoin(Supplier, Product.supplier_id == Supplier.id)
                .where(*filters)
                .order_by(Product.name)
                .limit(limit)
            ).all()
            return [self._row(*row) for row in rows]

    def stats(self) -> ProductStats:
        with self.db.session() as session:
            active_filter = Product.is_active.is_(True)
            total = int(session.scalar(select(func.count(Product.id)).where(active_filter)) or 0)
            low = int(
                session.scalar(
                    select(func.count(Product.id)).where(
                        active_filter,
                        Product.quantity > 0,
                        Product.min_stock > 0,
                        Product.quantity <= Product.min_stock,
                    )
                )
                or 0
            )
            out = int(
                session.scalar(
                    select(func.count(Product.id)).where(active_filter, Product.quantity <= 0)
                )
                or 0
            )
            stock_value = money(
                session.scalar(
                    select(func.coalesce(func.sum(Product.quantity * Product.buying_price), 0)).where(
                        active_filter
                    )
                )
                or 0
            )
            retail_value = money(
                session.scalar(
                    select(func.coalesce(func.sum(Product.quantity * Product.selling_price), 0)).where(
                        active_filter
                    )
                )
                or 0
            )
        return ProductStats(
            total_products=total,
            in_stock=max(0, total - low - out),
            low_stock=low,
            out_of_stock=out,
            stock_value=stock_value,
            retail_value=retail_value,
        )

    # ----------------------------------------------------------------- writes
    def create_product(self, data: ProductInput | dict[str, Any]) -> int:
        payload = validate_input(ProductInput, data)
        sku = payload.sku.strip().upper()
        with self.db.transaction() as session:
            self._validate_links(session, payload.category_id, payload.supplier_id)
            if sku and self._sku_exists(session, sku):
                raise ValidationError(f'A product with SKU "{sku}" already exists.')
            product = Product(
                name=payload.name,
                sku=sku or f"TMP-{uuid4().hex[:12]}",
                category_id=payload.category_id,
                buying_price=money(payload.buying_price),
                selling_price=money(payload.selling_price),
                quantity=payload.quantity,
                min_stock=payload.min_stock,
                supplier_id=payload.supplier_id,
                description=payload.description,
                is_active=True,
            )
            session.add(product)
            session.flush()
            if not sku:
                product.sku = f"SKU-{product.id:05d}"
            if product.quantity > 0:
                session.add(
                    StockMovement(
                        product_id=product.id,
                        movement_type="opening",
                        quantity_change=product.quantity,
                        quantity_after=product.quantity,
                        note="Opening stock",
                    )
                )
            audit(
                session,
                "product.created",
                entity_type="product",
                entity_id=product.id,
                description=f"Product added: {product.name}",
                details={"quantity": product.quantity},
            )
            return product.id

    def update_product(self, product_id: int, data: ProductInput | dict[str, Any]) -> None:
        payload = validate_input(ProductInput, data)
        sku = payload.sku.strip().upper()
        with self.db.transaction() as session:
            product = session.get(Product, product_id)
            if not product:
                raise NotFoundError("Product was not found.")
            self._validate_links(session, payload.category_id, payload.supplier_id)
            if sku and self._sku_exists(session, sku, exclude_id=product_id):
                raise ValidationError(f'A product with SKU "{sku}" already exists.')
            if not sku:
                sku = product.sku
            product.name = payload.name
            product.sku = sku
            product.category_id = payload.category_id
            product.buying_price = money(payload.buying_price)
            product.selling_price = money(payload.selling_price)
            product.min_stock = payload.min_stock
            product.supplier_id = payload.supplier_id
            product.description = payload.description
            audit(
                session,
                "product.updated",
                entity_type="product",
                entity_id=product.id,
                description=f"Product updated: {product.name}",
            )

    def archive_product(self, product_id: int) -> None:
        with self.db.transaction() as session:
            product = session.get(Product, product_id)
            if not product:
                raise NotFoundError("Product was not found.")
            product.is_active = False
            audit(
                session,
                "product.archived",
                entity_type="product",
                entity_id=product.id,
                description=f"Product archived: {product.name}",
            )

    def restore_product(self, product_id: int) -> None:
        with self.db.transaction() as session:
            product = session.get(Product, product_id)
            if not product:
                raise NotFoundError("Product was not found.")
            product.is_active = True
            audit(
                session,
                "product.restored",
                entity_type="product",
                entity_id=product.id,
                description=f"Product restored: {product.name}",
            )

    def adjust_stock(
        self, product_id: int, quantity_change: int, note: str = "Stock adjustment"
    ) -> int:
        if quantity_change == 0:
            raise ValidationError("Enter a stock change other than zero.")
        with self.db.transaction() as session:
            product = session.get(Product, product_id)
            if not product:
                raise NotFoundError("Product was not found.")
            new_quantity = product.quantity + int(quantity_change)
            if new_quantity < 0:
                raise ValidationError(
                    f"This would make stock negative. {product.name} currently has "
                    f"{product.quantity} in stock."
                )
            product.quantity = new_quantity
            session.add(
                StockMovement(
                    product_id=product.id,
                    movement_type="adjustment",
                    quantity_change=int(quantity_change),
                    quantity_after=new_quantity,
                    note=note or "Stock adjustment",
                )
            )
            audit(
                session,
                "stock.adjusted",
                entity_type="product",
                entity_id=product.id,
                description=(
                    f"Stock for {product.name}: {quantity_change:+d} → {new_quantity}"
                ),
                details={"reason": note},
            )
            return new_quantity

    def adjust_stock_input(self, data: StockAdjustmentInput) -> int:
        return self.adjust_stock(data.product_id, data.quantity_change, data.note)

    # --------------------------------------------------------------- internals
    @staticmethod
    def _validate_links(session, category_id: int | None, supplier_id: int | None) -> None:  # noqa: ANN001
        if category_id is not None:
            category = session.get(Category, category_id)
            if not category or category.category_type != "product":
                raise ValidationError("Choose a valid product category.")
        if supplier_id is not None and session.get(Supplier, supplier_id) is None:
            raise ValidationError("Choose a valid supplier.")

    @staticmethod
    def _sku_exists(session, sku: str, exclude_id: int | None = None) -> bool:  # noqa: ANN001
        query = select(Product.id).where(func.lower(Product.sku) == sku.lower())
        if exclude_id is not None:
            query = query.where(Product.id != exclude_id)
        return session.scalar(query.limit(1)) is not None

    @staticmethod
    def _row(product: Product, category_name: str | None, supplier_name: str | None) -> ProductRow:
        return ProductRow(
            id=product.id,
            name=product.name,
            sku=product.sku,
            category_id=product.category_id,
            category_name=category_name or "Uncategorised",
            buying_price=money(product.buying_price),
            selling_price=money(product.selling_price),
            quantity=product.quantity,
            min_stock=product.min_stock,
            supplier_id=product.supplier_id,
            supplier_name=supplier_name or "—",
            description=product.description,
            is_active=product.is_active,
            status=(
                "Archived"
                if not product.is_active
                else stock_status(product.quantity, product.min_stock)
            ),
            potential_profit=money(
                Decimal(product.selling_price or ZERO) - Decimal(product.buying_price or ZERO)
            ),
            stock_value=money(Decimal(product.quantity) * Decimal(product.buying_price or ZERO)),
        )
