"""Professional PDF output for reports and customer receipts."""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Sequence

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    Image,
    PageTemplate,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.money import format_money
from app.reports.models import ReportResult
from app.services.dto import BusinessProfile, SaleDetail

logger = logging.getLogger(__name__)

EMERALD = colors.HexColor("#0F6B4F")
EMERALD_DARK = colors.HexColor("#0B3D2E")
EMERALD_SOFT = colors.HexColor("#E8F5EF")
INK = colors.HexColor("#17211E")
MUTED = colors.HexColor("#69736F")
BORDER = colors.HexColor("#E3E8E5")
SURFACE = colors.HexColor("#F7F9F8")
DANGER = colors.HexColor("#B42318")
WARNING = colors.HexColor("#B45309")
POSITIVE = colors.HexColor("#087443")


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "business": ParagraphStyle(
            "business",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=17,
            leading=20,
            textColor=EMERALD_DARK,
            spaceAfter=2,
        ),
        "small": ParagraphStyle(
            "small",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=MUTED,
        ),
        "title": ParagraphStyle(
            "title",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=26,
            textColor=INK,
            spaceAfter=2,
            alignment=TA_LEFT,
        ),
        "subtitle": ParagraphStyle(
            "subtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=MUTED,
        ),
        "cell": ParagraphStyle(
            "cell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=10.5,
            textColor=INK,
        ),
        "cell_right": ParagraphStyle(
            "cell_right",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=10.5,
            textColor=INK,
            alignment=TA_RIGHT,
        ),
        "cell_center": ParagraphStyle(
            "cell_center",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.2,
            leading=10.5,
            textColor=INK,
            alignment=TA_CENTER,
        ),
        "receipt_business": ParagraphStyle(
            "receipt_business",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=14,
            leading=17,
            textColor=EMERALD_DARK,
            alignment=TA_CENTER,
        ),
        "receipt_small": ParagraphStyle(
            "receipt_small",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.2,
            leading=9.4,
            textColor=MUTED,
            alignment=TA_CENTER,
        ),
        "receipt_cell": ParagraphStyle(
            "receipt_cell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.6,
            leading=9.5,
            textColor=INK,
        ),
        "receipt_right": ParagraphStyle(
            "receipt_right",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.6,
            leading=9.5,
            textColor=INK,
            alignment=TA_RIGHT,
        ),
        "receipt_total": ParagraphStyle(
            "receipt_total",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=12,
            textColor=EMERALD_DARK,
        ),
    }


def _logo(path: str | None, size: float = 38) -> Image | None:
    if not path:
        return None
    try:
        if Path(path).is_file() and Path(path).suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".bmp"}:
            image = Image(path, width=size, height=size, kind="proportional")
            image.hAlign = "LEFT"
            return image
    except Exception:
        logger.warning("Could not load business logo at %s", path, exc_info=True)
    return None


def _business_header(business: BusinessProfile, styles: dict, *, centered: bool = False) -> list:
    story: list = []
    logo = _logo(business.logo_path)
    if logo:
        if centered:
            logo.hAlign = "CENTER"
        story.append(logo)
        story.append(Spacer(1, 4))
    if centered:
        story.append(Paragraph(_escape(business.name), styles["receipt_business"]))
        details = "<br/>".join(
            _escape(part) for part in (business.address, business.phone) if part
        )
        if details:
            story.append(Paragraph(details, styles["receipt_small"]))
    else:
        story.append(Paragraph(_escape(business.name), styles["business"]))
        detail_parts = [
            business.business_type,
            business.address,
            business.phone,
        ]
        details = "  •  ".join(_escape(part) for part in detail_parts if part)
        if details:
            story.append(Paragraph(details, styles["small"]))
    return story


