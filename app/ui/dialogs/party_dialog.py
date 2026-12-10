"""Customer and supplier create/edit dialogs."""

from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QLineEdit, QPlainTextEdit, QWidget

from app.services.context import AppContext
from app.services.dto import CustomerRow, SupplierRow
from app.ui.components.buttons import make_button
from app.ui.components.inputs import FormField, InlineBanner
from app.ui.dialogs.base import BaseDialog


class _PartyDialog(BaseDialog):
    service_name = "customers"
    entity_label = "Customer"

    def __init__(
        self,
        context: AppContext,
        *,
        record: CustomerRow | SupplierRow | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(
            f"Edit {self.entity_label.lower()}" if record else f"Add {self.entity_label.lower()}",
            "Keep contact details ready so it is easy to follow up.",
            width=600,
            min_width=460,
            scrollable=True,
            parent=parent,
        )
        self.context = context
        self.record = record
        self.saved_id: int | None = record.id if record else None
        self.banner = InlineBanner()
        self.body.addWidget(self.banner)

        form = QGridLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText(f"{self.entity_label} name")
        self.name_field = FormField("Name", self.name_input, required=True)

        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("e.g. 0788 123 456")
        self.phone_field = FormField("Phone", self.phone_input)

        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("name@example.com")
        self.email_field = FormField("Email", self.email_input)

        self.address_input = QLineEdit()
        self.address_input.setPlaceholderText("Street, area, city")
        self.address_field = FormField("Address", self.address_input)

        self.notes_input = QPlainTextEdit()
        self.notes_input.setPlaceholderText("Anything useful to remember")
        self.notes_input.setFixedHeight(86)
        self.notes_field = FormField("Notes", self.notes_input)

        form.addWidget(self.name_field, 0, 0)
        form.addWidget(self.phone_field, 0, 1)
        form.addWidget(self.email_field, 1, 0)
        form.addWidget(self.address_field, 1, 1)
        form.addWidget(self.notes_field, 2, 0, 1, 2)
        self.body.addLayout(form)

        cancel = make_button("Cancel")
        cancel.clicked.connect(self.reject)
        save = make_button(f"Save {self.entity_label.lower()}", role="primary", icon_name="check")
        save.clicked.connect(self._save)
        self.add_footer(cancel)
        self.add_footer(save)

        if record:
            self.name_input.setText(record.name)
            self.phone_input.setText(record.phone)
            self.email_input.setText(record.email)
            self.address_input.setText(record.address)
            self.notes_input.setPlainText(record.notes)
        self.name_input.setFocus()

    def _save(self) -> None:
        self.banner.clear()
        self.name_field.clear_error()
        self.email_field.clear_error()
        if not self.name_input.text().strip():
            self.name_field.set_error("Enter a name.")
            self.name_input.setFocus()
            return
        data = {
            "name": self.name_input.text().strip(),
            "phone": self.phone_input.text().strip(),
            "email": self.email_input.text().strip(),
            "address": self.address_input.text().strip(),
            "notes": self.notes_input.toPlainText().strip(),
        }
        try:
            if self.record:
                if self.service_name == "customers":
                    self.context.customers.update_customer(self.record.id, data)
                else:
                    self.context.suppliers.update_supplier(self.record.id, data)
                self.saved_id = self.record.id
            else:
                if self.service_name == "customers":
                    self.saved_id = self.context.customers.create_customer(data)
                else:
                    self.saved_id = self.context.suppliers.create_supplier(data)
        except Exception as exc:  # noqa: BLE001
            message = str(exc)
            if "Email" in message or "email" in message:
                self.email_field.set_error(message)
            else:
                self.banner.show_message(message)
            return
        self.accept()


class CustomerDialog(_PartyDialog):
    service_name = "customers"
    entity_label = "Customer"


class SupplierDialog(_PartyDialog):
    service_name = "suppliers"
    entity_label = "Supplier"
