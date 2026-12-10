"""Lightweight, dependency-free charts painted with QPainter.

Using custom widgets keeps BizLedger fully offline and avoids adding a charting
dependency.  Both charts are theme-aware and accept real service data.
"""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QBrush,
)
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from app.core.money import format_money
from app.services.dto import CategorySlice, TrendPoint
from app.ui.theme import Palette


def _compact(value: Decimal | int | float) -> str:
    number = float(value or 0)
    absolute = abs(number)
    if absolute >= 1_000_000:
        return f"{number / 1_000_000:,.1f}M"
    if absolute >= 1_000:
        return f"{number / 1_000:,.0f}k"
    return f"{number:,.0f}"


class LineChart(QWidget):
    """Seven-day sales trend with hover tooltips."""

    def __init__(
        self,
        palette: Palette,
        *,
        currency: str = "RWF",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._currency = currency
        self._points: list[TrendPoint] = []
        self._hover = -1
        self.setMinimumHeight(245)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette
        self.update()

    def set_currency(self, currency: str) -> None:
        self._currency = currency
        self.update()

    def set_points(self, points: list[TrendPoint]) -> None:
        self._points = list(points)
        self._hover = -1
        self.update()

    def _chart_rect(self) -> QRectF:
        return QRectF(54, 16, max(10.0, self.width() - 70), max(10.0, self.height() - 52))

    def _positions(self) -> list[QPointF]:
        if not self._points:
            return []
        rect = self._chart_rect()
        maximum = max((float(point.value) for point in self._points), default=0.0)
        maximum = maximum if maximum > 0 else 1.0
        count = len(self._points)
        step = rect.width() / max(1, count - 1)
        return [
            QPointF(
                rect.left() + step * index,
                rect.bottom() - (float(point.value) / maximum) * rect.height(),
            )
            for index, point in enumerate(self._points)
        ]

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self._chart_rect()
        colors = self._palette
        grid_pen = QPen(QColor(colors.chart_grid))
        grid_pen.setWidthF(1.0)
        label_font = QFont(self.font())
        label_font.setPointSizeF(max(7.5, self.font().pointSizeF() - 2))
        painter.setFont(label_font)

        maximum = max((float(point.value) for point in self._points), default=0.0)
        maximum = maximum if maximum > 0 else 1.0
        for step in range(5):
            ratio = step / 4
            y = rect.bottom() - rect.height() * ratio
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            painter.setPen(QColor(colors.faint))
            text = _compact(Decimal(str(maximum * ratio)))
            painter.drawText(
                QRectF(0, y - 9, rect.left() - 8, 18),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                text,
            )

        if not self._points:
            painter.setPen(QColor(colors.muted))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, "No sales recorded yet")
            painter.end()
            return

        positions = self._positions()
        path = QPainterPath()
        path.moveTo(positions[0])
        for index in range(1, len(positions)):
            previous = positions[index - 1]
            current = positions[index]
            control = (previous.x() + current.x()) / 2
            path.cubicTo(
                QPointF(control, previous.y()),
                QPointF(control, current.y()),
                current,
            )

        area = QPainterPath(path)
        area.lineTo(positions[-1].x(), rect.bottom())
        area.lineTo(positions[0].x(), rect.bottom())
        area.closeSubpath()
        gradient = QLinearGradient(0, rect.top(), 0, rect.bottom())
        top_color = QColor(colors.primary)
        top_color.setAlpha(70)
        bottom_color = QColor(colors.primary)
        bottom_color.setAlpha(0)
        gradient.setColorAt(0, top_color)
        gradient.setColorAt(1, bottom_color)
        painter.fillPath(area, QBrush(gradient))

        pen = QPen(QColor(colors.primary))
        pen.setWidthF(2.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPath(path)

        label_font = QFont(self.font())
        label_font.setPointSizeF(max(7.5, self.font().pointSizeF() - 2))
        painter.setFont(label_font)
        for index, (point, position) in enumerate(zip(self._points, positions)):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(colors.surface))
            radius = 5.0 if index == self._hover else 4.0
            painter.drawEllipse(position, radius, radius)
            painter.setBrush(QColor(colors.primary))
            painter.drawEllipse(position, radius - 2.0, radius - 2.0)
            painter.setPen(QColor(colors.faint))
            painter.drawText(
                QRectF(
                    position.x() - 26,
                    rect.bottom() + 8,
                    52,
                    20,
                ),
                Qt.AlignmentFlag.AlignCenter,
                point.label,
            )
        if 0 <= self._hover < len(self._points):
            point = self._points[self._hover]
            painter.setPen(QPen(QColor(colors.primary), 1, Qt.PenStyle.DashLine))
            painter.drawLine(
                QPointF(positions[self._hover].x(), rect.top()),
                QPointF(positions[self._hover].x(), rect.bottom()),
            )
            painter.setPen(QColor(colors.text))
        painter.end()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        positions = self._positions()
        if not positions:
            self._hover = -1
            return
        x = event.position().x()
        nearest = min(range(len(positions)), key=lambda index: abs(positions[index].x() - x))
        if abs(positions[nearest].x() - x) <= 28:
            if nearest != self._hover:
                self._hover = nearest
                self.update()
            point = self._points[nearest]
            QToolTip.showText(
                event.globalPosition().toPoint(),
                f"{point.day.strftime('%A, %d %b')}\n"
                f"{format_money(point.value, self._currency)}",
                self,
            )
        elif self._hover != -1:
            self._hover = -1
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = -1
        self.update()
        super().leaveEvent(event)


