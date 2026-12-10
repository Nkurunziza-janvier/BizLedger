"""Reporting centre with live previews and PDF / Excel export."""

from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.reports.excel import export_report_excel
from app.reports.models import ReportResult
from app.reports.pdf import export_report_pdf
from app.services.dto import PageResult  # noqa: F401 - type clarity
from app.ui.common import (
    ask_save_file,
    ensure_extension,
    open_path,
    print_file,
    safe_filename,
    show_error,
)
from app.ui.components.buttons import make_button
from app.ui.components.cards import Card, SmallStat
from app.ui.components.empty_state import EmptyState
from app.ui.components.inputs import DateInput, SegmentedControl, SelectInput
from app.ui.components.tables import DataTable, status_tone
from app.ui.pages.base import PageBase
from app.ui.theme import Palette


REPORT_OPTIONS = [
    ("sales", "Sales report"),
    ("expenses", "Expense report"),
    ("profit", "Profit report"),
    ("customer_debt", "Money owed to me"),
    ("supplier_debt", "Money I owe"),
    ("inventory", "Inventory report"),
    ("product_performance", "Product performance"),
]

DATED_REPORTS = {"sales", "expenses", "profit", "product_performance"}


class ReportsPage(PageBase):
    def __init__(self, context, *, palette: Palette, window=None, parent=None) -> None:
        super().__init__(context, palette=palette, window=window, parent=parent)
        self.header.title_label.setText("Reports")
        self.header.set_subtitle("Understand performance and share professional reports.")
        self.result: ReportResult | None = None
        self.preset = "month"

        controls = Card(padding=14, spacing=10)
        top = QHBoxLayout()
        top.setSpacing(10)
        self.type_input = SelectInput()
        for key, label in REPORT_OPTIONS:
            self.type_input.addItem(label, key)
        self.type_input.setMinimumWidth(210)
        self.type_input.currentIndexChanged.connect(self._type_changed)
        type_caption = QLabel("Report")
        type_caption.setProperty("role", "fieldLabel")
        top.addWidget(type_caption)
        top.addWidget(self.type_input)

        self.preset_control = SegmentedControl(
            [
                ("week", "This week"),
                ("month", "This month"),
                ("last_month", "Last month"),
                ("year", "This year"),
                ("custom", "Custom"),
            ]
        )
        self.preset_control.set_current("month")
        self.preset_control.changed.connect(self._preset_changed)
        top.addWidget(self.preset_control)
        top.addStretch(1)
        self.start_input = DateInput()
        self.end_input = DateInput()
        start_caption = QLabel("From")
        start_caption.setProperty("role", "fieldLabel")
        end_caption = QLabel("To")
        end_caption.setProperty("role", "fieldLabel")
        self.date_widgets = [start_caption, self.start_input, end_caption, self.end_input]
        top.addWidget(start_caption)
        top.addWidget(self.start_input)
        top.addWidget(end_caption)
        top.addWidget(self.end_input)
        generate = make_button("Generate", role="primary", icon_name="reports")
        generate.clicked.connect(self.refresh)
        top.addWidget(generate)
        controls.content.addLayout(top)
        self.layout.addWidget(controls)
        self._apply_preset(initial=True)

        self.summary_row = QHBoxLayout()
        self.summary_row.setSpacing(10)
        self.summary_host = QWidget()
        self.summary_host.setLayout(self.summary_row)
        self.summary_row.setContentsMargins(0, 0, 0, 0)
        self.layout.addWidget(self.summary_host)

        preview = Card(padding=14, spacing=10)
        head = QHBoxLayout()
        head.setSpacing(8)
        text = QVBoxLayout()
        text.setSpacing(2)
        self.preview_title = QLabel("Report preview")
        self.preview_title.setProperty("role", "sectionTitle")
        text.addWidget(self.preview_title)
        self.preview_subtitle = QLabel("Choose a report and period.")
        self.preview_subtitle.setProperty("role", "muted")
        text.addWidget(self.preview_subtitle)
        head.addLayout(text, 1)
        self.pdf_button = make_button("Export PDF", icon_name="download")
        self.pdf_button.clicked.connect(self._export_pdf)
        self.excel_button = make_button("Export Excel", icon_name="download")
        self.excel_button.clicked.connect(self._export_excel)
        self.print_button = make_button("Print", icon_name="printer")
        self.print_button.clicked.connect(self._print)
        for button in (self.print_button, self.pdf_button, self.excel_button):
            button.setEnabled(False)
            head.addWidget(button)
        preview.content.addLayout(head)

        self.stack = QStackedWidget()
        self.table = DataTable([], palette=palette, row_height=42)
        self.stack.addWidget(self.table)
        self.empty = EmptyState(
            "No records for this period",
            "Try a different date range, or record some transactions first.",
            icon_name="reports",
            palette=palette,
        )
        self.stack.addWidget(self.empty)
        preview.content.addWidget(self.stack, 1)
        self.notes_label = QLabel("")
        self.notes_label.setProperty("role", "muted")
        self.notes_label.setWordWrap(True)
        preview.content.addWidget(self.notes_label)
        self.layout.addWidget(preview, 1)
        self.refresh()

    # ----------------------------------------------------------------- dates
    def _apply_preset(self, *, initial: bool = False) -> None:
        today = date.today()
        if self.preset == "week":
            start = today - timedelta(days=today.weekday())
            end = today
        elif self.preset == "month":
            start = today.replace(day=1)
            end = today
        elif self.preset == "last_month":
            last_day = today.replace(day=1) - timedelta(days=1)
            start = last_day.replace(day=1)
            end = last_day
        elif self.preset == "year":
            start = today.replace(month=1, day=1)
            end = today
        else:
            return
        self.start_input.setDate(QDate(start.year, start.month, start.day))
        self.end_input.setDate(QDate(end.year, end.month, end.day))

    def _preset_changed(self, key: str) -> None:
        self.preset = key
        if key != "custom":
            self._apply_preset()
            self.refresh()

    def _type_changed(self) -> None:
        self._update_date_visibility()
        self.refresh()

    def _update_date_visibility(self) -> None:
        dated = self.type_input.currentData() in DATED_REPORTS
        for widget in self.date_widgets:
            widget.setVisible(dated)
        self.preset_control.setVisible(dated)

    def _dates(self) -> tuple[date, date]:
        start = self.start_input.date().toPython()
        end = self.end_input.date().toPython()
        return (start, end) if start <= end else (end, start)

    # ---------------------------------------------------------------- refresh
    def refresh(self) -> None:
        self._update_date_visibility()
        key = self.type_input.currentData()
        start, end = self._dates()
        try:
            if key == "sales":
                result = self.context.reports.sales_report(start, end, currency=self.currency)
            elif key == "expenses":
                result = self.context.reports.expense_report(start, end, currency=self.currency)
            elif key == "profit":
                result = self.context.reports.profit_report(start, end, currency=self.currency)
            elif key == "customer_debt":
                result = self.context.reports.customer_debt_report(currency=self.currency)
            elif key == "supplier_debt":
                result = self.context.reports.supplier_debt_report(currency=self.currency)
            elif key == "inventory":
                result = self.context.reports.inventory_report(currency=self.currency)
            else:
                result = self.context.reports.product_performance_report(
                    start, end, currency=self.currency
                )
        except Exception as exc:  # noqa: BLE001
            self.handle_error(exc, title="Could not generate the report")
            return
        self.result = result
        self._render(result)

    def _render(self, result: ReportResult) -> None:
        self.preview_title.setText(result.title)
        self.preview_subtitle.setText(f"{result.subtitle}  ·  {result.period_label}")
        _clear_layout(self.summary_row)
        for item in result.summary:
            widget = SmallStat(item.label, result.summary_display(item))
            self.summary_row.addWidget(widget)
        self.summary_row.addStretch(1)
        self.notes_label.setText("  ".join(result.notes))
        enabled = bool(result.rows)
        for button in (self.pdf_button, self.excel_button, self.print_button):
            button.setEnabled(enabled)
        if not result.rows:
            self.stack.setCurrentWidget(self.empty)
            return
        self.stack.setCurrentWidget(self.table)
        columns = result.columns
        self.table.clear()
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels([column.label for column in columns])
        widths: list[int | None] = []
        for column in columns:
            if column.key in {"product", "customer", "title", "supplier", "expense"}:
                widths.append(None)
            elif column.kind in {"money", "number"}:
                widths.append(120)
            elif column.kind == "date":
                widths.append(110)
            else:
                widths.append(120)
        self.table.configure_columns(widths)
        self.table.setRowCount(len(result.rows))
        for row_index, row in enumerate(result.rows):
            for column_index, column in enumerate(columns):
                text = result.display_value(row, column)
                if column.kind == "status":
                    self.table.set_badge_cell(row_index, column_index, text, status_tone(text))
                else:
                    self.table.set_text_cell(
                        row_index,
                        column_index,
                        text,
                        align_right=column.align == "right",
                        bold=column_index == 0,
                    )

    # ---------------------------------------------------------------- exports
    def _export_pdf(self) -> None:
        if not self.result:
            return
        business = self.context.business.get_profile()
        if not business:
            show_error(self, "The business profile is missing.")
            return
        suggested = self.context.paths.exports_dir / f"{_report_filename(self.result)}.pdf"
        path = ask_save_file(
            self, "Save report as PDF", str(suggested), name_filter="PDF documents (*.pdf)"
        )
        if not path:
            return
        path = ensure_extension(path, ".pdf")
        try:
            export_report_pdf(self.result, business, path)
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not export the PDF")
            return
        open_path(path)

    def _export_excel(self) -> None:
        if not self.result:
            return
        business = self.context.business.get_profile()
        if not business:
            show_error(self, "The business profile is missing.")
            return
        suggested = self.context.paths.exports_dir / f"{_report_filename(self.result)}.xlsx"
        path = ask_save_file(
            self, "Save report as Excel", str(suggested), name_filter="Excel workbooks (*.xlsx)"
        )
        if not path:
            return
        path = ensure_extension(path, ".xlsx")
        try:
            export_report_excel(self.result, business, path)
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not export the Excel file")
            return
        open_path(path)

    def _print(self) -> None:
        if not self.result:
            return
        business = self.context.business.get_profile()
        if not business:
            show_error(self, "The business profile is missing.")
            return
        path = self.context.paths.exports_dir / f"{_report_filename(self.result)}.pdf"
        try:
            export_report_pdf(self.result, business, path)
        except Exception as exc:  # noqa: BLE001
            show_error(self, exc, title="Could not prepare the report")
            return
        print_file(self, path)


def _report_filename(result: ReportResult) -> str:
    period = result.period_label.replace("–", "to").replace(" ", "-")
    return safe_filename(f"{result.key}-{period}", result.key)


def _clear_layout(layout) -> None:  # noqa: ANN001
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget:
            widget.deleteLater()
