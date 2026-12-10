"""Backup creation, validation and restore tests."""

from __future__ import annotations

from app.config import AppPaths
from app.services.context import AppContext


def test_create_and_validate_backup(context, tmp_path):
    target = tmp_path / "manual-backup.db"

    created = context.backup.create_backup(target)

    assert created.exists()
    assert created.stat().st_size > 0
    ok, message = context.backup.validate_backup(created)
    assert ok
    assert "BizLedger" in message


def test_invalid_file_is_not_a_backup(context, tmp_path):
    bad = tmp_path / "bad.db"
    bad.write_text("this is not a database", encoding="utf-8")

    ok, _message = context.backup.validate_backup(bad)

    assert ok is False


def test_auto_backup_runs_only_once_per_day(context):
    first = context.backup.maybe_auto_backup()

    assert first is not None
    assert first.exists()
    assert context.backup.maybe_auto_backup() is None
    assert first in context.backup.list_local_backups()


def test_restore_replaces_live_data_and_keeps_a_safety_copy(tmp_path):
    paths = AppPaths.create(tmp_path / "data")
    ctx = AppContext.open(paths)
    restored: AppContext | None = None
    try:
        ctx.business.create_business(
            {"name": "Backup Shop", "owner_name": "Owner", "currency": "RWF"}
        )
        original_id = ctx.products.create_product(
            {"name": "Original", "sku": "ORIG-1", "quantity": 1}
        )
        snapshot = ctx.backup.create_backup(tmp_path / "snapshot.db")

        ctx.products.create_product({"name": "Later", "sku": "LATE-1", "quantity": 1})
        assert ctx.products.stats().total_products == 2

        safety = ctx.backup.restore_backup(snapshot)
        assert safety.exists()

        restored = AppContext.open(paths)
        assert restored.products.stats().total_products == 1
        assert restored.products.get_product(original_id).name == "Original"
        assert restored.business.get_profile().name == "Backup Shop"
    finally:
        if restored is not None:
            restored.db.dispose()
        ctx.db.dispose()
