"""BizLedger entry point.

Run with ``python main.py`` during development.  The packaged executable uses
the exact same bootstrap so behaviour is identical after building.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication, QMessageBox

from app import APP_NAME, __version__
from app.config import AppPaths
from app.services.context import AppContext
from app.ui.dialogs.onboarding import OnboardingWizard
from app.ui.icons import app_icon
from app.ui.main_window import MainWindow
from app.ui.theme import ThemeManager
from app.utils.logging_setup import configure_logging, excepthook

logger = logging.getLogger("bizledger")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="bizledger",
        description="BizLedger — offline business management for small businesses.",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Use a custom data folder instead of the per-user application data folder.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Create the sample business automatically on an empty installation.",
    )
    parser.add_argument(
        "--no-auto-backup",
        action="store_true",
        help="Skip the automatic daily backup check for this launch.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Write verbose logging to the log file.",
    )
    return parser.parse_args(argv)


def _friendly_excepthook(exc_type, exc, tb) -> None:  # noqa: ANN001
    """Log technical details and show a calm message to the business owner."""
    excepthook(exc_type, exc, tb)
    app = QApplication.instance()
    if app is None:
        return
    box = QMessageBox()
    box.setIcon(QMessageBox.Icon.Critical)
    box.setWindowTitle(APP_NAME)
    box.setText(
        "Something unexpected happened.\n\n"
        "Your saved data is safe. You can keep working, or restart BizLedger "
        "if the problem continues."
    )
    box.setInformativeText(
        "Technical details were written to the BizLedger log file."
    )
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.exec()


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    args = parse_args(arguments)
    paths = AppPaths.create(args.data_dir)
    configure_logging(
        paths.log_path,
        debug=args.debug or os.environ.get("BIZLEDGER_DEBUG", "").lower() in {"1", "true", "yes"},
    )
    logger.info("Starting %s %s", APP_NAME, __version__)
    logger.info("Data folder: %s", paths.root)

    QCoreApplication.setOrganizationName(APP_NAME)
    QCoreApplication.setApplicationName(APP_NAME)
    QCoreApplication.setApplicationVersion(__version__)

    app = QApplication([sys.argv[0]])
    app.setApplicationDisplayName(APP_NAME)
    app.setWindowIcon(app_icon())
    sys.excepthook = _friendly_excepthook

    context: AppContext | None = None
    exit_code = 0
    try:
        context = AppContext.open(paths)

        theme_mode = "light"
        try:
            theme_mode = context.business.get_setting("theme", "light")
        except Exception:  # noqa: BLE001 - fall back to the default theme
            logger.warning("Could not read the saved theme", exc_info=True)
        theme = ThemeManager(app, theme_mode)

        if context.business.get_profile() is None and args.demo:
            context.demo.seed()

        if context.business.get_profile() is None:
            wizard = OnboardingWizard(context)
            if not wizard.exec() or not wizard.completed:
                logger.info("Setup was cancelled; closing BizLedger")
                return 0
        elif not args.no_auto_backup:
            try:
                created = context.backup.maybe_auto_backup()
                if created:
                    logger.info("Automatic backup created at %s", created)
            except Exception:  # noqa: BLE001 - backup failure must not block startup
                logger.warning("Automatic backup check failed", exc_info=True)

        window = MainWindow(context, theme)
        window.show()
        exit_code = app.exec()
    except Exception as exc:  # noqa: BLE001 - final safety net at startup
        logger.exception("BizLedger could not start")
        QMessageBox.critical(
            None,
            APP_NAME,
            "BizLedger could not start.\n\n"
            f"{exc}\n\n"
            f"The technical details were saved to:\n{paths.log_path}",
        )
        exit_code = 1
    finally:
        if context is not None:
            try:
                context.db.checkpoint()
            except Exception:  # noqa: BLE001
                logger.warning("Could not checkpoint the database", exc_info=True)
            try:
                context.db.dispose()
            except Exception:  # noqa: BLE001
                logger.warning("Could not close the database", exc_info=True)
        logger.info("BizLedger stopped with code %s", exit_code)

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
