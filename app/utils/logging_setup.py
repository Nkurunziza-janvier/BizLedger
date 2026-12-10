"""File logging and a safety net for unexpected exceptions."""

from __future__ import annotations

import logging
import sys
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path


def configure_logging(log_path: Path, *, debug: bool = False) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    level = logging.DEBUG if debug else logging.INFO
    root = logging.getLogger()
    root.setLevel(level)

    for handler in list(root.handlers):
        root.removeHandler(handler)

    formatter = logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = RotatingFileHandler(
        log_path, maxBytes=2_000_000, backupCount=4, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(level)
    root.addHandler(file_handler)

    if sys.stderr is not None and not getattr(sys, "frozen", False):
        stream_handler = logging.StreamHandler(sys.stderr)
        stream_handler.setFormatter(formatter)
        stream_handler.setLevel(level)
        root.addHandler(stream_handler)


def excepthook(exc_type, exc, tb) -> None:  # noqa: ANN001
    """Write unexpected technical exceptions to the log, never to a dialog."""
    logging.getLogger("bizledger.unhandled").critical(
        "Unhandled exception:\n%s", "".join(traceback.format_exception(exc_type, exc, tb))
    )
    sys.__excepthook__(exc_type, exc, tb)
