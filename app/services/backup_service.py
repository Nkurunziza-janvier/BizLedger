"""Safe local backup and restore using SQLite's online backup API."""

from __future__ import annotations

import logging
import shutil
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

from app.config import AppPaths
from app.core.errors import BackupError
from app.database.database import Database
from app.services.business_service import BusinessService

logger = logging.getLogger(__name__)

REQUIRED_TABLES = {"businesses", "products", "sales", "sale_items", "expenses", "customers"}


class BackupService:
    def __init__(self, db: Database, paths: AppPaths, business: BusinessService) -> None:
        self.db = db
        self.paths = paths
        self.business = business

    def create_backup(self, destination: str | Path, *, automatic: bool = False) -> Path:
        if self.db.db_path is None:
            raise BackupError("An in-memory database cannot be backed up.")
        source = Path(self.db.db_path)
        if not source.exists():
            raise BackupError("The database file does not exist yet.")
        target = Path(destination)
        if target.resolve() == source.resolve():
            raise BackupError("Choose a different location from the live database.")
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.db.checkpoint()
            with closing(sqlite3.connect(str(source))) as src:
                with closing(sqlite3.connect(str(target))) as dst:
                    src.backup(dst)
                    dst.commit()
            ok, message = self.validate_backup(target)
            if not ok:
                target.unlink(missing_ok=True)
                raise BackupError(f"The backup could not be verified: {message}")
            self.business.record_backup_time(automatic=automatic)
            logger.info("Backup created at %s", target)
            return target
        except BackupError:
            raise
        except Exception as exc:
            logger.exception("Backup failed")
            raise BackupError("The backup could not be created. Check the destination and try again.") from exc

    def create_auto_backup(self) -> Path:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = self.paths.backups_dir / f"BizLedger-auto-{stamp}.db"
        path = self.create_backup(target, automatic=True)
        self._prune_auto_backups()
        return path

    def maybe_auto_backup(self) -> Path | None:
        if self.business.get_setting("auto_backup", "true").lower() != "true":
            return None
        if self.db.db_path is None or not Path(self.db.db_path).exists():
            return None
        if self.business.get_profile() is None:
            return None
        last = self.business.get_setting("last_auto_backup", "")
        if last:
            try:
                last_dt = datetime.fromisoformat(last)
                if datetime.now() - last_dt < timedelta(hours=20):
                    return None
            except ValueError:
                pass
        try:
            return self.create_auto_backup()
        except BackupError:
            logger.warning("Automatic backup skipped", exc_info=True)
            return None

    def validate_backup(self, path: str | Path) -> tuple[bool, str]:
        backup = Path(path)
        if not backup.exists() or backup.stat().st_size == 0:
            return False, "The file is empty or missing."
        try:
            uri = f"file:{backup.as_posix()}?mode=ro"
            with closing(sqlite3.connect(uri, uri=True)) as connection:
                integrity = connection.execute("PRAGMA integrity_check").fetchone()
                if not integrity or integrity[0] != "ok":
                    return False, "The file is not a healthy SQLite database."
                tables = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                missing = REQUIRED_TABLES - tables
                if missing:
                    return False, "This does not look like a BizLedger backup."
                return True, "Valid BizLedger backup"
        except sqlite3.DatabaseError as exc:
            return False, f"Database cannot be opened: {exc}"

    def restore_backup(self, backup_path: str | Path) -> Path:
        """Restore a backup and return the safety copy made before restoring.

        The caller must restart the application afterwards because the engine is
        disposed during the operation.
        """
        backup = Path(backup_path)
        ok, message = self.validate_backup(backup)
        if not ok:
            raise BackupError(f"This backup cannot be restored. {message}")
        if self.db.db_path is None:
            raise BackupError("An in-memory database cannot be restored this way.")
        live = Path(self.db.db_path)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        safety = self.paths.backups_dir / f"BizLedger-before-restore-{stamp}.db"
        try:
            if live.exists():
                self.create_backup(safety)
            self.db.checkpoint()
            self.db.dispose()
            self._remove_sidecars(live)
            shutil.copy2(backup, live)
            ok, message = self.validate_backup(live)
            if not ok:
                if safety.exists():
                    shutil.copy2(safety, live)
                raise BackupError(
                    "Restore failed while validating the restored database. "
                    "Your previous data has been kept."
                )
            logger.info("Database restored from %s; safety copy at %s", backup, safety)
            return safety
        except BackupError:
            raise
        except Exception as exc:
            logger.exception("Restore failed")
            if safety.exists() and not live.exists():
                try:
                    shutil.copy2(safety, live)
                except OSError:
                    logger.exception("Could not copy safety backup back")
            raise BackupError(
                "The restore could not be completed. Your previous database backup is safe in the backups folder."
            ) from exc

    @staticmethod
    def _remove_sidecars(live: Path) -> None:
        """Delete stale WAL/SHM files, tolerating brief Windows lock release.

        Copying a backup over the live file while an old ``-wal`` file is still
        present would replay obsolete pages into the restored database, so a
        sidecar that cannot be removed must abort the restore.
        """
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(live) + suffix)
            for attempt in range(20):
                try:
                    sidecar.unlink(missing_ok=True)
                    break
                except PermissionError:
                    if attempt == 19:
                        raise
                    time.sleep(0.1)

    def list_local_backups(self) -> list[Path]:
        if not self.paths.backups_dir.exists():
            return []
        return sorted(
            self.paths.backups_dir.glob("BizLedger-*.db"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )

    def database_size(self) -> int:
        if self.db.db_path is None or not Path(self.db.db_path).exists():
            return 0
        return Path(self.db.db_path).stat().st_size

    def _prune_auto_backups(self, keep: int = 10) -> None:
        automatic = sorted(
            self.paths.backups_dir.glob("BizLedger-auto-*.db"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        for old in automatic[keep:]:
            try:
                old.unlink()
            except OSError:
                logger.warning("Could not remove old automatic backup %s", old)
