"""Business profile, preferences and category reference data."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from sqlalchemy import select

from app.core.errors import NotFoundError, ValidationError
from app.database.database import Database
from app.models import AppSetting, Business, Category
from app.schemas import BusinessInput
from app.services.base import audit, validate_input
from app.services.dto import BusinessProfile, CategoryOption

logger = logging.getLogger(__name__)

SETTING_DEFAULTS = {
    "theme": "light",
    "language": "en",
    "auto_backup": "true",
    "last_backup_at": "",
    "last_auto_backup": "",
}


class BusinessService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.ensure_defaults()

    def ensure_defaults(self) -> None:
        with self.db.transaction() as session:
            existing = {
                row.key
                for row in session.scalars(select(AppSetting)).all()
            }
            for key, value in SETTING_DEFAULTS.items():
                if key not in existing:
                    session.add(AppSetting(key=key, value=value))

    def get_profile(self) -> BusinessProfile | None:
        with self.db.session() as session:
            business = session.scalar(select(Business).order_by(Business.id).limit(1))
            return self._to_profile(business) if business else None

    def is_configured(self) -> bool:
        return self.get_profile() is not None

    def create_business(self, data: BusinessInput | dict[str, Any]) -> BusinessProfile:
        payload = validate_input(BusinessInput, data)
        with self.db.transaction() as session:
            if session.scalar(select(Business).limit(1)) is not None:
                raise ValidationError("A business profile already exists.")
            business = Business(
                name=payload.name,
                business_type=payload.business_type,
                currency=payload.currency,
                owner_name=payload.owner_name,
                phone=payload.phone,
                address=payload.address,
                logo_path=payload.logo_path,
                receipt_footer=payload.receipt_footer,
                receipt_size=payload.receipt_size,
                onboarding_completed=True,
            )
            session.add(business)
            session.flush()
            audit(
                session,
                "business.created",
                entity_type="business",
                entity_id=business.id,
                description=f"Business profile created: {business.name}",
            )
            return self._to_profile(business)

    def update_business(self, data: BusinessInput | dict[str, Any]) -> BusinessProfile:
        payload = validate_input(BusinessInput, data)
        with self.db.transaction() as session:
            business = session.scalar(select(Business).order_by(Business.id).limit(1))
            if not business:
                raise NotFoundError("Business profile was not found.")
            old_currency = business.currency
            business.name = payload.name
            business.business_type = payload.business_type
            business.currency = payload.currency
            business.owner_name = payload.owner_name
            business.phone = payload.phone
            business.address = payload.address
            business.logo_path = payload.logo_path
            business.receipt_footer = payload.receipt_footer
            business.receipt_size = payload.receipt_size
            business.onboarding_completed = True
            audit(
                session,
                "business.updated",
                entity_type="business",
                entity_id=business.id,
                description="Business settings updated",
                details={"previous_currency": old_currency, "currency": business.currency},
            )
            session.flush()
            return self._to_profile(business)

    def set_currency(self, currency: str) -> None:
        profile = self.get_profile()
        if not profile:
            raise NotFoundError("Business profile was not found.")
        self.update_business(
            BusinessInput(
                name=profile.name,
                business_type=profile.business_type,
                currency=currency,
                owner_name=profile.owner_name,
                phone=profile.phone,
                address=profile.address,
                logo_path=profile.logo_path,
                receipt_footer=profile.receipt_footer,
                receipt_size=profile.receipt_size,
            )
        )

    def get_setting(self, key: str, default: str = "") -> str:
        with self.db.session() as session:
            setting = session.scalar(select(AppSetting).where(AppSetting.key == key))
            return setting.value if setting else default

    def set_setting(self, key: str, value: str) -> None:
        with self.db.transaction() as session:
            setting = session.scalar(select(AppSetting).where(AppSetting.key == key))
            if setting:
                setting.value = value
                setting.updated_at = datetime.now().replace(microsecond=0)
            else:
                session.add(AppSetting(key=key, value=value))

    def categories(self, category_type: str) -> list[CategoryOption]:
        with self.db.session() as session:
            rows = session.scalars(
                select(Category)
                .where(Category.category_type == category_type)
                .order_by(Category.name)
            ).all()
            return [CategoryOption(id=row.id, name=row.name) for row in rows]

    def record_backup_time(self, *, automatic: bool) -> None:
        key = "last_auto_backup" if automatic else "last_backup_at"
        self.set_setting(key, datetime.now().isoformat(timespec="seconds"))

    @staticmethod
    def _to_profile(business: Business) -> BusinessProfile:
        return BusinessProfile(
            id=business.id,
            name=business.name,
            business_type=business.business_type,
            currency=business.currency,
            owner_name=business.owner_name,
            phone=business.phone,
            address=business.address,
            logo_path=business.logo_path,
            receipt_footer=business.receipt_footer,
            receipt_size=business.receipt_size,
            is_demo=business.is_demo,
            onboarding_completed=business.onboarding_completed,
        )
