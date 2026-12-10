"""Shared UI helpers for dialogs, files and friendly error handling."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from app.core.formatting import friendly_error_message

logger = logging.getLogger(__name__)


def show_error(parent: QWidget | None, error: Exception | str, *, title: str = "Something went wrong") -> None:
    message = friendly_error_message(error) if isinstance(error, Exception) else str(error)
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle(title)
    box.setText(message)
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.exec()


def show_info(parent: QWidget | None, message: str, *, title: str = "BizLedger") -> None:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Information)
    box.setWindowTitle(title)
    box.setText(message)
    box.setStandardButtons(QMessageBox.StandardButton.Ok)
    box.exec()


def confirm(
    parent: QWidget | None,
    title: str,
    message: str,
    *,
    accept_text: str = "Continue",
    cancel_text: str = "Cancel",
) -> bool:
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(title)
    box.setText(message)
    box.setStandardButtons(QMessageBox.StandardButton.NoButton)
    accept = box.addButton(accept_text, QMessageBox.ButtonRole.AcceptRole)
    box.addButton(cancel_text, QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() is accept


def ask_open_file(
    parent: QWidget | None,
    title: str,
    *,
    name_filter: str = "All files (*)",
    start_dir: str | Path | None = None,
) -> str:
    path, _ = QFileDialog.getOpenFileName(
        parent, title, str(start_dir or ""), name_filter
    )
    return path


def ask_save_file(
    parent: QWidget | None,
    title: str,
    suggested: str,
    *,
    name_filter: str = "All files (*)",
) -> str:
    path, _ = QFileDialog.getSaveFileName(parent, title, str(suggested), name_filter)
    return path


def ensure_extension(path: str, extension: str) -> str:
    suffix = extension if extension.startswith(".") else f".{extension}"
    return path if path.lower().endswith(suffix.lower()) else f"{path}{suffix}"


def open_path(path: str | Path) -> None:
    target = str(path)
    try:
        if sys.platform == "win32":
            os.startfile(target)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", target])
        else:
            subprocess.Popen(["xdg-open", target])
    except Exception:
        logger.warning("Could not open %s", target, exc_info=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(target))


def print_file(parent: QWidget | None, path: str | Path) -> None:
    """Send a generated PDF to the default printer, falling back to opening it."""
    target = str(path)
    try:
        if sys.platform == "win32":
            os.startfile(target, "print")  # type: ignore[attr-defined]
            return
    except Exception:
        logger.warning("Printing failed for %s", target, exc_info=True)
    open_path(target)
    show_info(
        parent,
        "The document was opened in your PDF viewer. Use the print button there "
        "if it was not sent to the printer automatically.",
        title="Print",
    )


def open_folder(path: str | Path) -> None:
    folder = Path(path)
    folder.mkdir(parents=True, exist_ok=True)
    open_path(folder)


def safe_filename(text: str, fallback: str = "document") -> str:
    cleaned = "".join(
        character if character.isalnum() or character in " -_" else "-"
        for character in (text or "")
    ).strip()
    cleaned = "-".join(part for part in cleaned.split() if part)
    return cleaned[:70] or fallback
