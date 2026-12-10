"""Inline SVG icon set and the BizLedger brand mark."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtSvg import QSvgRenderer

_SVG: dict[str, str] = {
    "dashboard": """
        <rect x="3" y="3" width="7" height="7" rx="1.8"/>
        <rect x="14" y="3" width="7" height="7" rx="1.8"/>
        <rect x="3" y="14" width="7" height="7" rx="1.8"/>
        <rect x="14" y="14" width="7" height="7" rx="1.8"/>
    """,
    "sales": """
        <path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z"/>
        <path d="M3 6h18"/>
        <path d="M16 10a4 4 0 0 1-8 0"/>
    """,
    "expenses": """
        <path d="M4 2h16v20l-3-2-2 2-3-2-3 2-2-2-3 2Z"/>
        <path d="M8 7h8"/>
        <path d="M8 11h8"/>
        <path d="M8 15h5"/>
    """,
    "customers": """
        <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/>
        <circle cx="9" cy="7" r="4"/>
        <path d="M22 21v-2a4 4 0 0 0-3-3.87"/>
        <path d="M16 3.13a4 4 0 0 1 0 7.75"/>
    """,
    "suppliers": """
        <path d="M1 3h15v13H1z"/>
        <path d="M16 8h4l3 3v5h-7V8z"/>
        <circle cx="5.5" cy="18.5" r="2.5"/>
        <circle cx="18.5" cy="18.5" r="2.5"/>
    """,
    "products": """
        <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/>
        <path d="m3.3 7 8.7 5 8.7-5"/>
        <path d="M12 22V12"/>
    """,
    "reports": """
        <path d="M3 3v18h18"/>
        <path d="M7 16v-5"/>
        <path d="M12 16V8"/>
        <path d="M17 16V4"/>
    """,
    "settings": """
        <circle cx="12" cy="12" r="3"/>
        <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>
    """,
    "search": """
        <circle cx="11" cy="11" r="7"/>
        <path d="m21 21-4.35-4.35"/>
    """,
    "bell": """
        <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/>
        <path d="M13.73 21a2 2 0 0 1-3.46 0"/>
    """,
    "plus": """
        <path d="M12 5v14"/>
        <path d="M5 12h14"/>
    """,
    "minus": """
        <path d="M5 12h14"/>
    """,
    "edit": """
        <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
        <path d="M18.5 2.5a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4Z"/>
    """,
    "trash": """
        <path d="M3 6h18"/>
        <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/>
        <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
        <path d="M10 11v6"/>
        <path d="M14 11v6"/>
    """,
    "eye": """
        <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
        <circle cx="12" cy="12" r="3"/>
    """,
    "arrow-left": """
        <path d="M19 12H5"/>
        <path d="m12 19-7-7 7-7"/>
    """,
    "arrow-right": """
        <path d="M5 12h14"/>
        <path d="m12 5 7 7-7 7"/>
    """,
    "chevron-down": """
        <path d="m6 9 6 6 6-6"/>
    """,
    "chevron-left": """
        <path d="m15 18-6-6 6-6"/>
    """,
    "chevron-right": """
        <path d="m9 18 6-6-6-6"/>
    """,
    "download": """
        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
        <path d="m7 10 5 5 5-5"/>
        <path d="M12 15V3"/>
    """,
    "printer": """
        <path d="M6 9V2h12v7"/>
        <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/>
        <rect x="6" y="14" width="12" height="8"/>
    """,
    "file": """
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
        <path d="M14 2v6h6"/>
        <path d="M16 13H8"/>
        <path d="M16 17H8"/>
        <path d="M10 9H8"/>
    """,
    "x": """
        <path d="M18 6 6 18"/>
        <path d="m6 6 12 12"/>
    """,
    "check": """
        <path d="M20 6 9 17l-5-5"/>
    """,
    "alert": """
        <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
        <path d="M12 9v4"/>
        <path d="M12 17h.01"/>
    """,
    "trend-up": """
        <path d="m23 6-9.5 9.5-5-5L1 18"/>
        <path d="M17 6h6v6"/>
    """,
    "trend-down": """
        <path d="m23 18-9.5-9.5-5 5L1 6"/>
        <path d="M17 18h6v-6"/>
    """,
    "arrow-up-right": """
        <path d="M7 17 17 7"/>
        <path d="M7 7h10v10"/>
    """,
    "more": """
        <circle cx="12" cy="12" r="1"/>
        <circle cx="19" cy="12" r="1"/>
        <circle cx="5" cy="12" r="1"/>
    """,
    "image": """
        <rect x="3" y="3" width="18" height="18" rx="2"/>
        <circle cx="8.5" cy="8.5" r="1.5"/>
        <path d="m21 15-5-5L5 21"/>
    """,
    "calendar": """
        <rect x="3" y="4" width="18" height="18" rx="2"/>
        <path d="M16 2v4"/>
        <path d="M8 2v4"/>
        <path d="M3 10h18"/>
    """,
    "database": """
        <ellipse cx="12" cy="5" rx="9" ry="3"/>
        <path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/>
        <path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/>
    """,
    "sun": """
        <circle cx="12" cy="12" r="4"/>
        <path d="M12 2v2"/>
        <path d="M12 20v2"/>
        <path d="m4.93 4.93 1.41 1.41"/>
        <path d="m17.66 17.66 1.41 1.41"/>
        <path d="M2 12h2"/>
        <path d="M20 12h2"/>
        <path d="m6.34 17.66-1.41 1.41"/>
        <path d="m19.07 4.93-1.41 1.41"/>
    """,
    "moon": """
        <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
    """,
    "store": """
        <path d="M3 9 4.5 3h15L21 9"/>
        <path d="M3 9a3 3 0 0 0 6 0 3 3 0 0 0 6 0 3 3 0 0 0 6 0"/>
        <path d="M5 12v9h14v-9"/>
        <path d="M9 21v-6h6v6"/>
    """,
    "user": """
        <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
        <circle cx="12" cy="7" r="4"/>
    """,
    "wallet": """
        <path d="M20 12V8H6a2 2 0 0 1 0-4h12v4"/>
        <path d="M4 6v12a2 2 0 0 0 2 2h14v-4"/>
        <path d="M18 12a2 2 0 0 0 0 4h4v-4Z"/>
    """,
    "credit-card": """
        <rect x="1" y="4" width="22" height="16" rx="2"/>
        <path d="M1 10h22"/>
    """,
    "refresh": """
        <path d="M23 4v6h-6"/>
        <path d="M1 20v-6h6"/>
        <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10"/>
        <path d="M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/>
    """,
    "archive": """
        <path d="M21 8v13H3V8"/>
        <rect x="1" y="3" width="22" height="5" rx="1"/>
        <path d="M10 12h4"/>
    """,
    "external": """
        <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
        <path d="M15 3h6v6"/>
        <path d="M10 14 21 3"/>
    """,
    "info": """
        <circle cx="12" cy="12" r="10"/>
        <path d="M12 16v-4"/>
        <path d="M12 8h.01"/>
    """,
    "check-circle": """
        <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>
        <path d="m22 4-10 10.01-3-3"/>
    """,
    "clock": """
        <circle cx="12" cy="12" r="10"/>
        <path d="M12 6v6l4 2"/>
    """,
    "filter": """
        <path d="M22 3H2l8 9.46V19l4 2v-8.54Z"/>
    """,
    "help": """
        <circle cx="12" cy="12" r="10"/>
        <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/>
        <path d="M12 17h.01"/>
    """,
    "bank": """
        <path d="m3 10 9-6 9 6"/>
        <path d="M5 10v8"/>
        <path d="M9 10v8"/>
        <path d="M15 10v8"/>
        <path d="M19 10v8"/>
        <path d="M3 21h18"/>
    """,
    "cart": """
        <circle cx="9" cy="21" r="1"/>
        <circle cx="20" cy="21" r="1"/>
        <path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6"/>
    """,
    "lock": """
        <rect x="3" y="11" width="18" height="11" rx="2"/>
        <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
    """,
    "layout": """
        <rect x="3" y="3" width="18" height="18" rx="2"/>
        <path d="M9 3v18"/>
        <path d="M9 9h12"/>
    """,
}


def _svg_document(name: str, color: str) -> bytes:
    body = _SVG.get(name)
    if body is None:
        body = _SVG["circle"] if "circle" in _SVG else '<circle cx="12" cy="12" r="8"/>'
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"
        viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8"
        stroke-linecap="round" stroke-linejoin="round">{body}</svg>""".encode("utf-8")