def _escape(value: str | None) -> str:
    if not value:
        return ""
    return (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _summary_tables(result: ReportResult) -> list:
    styles = _styles()
    rows_labels: list[str] = []
    rows_values: list[str] = []
    tones: list[str] = []
    for item in result.summary:
        rows_labels.append(item.label)
        rows_values.append(result.summary_display(item))
        tones.append(item.tone)

    chunks: list[Table] = []
    per_row = 4
    for start in range(0, len(rows_labels), per_row):
        labels = rows_labels[start : start + per_row]
        values = rows_values[start : start + per_row]
        tone_chunk = tones[start : start + per_row]
        while len(labels) < per_row:
            labels.append("")
            values.append("")
            tone_chunk.append("neutral")
        label_cells = [
            Paragraph(_escape(label.upper()), ParagraphStyle(
                "summary_label", parent=styles["small"], fontSize=7, leading=9,
                textColor=MUTED,
            ))
            for label in labels
        ]
        value_cells = []
        for index, value in enumerate(values):
            tone = tone_chunk[index]
            color = {
                "positive": POSITIVE,
                "danger": DANGER,
                "warning": WARNING,
            }.get(tone, INK)
            value_cells.append(
                Paragraph(
                    _escape(value),
                    ParagraphStyle(
                        f"summary_value_{index}",
                        parent=styles["cell"],
                        fontName="Helvetica-Bold",
                        fontSize=12,
                        leading=15,
                        textColor=color,
                    ),
                )
            )
        table = Table([label_cells, value_cells], colWidths=None)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), SURFACE),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 9),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                    ("TOPPADDING", (0, 0), (-1, 0), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
                    ("TOPPADDING", (0, 1), (-1, 1), 1),
                    ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
                ]
            )
        )
        chunks.append(table)
        chunks.append(Spacer(1, 5))
    return chunks


def _footer(canvas_obj, doc) -> None:  # noqa: ANN001
    canvas_obj.saveState()
    width, _ = doc.pagesize
    canvas_obj.setStrokeColor(BORDER)
    canvas_obj.setLineWidth(0.5)
    canvas_obj.line(doc.leftMargin, 16 * mm, width - doc.rightMargin, 16 * mm)
    canvas_obj.setFont("Helvetica", 7.2)
    canvas_obj.setFillColor(MUTED)
    canvas_obj.drawString(doc.leftMargin, 11 * mm, "Generated by BizLedger • Offline business records")
    canvas_obj.drawRightString(
        width - doc.rightMargin, 11 * mm, f"Page {doc.page}"
    )
    canvas_obj.restoreState()


def export_report_pdf(result: ReportResult, business: BusinessProfile, output_path: str | Path) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    styles = _styles()
    wide = len(result.columns) > 6
    pagesize = landscape(A4) if wide else A4
    doc = BaseDocTemplate(
        str(output),
        pagesize=pagesize,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=22 * mm,
        title=f"{result.title} — {business.name}",
        author="BizLedger",
        subject=result.period_label,
        creator="BizLedger",
    )
    frame = Frame(
        doc.leftMargin,
        doc.bottomMargin,
        doc.width,
        doc.height,
        id="main",
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
    )
    doc.addPageTemplates([PageTemplate(id="report", frames=[frame], onPage=_footer)])

    story: list = []
    story.extend(_business_header(business, styles))
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1.2, color=EMERALD, spaceAfter=10))
    top = Table(
        [
            [
                Paragraph(_escape(result.title), styles["title"]),
                Paragraph(
                    f'<font color="#0F6B4F"><b>{_escape(result.period_label)}</b></font>',
                    ParagraphStyle(
                        "period", parent=styles["subtitle"], alignment=TA_RIGHT,
                        fontName="Helvetica-Bold", textColor=EMERALD,
                    ),
                ),
            ],
            [
                Paragraph(_escape(result.subtitle), styles["subtitle"]),
                Paragraph(
                    f"Generated {result.generated_at.strftime('%d %b %Y, %H:%M')}",
                    ParagraphStyle("gen", parent=styles["small"], alignment=TA_RIGHT),
                ),
            ],
        ],
        colWidths=[doc.width * 0.68, doc.width * 0.32],
    )
    top.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(top)
    story.append(Spacer(1, 12))
    story.extend(_summary_tables(result))
    story.append(Spacer(1, 6))

    header = [
        Paragraph(
            f'<font color="#FFFFFF"><b>{_escape(column.label)}</b></font>',
            ParagraphStyle(
                "th",
                parent=styles["cell"],
                fontName="Helvetica-Bold",
                textColor=colors.white,
                alignment={"right": TA_RIGHT, "center": TA_CENTER}.get(column.align, TA_LEFT),
            ),
        )
        for column in result.columns
    ]
    data: list[list] = [header]
    for row in result.rows:
        cells = []
        for column in result.columns:
            text = _escape(result.display_value(row, column))
            style = (
                styles["cell_right"]
                if column.align == "right"
                else styles["cell_center"]
                if column.align == "center"
                else styles["cell"]
            )
            cells.append(Paragraph(text, style))
        data.append(cells)
    if not result.rows:
        data.append(
            [
                Paragraph(
                    "No records for this period.",
                    ParagraphStyle("empty", parent=styles["cell"], textColor=MUTED, alignment=TA_CENTER),
                )
            ]
            + [""] * (len(result.columns) - 1)
        )

    available_width = doc.width
    weights = []
    for column in result.columns:
        if column.kind in {"money"}:
            weights.append(1.2)
        elif column.kind in {"number"}:
            weights.append(0.6)
        elif column.kind in {"date"}:
            weights.append(1.0)
        elif column.kind == "status":
            weights.append(0.8)
        else:
            weights.append(1.6 if column.key in {"product", "customer", "supplier", "title"} else 1.2)
    total_weight = sum(weights)
    widths = [available_width * weight / total_weight for weight in weights]
    table = Table(
        data,
        colWidths=widths,
        repeatRows=1,
        hAlign="LEFT",
    )
    style_commands = [
        ("BACKGROUND", (0, 0), (-1, 0), EMERALD),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, BORDER),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
    ]
    for row_index in range(1, len(data)):
        if row_index % 2 == 0:
            style_commands.append(("BACKGROUND", (0, row_index), (-1, row_index), SURFACE))
    table.setStyle(TableStyle(style_commands))
    story.append(table)

    if result.notes:
        story.append(Spacer(1, 10))
        for note in result.notes:
            story.append(
                Paragraph(
                    f"<b>Note:</b> {_escape(note)}",
                    ParagraphStyle(
                        "note",
                        parent=styles["small"],
                        backColor=colors.HexColor("#FFF8E6"),
                        borderColor=colors.HexColor("#F2D9A2"),
                        borderWidth=0.5,
                        borderPadding=7,
                        leading=11,
                    ),
                )
            )
            story.append(Spacer(1, 4))
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            f"<b>{_escape(business.name)}</b> • {_escape(business.phone or business.address or '')}",
            ParagraphStyle("endnote", parent=styles["small"], alignment=TA_CENTER),
        )
    )
    doc.build(story)
    return output