class DonutChart(QWidget):
    """Expense category mix with an inline legend."""

    def __init__(
        self,
        palette: Palette,
        *,
        currency: str = "RWF",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._palette = palette
        self._currency = currency
        self._slices: list[CategorySlice] = []
        self.setMinimumHeight(245)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette
        self.update()

    def set_currency(self, currency: str) -> None:
        self._currency = currency
        self.update()

    def set_slices(self, slices: list[CategorySlice]) -> None:
        slices = [item for item in slices if item.value > 0]
        slices.sort(key=lambda item: item.value, reverse=True)
        if len(slices) > 5:
            head = slices[:5]
            other = sum((item.value for item in slices[5:]), Decimal("0"))
            head.append(CategorySlice(label="Other", value=other))
            slices = head
        self._slices = slices
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        colors = self._palette
        total = sum((item.value for item in self._slices), Decimal("0"))
        diameter = max(120.0, min(self.height() - 34, self.width() * 0.46))
        ring = QRectF(10, (self.height() - diameter) / 2, diameter, diameter)
        thickness = diameter * 0.17

        if not self._slices or total <= 0:
            pen = QPen(QColor(colors.border))
            pen.setWidthF(thickness)
            painter.setPen(pen)
            painter.drawArc(ring.adjusted(thickness / 2, thickness / 2, -thickness / 2, -thickness / 2), 0, 360 * 16)
            painter.setPen(QColor(colors.muted))
            painter.drawText(ring, Qt.AlignmentFlag.AlignCenter, "No expenses\nyet")
            painter.end()
            return

        start = 90 * 16
        for index, item in enumerate(self._slices):
            span = -int(round(float(item.value / total) * 360 * 16))
            color = QColor(colors.chart_colors[index % len(colors.chart_colors)])
            pen = QPen(color)
            pen.setWidthF(thickness)
            pen.setCapStyle(Qt.PenCapStyle.FlatCap)
            painter.setPen(pen)
            painter.drawArc(
                ring.adjusted(thickness / 2, thickness / 2, -thickness / 2, -thickness / 2),
                start,
                span,
            )
            start += span

        inner_font = QFont(self.font())
        inner_font.setPointSizeF(max(13.0, self.font().pointSizeF() + 3))
        inner_font.setBold(True)
        painter.setFont(inner_font)
        painter.setPen(QColor(colors.text))
        painter.drawText(
            ring.adjusted(thickness, thickness * 1.5, -thickness, -thickness * 0.9),
            Qt.AlignmentFlag.AlignCenter,
            format_money(total, self._currency),
        )
        caption = QFont(self.font())
        caption.setPointSizeF(max(7.5, self.font().pointSizeF() - 2))
        painter.setFont(caption)
        painter.setPen(QColor(colors.muted))
        painter.drawText(
            ring.adjusted(thickness, thickness * 2.4, -thickness, -thickness * 2.0),
            Qt.AlignmentFlag.AlignCenter,
            "this month",
        )

        legend_x = ring.right() + 24
        legend_width = max(0.0, self.width() - legend_x - 6)
        row_height = 31.0
        top = max(10.0, (self.height() - row_height * len(self._slices)) / 2)
        for index, item in enumerate(self._slices):
            y = top + index * row_height
            color = QColor(colors.chart_colors[index % len(colors.chart_colors)])
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(legend_x, y + 6, 10, 10), 3, 3)

            name_font = QFont(self.font())
            name_font.setPointSizeF(max(8.0, self.font().pointSizeF() - 1))
            painter.setFont(name_font)
            painter.setPen(QColor(colors.text))
            metrics = QFontMetrics(name_font)
            label = metrics.elidedText(item.label, Qt.TextElideMode.ElideRight, int(legend_width - 8))
            painter.drawText(
                QRectF(legend_x + 17, y, legend_width - 17, 14),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                label,
            )
            detail_font = QFont(self.font())
            detail_font.setPointSizeF(max(7.5, self.font().pointSizeF() - 2))
            painter.setFont(detail_font)
            painter.setPen(QColor(colors.muted))
            percent = (item.value / total * 100) if total else 0
            painter.drawText(
                QRectF(legend_x + 17, y + 14, legend_width - 17, 14),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"{format_money(item.value, self._currency, include_code=False)}  ·  {percent:.0f}%",
            )
        painter.end()