@lru_cache(maxsize=512)
def icon(name: str, color: str = "#16231E", size: int = 20) -> QIcon:
    return QIcon(pixmap(name, color, size))


@lru_cache(maxsize=512)
def pixmap(name: str, color: str = "#16231E", size: int = 20) -> QPixmap:
    scale = 2
    canvas = QPixmap(size * scale, size * scale)
    canvas.fill(Qt.GlobalColor.transparent)
    canvas.setDevicePixelRatio(scale)
    renderer = QSvgRenderer(_svg_document(name, color))
    painter = QPainter(canvas)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return canvas


def logo_pixmap(size: int = 38) -> QPixmap:
    scale = 2
    canvas_size = size * scale
    pixmap_ = QPixmap(canvas_size, canvas_size)
    pixmap_.fill(Qt.GlobalColor.transparent)
    pixmap_.setDevicePixelRatio(scale)

    painter = QPainter(pixmap_)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Rich deep-emerald to teal squircle badge
    pad = max(0.5, size * 0.025)
    rect = QRectF(pad, pad, size - 2 * pad, size - 2 * pad)
    radius = size * 0.24
    outer = QPainterPath()
    outer.addRoundedRect(rect, radius, radius)

    bg_grad = QLinearGradient(0, 0, size, size)
    bg_grad.setColorAt(0.0, QColor("#072C22"))
    bg_grad.setColorAt(0.55, QColor("#0B5E46"))
    bg_grad.setColorAt(1.0, QColor("#128C66"))
    painter.fillPath(outer, bg_grad)

    # Subtle top-left inner sheen for depth
    sheen = QLinearGradient(0, 0, 0, size)
    sheen.setColorAt(0.0, QColor(255, 255, 255, 52))
    sheen.setColorAt(0.45, QColor(255, 255, 255, 10))
    sheen.setColorAt(1.0, QColor(0, 0, 0, 28))
    painter.setPen(QPen(sheen, max(0.8, size * 0.03)))
    painter.drawPath(outer)

    # Soft shadow behind the ledger card
    card_left = size * 0.21
    card_top = size * 0.19
    card_w = size * 0.58
    card_h = size * 0.62
    card_r = size * 0.09
    shadow_path = QPainterPath()
    shadow_path.addRoundedRect(
        QRectF(card_left, card_top + size * 0.03, card_w, card_h),
        card_r,
        card_r,
    )
    painter.fillPath(shadow_path, QColor(4, 24, 18, 85))

    # Crisp white ledger book card with folded top-right corner
    fold = size * 0.13
    page = QPainterPath()
    page.moveTo(card_left + card_r, card_top)
    page.lineTo(card_left + card_w - fold, card_top)
    page.lineTo(card_left + card_w, card_top + fold)
    page.lineTo(card_left + card_w, card_top + card_h - card_r)
    page.quadTo(
        card_left + card_w,
        card_top + card_h,
        card_left + card_w - card_r,
        card_top + card_h,
    )
    page.lineTo(card_left + card_r, card_top + card_h)
    page.quadTo(
        card_left,
        card_top + card_h,
        card_left,
        card_top + card_h - card_r,
    )
    page.lineTo(card_left, card_top + card_r)
    page.quadTo(card_left, card_top, card_left + card_r, card_top)
    page.closeSubpath()

    card_grad = QLinearGradient(card_left, card_top, card_left + card_w, card_top + card_h)
    card_grad.setColorAt(0.0, QColor("#FFFFFF"))
    card_grad.setColorAt(1.0, QColor("#EAF8F2"))
    painter.fillPath(page, card_grad)

    # Left ledger binding spine (rounded on left edge, crisp straight edge on right)
    spine_w = size * 0.12
    spine = QPainterPath()
    spine.moveTo(card_left + card_r, card_top)
    spine.lineTo(card_left + spine_w, card_top)
    spine.lineTo(card_left + spine_w, card_top + card_h)
    spine.lineTo(card_left + card_r, card_top + card_h)
    spine.quadTo(card_left, card_top + card_h, card_left, card_top + card_h - card_r)
    spine.lineTo(card_left, card_top + card_r)
    spine.quadTo(card_left, card_top, card_left + card_r, card_top)
    spine.closeSubpath()
    painter.fillPath(spine, QColor("#0F7657"))

    # Folded corner accent
    fold_path = QPainterPath()
    fold_path.moveTo(card_left + card_w - fold, card_top)
    fold_path.lineTo(card_left + card_w - fold, card_top + fold)
    fold_path.lineTo(card_left + card_w, card_top + fold)
    fold_path.closeSubpath()
    painter.fillPath(fold_path, QColor("#9CE0C5"))

    # Ledger ruling lines (upper area)
    rule_pen = QPen(QColor("#7BC4A8"))
    rule_pen.setWidthF(max(0.9, size * 0.034))
    rule_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(rule_pen)
    line_x1 = card_left + spine_w + size * 0.065
    painter.drawLine(QLineF(line_x1, size * 0.285, card_left + card_w - size * 0.16, size * 0.285))
    painter.drawLine(QLineF(line_x1, size * 0.365, card_left + card_w - size * 0.11, size * 0.365))

    # Ascending bar trio (mint -> emerald -> gold) in lower half of ledger
    bar_bottom = card_top + card_h - size * 0.075
    bar_w = size * 0.075
    bar_gap = size * 0.042
    bars = [
        (0, size * 0.09, QColor("#6BC7A6")),
        (1, size * 0.145, QColor("#0E7A57")),
        (2, size * 0.205, QColor("#F59E0B")),
    ]
    painter.setPen(Qt.PenStyle.NoPen)
    for idx, bar_h, color in bars:
        bx = line_x1 + idx * (bar_w + bar_gap)
        by = bar_bottom - bar_h
        bar_path = QPainterPath()
        bar_path.addRoundedRect(QRectF(bx, by, bar_w, bar_h), bar_w * 0.32, bar_w * 0.32)
        painter.fillPath(bar_path, color)

    # Crisp growth trend arrow floating cleanly above the bars
    if size >= 20:
        spark_pen = QPen(QColor("#D97706"))
        spark_pen.setWidthF(max(1.0, size * 0.035))
        spark_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        spark_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(spark_pen)
        p1 = QPointF(line_x1 + bar_w * 0.4, bar_bottom - size * 0.145)
        p2 = QPointF(line_x1 + bar_w * 1.5 + bar_gap, bar_bottom - size * 0.22)
        p3 = QPointF(line_x1 + bar_w * 2.5 + bar_gap * 2, bar_bottom - size * 0.305)
        trend = QPainterPath()
        trend.moveTo(p1)
        trend.lineTo(p2)
        trend.lineTo(p3)
        painter.drawPath(trend)
        head = size * 0.048
        painter.drawLine(QLineF(p3.x() - head, p3.y(), p3.x(), p3.y()))
        painter.drawLine(QLineF(p3.x(), p3.y(), p3.x(), p3.y() + head))

    painter.end()
    return pixmap_


def app_icon() -> QIcon:
    result = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        result.addPixmap(logo_pixmap(size))
    return result
