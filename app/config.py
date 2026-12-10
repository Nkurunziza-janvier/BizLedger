"""Application-wide paths and runtime configuration.

User data deliberately lives outside the installation directory so that a
PyInstaller build can be installed read-only and still work correctly.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from app import APP_NAME, __version__

APP_DIR_NAME = "BizLedger"
DB_FILENAME = "bizledger.db"
LOG_FILENAME = "bizledger.log"


def _default_data_root() -> Path:
    override = os.environ.get("BIZLEDGER_DATA_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()

    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        if base:
            return Path(base) / APP_DIR_NAME
    elif sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    return Path.home() / ".local" / "share" / APP_DIR_NAME


def resources_dir() -> Path:
    """Return the bundled resources folder in source and frozen builds."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS")) / "app" / "resources"
    return Path(__file__).resolve().parent / "resources"


@dataclass(frozen=True, slots=True)
class AppPaths:
    root: Path
    db_path: Path
    logs_dir: Path
    backups_dir: Path
    exports_dir: Path
    attachments_dir: Path

    @classmethod
    def create(cls, root: Path | None = None) -> "AppPaths":
        root = Path(root) if root else _default_data_root()
        paths = cls(
            root=root,
            db_path=root / DB_FILENAME,
            logs_dir=root / "logs",
            backups_dir=root / "backups",
            exports_dir=root / "exports",
            attachments_dir=root / "attachments",
        )
        paths.ensure()
        return paths

    def ensure(self) -> None:
        for folder in (
            self.root,
            self.logs_dir,
            self.backups_dir,
            self.exports_dir,
            self.attachments_dir,
        ):
            folder.mkdir(parents=True, exist_ok=True)

    @property
    def log_path(self) -> Path:
        return self.logs_dir / LOG_FILENAME


APP_VERSION = __version__
CURRENCY_DEFAULT = "RWF"
