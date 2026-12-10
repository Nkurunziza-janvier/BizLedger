"""Shared service helpers: input conversion, audit and pagination."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError as PydanticValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ValidationError
from app.core.money import money
from app.models import AuditLog

TModel = TypeVar("TModel", bound=BaseModel)

FIELD_LABELS = {
    "name": "Name",
    "title": "Title",
    "amount": "Amount",
    "quantity": "Quantity",
    "unit_price": "Price",
    "unit_cost": "Cost price",
    "discount": "Discount",
    "amount_paid": "Amount paid",
    "phone": "Phone number",
    "email": "Email",
    "currency": "Currency",
    "items": "Products",
    "customer_id": "Customer",
    "supplier_id": "Supplier",
    "payment_method": "Payment method",
}


def validate_input(model: type[TModel], data: TModel | dict[str, Any]) -> TModel:
    if isinstance(data, model):
        return data
    try:
        return model.model_validate(data)
    except PydanticValidationError as exc:
        error = exc.errors()[0]
        location = ".".join(str(part) for part in error.get("loc", ()))
        field_name = location.split(".")[-1]
        label = FIELD_LABELS.get(field_name, field_name.replace("_", " ").title() or "Input")
        message = str(error.get("msg", "is not valid")).replace("Value error, ", "")
        raise ValidationError(f"{label}: {message}.") from exc


def audit(
    session: Session,
    action: str,
    *,
    entity_type: str = "",
    entity_id: int | None = None,
    description: str = "",
    details: dict[str, Any] | None = None,
) -> None:
    session.add(
        AuditLog(
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            description=description[:500],
            details=json.dumps(details or {}, default=str),
        )
    )


def count_query(session: Session, query) -> int:  # noqa: ANN001
    return int(session.scalar(select(func.count()).select_from(query.subquery())) or 0)


def as_money(value: Decimal | int | float | None) -> Decimal:
    return money(value or 0)


def now_or(value: datetime | None) -> datetime:
    return (value or datetime.now()).replace(microsecond=0)


def paginate(query, page: int, page_size: int):  # noqa: ANN001
    page = max(1, int(page))
    page_size = max(1, int(page_size))
    return query.offset((page - 1) * page_size).limit(page_size)