def export_receipt_pdf(
    business: BusinessProfile,
    sale: SaleDetail,
    output_path: str | Path,
    *,
    receipt_size: str | None = None,
) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    size = receipt_size or business.receipt_size or "A4"
    styles = _styles()
    is_roll = size == "80mm"
    if is_roll:
        page_size = (80 * mm, 240 * mm)
        left = right = 5 * mm
    else:
        page_size = A4
        left = right = 26 * mm
    doc = SimpleDocTemplate(
        str(output),
        pagesize=page_size,
        leftMargin=left,
        rightMargin=right,
        topMargin=10 * mm if is_roll else 20 * mm,
        bottomMargin=10 * mm if is_roll else 20 * mm,
        title=f"Receipt {sale.receipt_number} — {business.name}",
        author="BizLedger",
        creator="BizLedger",
    )
    story: list = []
    if not is_roll:
        story.append(Spacer(1, 4))
    story.extend(_business_header(business, styles, centered=True))
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "RECEIPT",
            ParagraphStyle(
                "receipt_kicker",
                parent=styles["receipt_small"],
                fontName="Helvetica-Bold",
                fontSize=7,
                textColor=EMERALD,
                spaceAfter=2,
            ),
        )
    )
    receipt_meta = Table(
        [
            [
                Paragraph(f"<b>Receipt</b> {_escape(sale.receipt_number)}", styles["receipt_cell"]),
                Paragraph(
                    sale.sale_date.strftime("%d %b %Y, %H:%M"),
                    ParagraphStyle("rm", parent=styles["receipt_cell"], alignment=TA_RIGHT),
                ),
            ],
            [
                Paragraph(f"<b>Customer</b> {_escape(sale.customer_name)}", styles["receipt_cell"]),
                Paragraph(
                    _escape(sale.payment_method),
                    ParagraphStyle("rm2", parent=styles["receipt_cell"], alignment=TA_RIGHT),
                ),
            ],
        ],
        colWidths=[doc.width * 0.64, doc.width * 0.36],
    )
    receipt_meta.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(receipt_meta)
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=0.8, color=EMERALD, spaceAfter=6))

    if is_roll:
        header = [
            Paragraph("<b>ITEM</b>", styles["receipt_cell"]),
            Paragraph("<b>QTY</b>", ParagraphStyle("rh", parent=styles["receipt_right"])),
            Paragraph("<b>TOTAL</b>", ParagraphStyle("rh2", parent=styles["receipt_right"])),
        ]
        item_data = [header]
        for item in sale.items:
            item_data.append(
                [
                    Paragraph(_escape(item.product_name), styles["receipt_cell"]),
                    Paragraph(str(item.quantity), ParagraphStyle("q", parent=styles["receipt_cell"], alignment=TA_CENTER)),
                    Paragraph(
                        _escape(format_money(item.line_total, business.currency, include_code=False)),
                        styles["receipt_right"],
                    ),
                ]
            )
        widths = [doc.width * 0.52, doc.width * 0.14, doc.width * 0.34]
    else:
        header = [
            Paragraph("<b>PRODUCT</b>", styles["receipt_cell"]),
            Paragraph("<b>PRICE</b>", ParagraphStyle("rh", parent=styles["receipt_right"])),
            Paragraph("<b>QTY</b>", ParagraphStyle("rhq", parent=styles["receipt_cell"], alignment=TA_CENTER)),
            Paragraph("<b>TOTAL</b>", ParagraphStyle("rh2", parent=styles["receipt_right"])),
        ]
        item_data = [header]
        for item in sale.items:
            item_data.append(
                [
                    Paragraph(_escape(item.product_name), styles["receipt_cell"]),
                    Paragraph(
                        _escape(format_money(item.unit_price, business.currency, include_code=False)),
                        styles["receipt_right"],
                    ),
                    Paragraph(str(item.quantity), ParagraphStyle("q", parent=styles["receipt_cell"], alignment=TA_CENTER)),
                    Paragraph(
                        _escape(format_money(item.line_total, business.currency, include_code=False)),
                        styles["receipt_right"],
                    ),
                ]
            )
        widths = [doc.width * 0.48, doc.width * 0.20, doc.width * 0.10, doc.width * 0.22]
    items_table = Table(item_data, colWidths=widths, repeatRows=1)
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), EMERALD_SOFT),
                ("LINEBELOW", (0, 0), (-1, 0), 0.6, EMERALD),
                ("LINEBELOW", (0, 1), (-1, -1), 0.35, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(items_table)
    story.append(Spacer(1, 8))

    total_rows = [
        ["Subtotal", format_money(sale.subtotal, business.currency, include_code=False)],
    ]
    if sale.discount > 0:
        total_rows.append(["Discount", f"-{format_money(sale.discount, business.currency, include_code=False)}"])
    total_rows.append(["TOTAL", format_money(sale.total, business.currency, include_code=False)])
    total_rows.append(["Paid", format_money(sale.amount_paid, business.currency, include_code=False)])
    if sale.balance > 0:
        total_rows.append(["Balance", format_money(sale.balance, business.currency, include_code=False)])

    totals_data = []
    for index, (label, value) in enumerate(total_rows):
        is_total = label == "TOTAL"
        is_balance = label == "Balance"
        label_style = ParagraphStyle(
            f"tl{index}",
            parent=styles["receipt_total"] if is_total else styles["receipt_cell"],
            alignment=TA_RIGHT,
            textColor=EMERALD_DARK if is_total else (DANGER if is_balance else MUTED),
            fontName="Helvetica-Bold" if is_total else "Helvetica",
        )
        value_style = ParagraphStyle(
            f"tv{index}",
            parent=styles["receipt_total"] if is_total else styles["receipt_cell"],
            alignment=TA_RIGHT,
            textColor=EMERALD_DARK if is_total else (DANGER if is_balance else INK),
            fontName="Helvetica-Bold" if is_total or is_balance else "Helvetica",
        )
        totals_data.append([Paragraph(_escape(label), label_style), Paragraph(_escape(value), value_style)])
    totals = Table(totals_data, colWidths=[doc.width * 0.62, doc.width * 0.38])
    totals.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 1), (-1, 1), 0.4, BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("BACKGROUND", (0, len(total_rows) - 1 if sale.balance > 0 else len(total_rows) - 1), (-1, -1), SURFACE)
                if sale.balance > 0
                else ("BACKGROUND", (0, 0), (-1, -1), colors.white),
            ]
        )
    )
    story.append(totals)
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER, spaceAfter=8))
    story.append(
        Paragraph(
            _escape(business.receipt_footer or "Thank you for your business."),
            ParagraphStyle(
                "thanks",
                parent=styles["receipt_small"],
                fontSize=8,
                leading=11,
                textColor=INK,
                alignment=TA_CENTER,
            ),
        )
    )
    story.append(Spacer(1, 5))
    story.append(
        Paragraph(
            "Powered by BizLedger",
            ParagraphStyle(
                "powered", parent=styles["receipt_small"], fontSize=6.2, textColor=MUTED
            ),
        )
    )
    doc.build(story)
    return output
