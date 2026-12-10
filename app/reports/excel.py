"""Styled Excel exports for every BizLedger report."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties
from openpyxl.worksheet.table import Table as ExcelTable
from openpyxl.worksheet.table import TableStyleInfo

from app.core.money import decimals_for
from app.reports.models import ReportResult
from app.services.dto import BusinessProfile

EMERALD = "0F6B4F"
EMERALD_DARK = "0B3D2E"
EMERALD_SOFT = "E8F5EF"
SURFACE = "F7F9F8"
BORDER = "DDE4E0"
INK = "17211E"
MUTED = "69736F"
WARNING = "B45309"
DANGER = "B42318"
POSITIVE = "087443"


def _num(value: Decimal | int | float) -> float | int:
    if isinstance(value, Decimal):
        return float(value)
    return value


def export_report_excel(
    result: ReportResult, business: BusinessProfile, output_path: str | Path
) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = _safe_sheet_title(result.title)
    last_col = max(1, len(result.columns))
    last_letter = get_column_letter(last_col)

    ws.merge_cells(f"A1:{last_letter}1")
    cell = ws["A1"]
    cell.value = business.name
    cell.font = Font(name="Calibri", size=18, bold=True, color=EMERALD_DARK)
    cell.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 30

    ws.merge_cells(f"A2:{last_letter}2")
    ws["A2"] = result.title
    ws["A2"].font = Font(name="Calibri", size=14, bold=True, color=INK)
    ws.merge_cells(f"A3:{last_letter}3")
    ws["A3"] = (
        f"{result.subtitle}   •   {result.period_label}   •   "
        f"Generated {result.generated_at.strftime('%d %b %Y %H:%M')}"
    )
    ws["A3"].font = Font(name="Calibri", size=9, color=MUTED)

    summary_row = 5
    if result.summary:
        col = 1
        per_row = min(4, last_col)
        for item in result.summary:
            if col > per_row:
                col = 1
                summary_row += 2
            c1 = ws.cell(row=summary_row, column=col, value=item.label.upper())
            c1.font = Font(name="Calibri", size=8, bold=True, color=MUTED)
            c2 = ws.cell(row=summary_row + 1, column=col, value=result.summary_display(item))
            tone_color = {
                "positive": POSITIVE,
                "danger": DANGER,
                "warning": WARNING,
            }.get(item.tone, INK)
            c2.font = Font(name="Calibri", size=12, bold=True, color=tone_color)
            c1.fill = PatternFill("solid", fgColor=SURFACE)
            c2.fill = PatternFill("solid", fgColor=SURFACE)
            c1.alignment = Alignment(vertical="center", indent=1)
            c2.alignment = Alignment(vertical="center", indent=1)
            c1.border = Border(
                left=Side(style="thin", color=BORDER),
                right=Side(style="thin", color=BORDER),
                top=Side(style="thin", color=BORDER),
            )
            c2.border = Border(
                left=Side(style="thin", color=BORDER),
                right=Side(style="thin", color=BORDER),
                bottom=Side(style="thin", color=BORDER),
            )
            col += 1
        summary_row += 3

    header_row = summary_row + 1
    thin = Side(style="thin", color=BORDER)
    for index, column in enumerate(result.columns, start=1):
        cell = ws.cell(row=header_row, column=index, value=column.label)
        cell.font = Font(name="Calibri", size=9, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=EMERALD)
        cell.alignment = Alignment(
            horizontal={"right": "right", "center": "center"}.get(column.align, "left"),
            vertical="center",
        )
        cell.border = Border(bottom=Side(style="medium", color=EMERALD_DARK))
    ws.row_dimensions[header_row].height = 23

    money_format = "#,##0" if decimals_for(result.currency) == 0 else "#,##0.00"
    for row_index, row in enumerate(result.rows, start=header_row + 1):
        for col_index, column in enumerate(result.columns, start=1):
            raw = row.get(column.key)
            if column.kind == "money":
                value = _num(raw or 0)
                cell = ws.cell(row=row_index, column=col_index, value=value)
                cell.number_format = money_format
            elif column.kind == "number":
                cell = ws.cell(row=row_index, column=col_index, value=int(raw or 0))
                cell.number_format = "#,##0"
            elif column.kind == "date" and isinstance(raw, (date, datetime)):
                value = raw.replace(tzinfo=None) if isinstance(raw, datetime) else raw
                cell = ws.cell(row=row_index, column=col_index, value=value)
                cell.number_format = "DD MMM YYYY"
            else:
                cell = ws.cell(row=row_index, column=col_index, value=raw if raw is not None else "")
            cell.font = Font(name="Calibri", size=9, color=INK)
            cell.alignment = Alignment(
                horizontal={"right": "right", "center": "center"}.get(column.align, "left"),
                vertical="top",
                wrap_text=column.kind == "text",
            )
            cell.border = Border(bottom=thin)
            if (row_index - header_row) % 2 == 0:
                cell.fill = PatternFill("solid", fgColor=SURFACE)

    data_end = header_row + max(1, len(result.rows))
    table_ref = f"A{header_row}:{last_letter}{data_end}"
    if result.rows:
        excel_table = ExcelTable(displayName=f"BizLedger_{result.key}", ref=table_ref)
        excel_table.tableStyleInfo = TableStyleInfo(
            name="TableStyleLight1", showRowStripes=True, showColumnStripes=False
        )
        try:
            ws.add_table(excel_table)
        except ValueError:
            # A very large table name or duplicate could occur; styling already
            # applied to cells, so export remains correct without the object.
            pass
        ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
        ws.auto_filter.ref = table_ref

    widths = {
        "date": 13,
        "receipt": 16,
        "customer": 24,
        "supplier": 24,
        "product": 30,
        "title": 28,
        "category": 18,
        "method": 15,
        "status": 13,
        "sku": 15,
        "phone": 16,
        "purchases": 16,
        "outstanding": 16,
        "amount": 15,
        "total": 15,
        "paid": 15,
        "balance": 15,
        "revenue": 15,
        "cogs": 15,
        "gross": 15,
        "expenses": 15,
        "net": 15,
        "margin": 12,
        "quantity": 10,
        "buying": 14,
        "selling": 14,
        "value": 15,
        "profit": 15,
    }
    for index, column in enumerate(result.columns, start=1):
        ws.column_dimensions[get_column_letter(index)].width = widths.get(column.key, 16)

    note_row = data_end + 2
    if result.notes:
        for note in result.notes:
            ws.merge_cells(
                start_row=note_row,
                start_column=1,
                end_row=note_row,
                end_column=last_col,
            )
            cell = ws.cell(row=note_row, column=1, value=f"Note: {note}")
            cell.font = Font(name="Calibri", size=9, italic=True, color=WARNING)
            cell.fill = PatternFill("solid", fgColor="FFF8E6")
            note_row += 1
    ws.merge_cells(start_row=note_row, start_column=1, end_row=note_row, end_column=last_col)
    footer = ws.cell(row=note_row, column=1, value="Generated by BizLedger • Offline business records")
    footer.font = Font(name="Calibri", size=8, color=MUTED)

    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape" if len(result.columns) > 6 else "portrait"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.print_title_rows = f"{header_row}:{header_row}"

    info = wb.create_sheet("Report info")
    info.sheet_view.showGridLines = False
    info.column_dimensions["A"].width = 26
    info.column_dimensions["B"].width = 60
    info_rows = [
        ("Report", result.title),
        ("Business", business.name),
        ("Period", result.period_label),
        ("Generated", result.generated_at.strftime("%d %b %Y, %H:%M")),
        ("Currency", result.currency),
        ("Application", "BizLedger 1.0 — offline business management"),
    ]
    for row_index, (label, value) in enumerate(info_rows, start=1):
        c1 = info.cell(row=row_index, column=1, value=label)
        c1.font = Font(bold=True, color=EMERALD_DARK)
        info.cell(row=row_index, column=2, value=value).font = Font(color=INK)

    wb.save(output)
    return output


def _safe_sheet_title(title: str) -> str:
    cleaned = "".join(ch for ch in title if ch not in "[]:*?/\\")[:31]
    return cleaned or "Report"
