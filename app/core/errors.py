"""Friendly, user-facing application errors.

Services raise these errors instead of leaking database or Python exceptions
into the UI.  The UI turns each one into an understandable message.
"""

from __future__ import annotations


class BizLedgerError(Exception):
    """Base class for expected business errors."""

    default_message = "Something went wrong. Please try again."

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message or self.default_message)
        self.message = message or self.default_message


class ValidationError(BizLedgerError):
    default_message = "Please check the information you entered."


class NotFoundError(BizLedgerError):
    default_message = "That record could not be found."


class InsufficientStockError(ValidationError):
    default_message = "There is not enough stock for this sale."


class PaymentError(ValidationError):
    default_message = "The payment amount is not valid."


class DataSafetyError(BizLedgerError):
    default_message = "BizLedger stopped this action to protect your data."


class BackupError(BizLedgerError):
    default_message = "The backup could not be completed."
