"""Format-neutral report data shared by screen, PDF and Excel export."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from app.core.money import format_money


@dataclass(frozen=True, slots=True)
class ReportColumn:
    key: str
    label: str
    kind: str = "text"  # text | money | number | date | status
    align: str = "left"  # left | right | center


@dataclass(frozen=True, slots=True)
class SummaryItem:
    label: str
    value: Any
    kind: str = "money"
    tone: str = "neutral"  # neutral | positive | warning | danger


@dataclass(frozen=True, slots=True)
class ReportResult:
    key: str
    title: str
    subtitle: str
    period_label: str
    columns: list[ReportColumn]
    rows: list[dict[str, Any]]
    summary: list[SummaryItem]
    currency: str = "RWF"
    start_date: date | None = None
    end_date: date | None = None
    generated_at: datetime = field(default_factory=datetime.now)
    notes: list[str] = field(default_factory=list)

    def display_value(self, row: dict[str, Any], column: ReportColumn) -> str:
        value = row.get(column.key)
        if value is None or value == "":
            return "—"
        if column.kind == "money":
            return format_money(value, self.currency)
        if column.kind == "number":
            return f"{int(value):,}"
        if column.kind == "date":
            if isinstance(value, (date, datetime)):
                return value.strftime("%d %b %Y")
        if column.kind == "status":
            return str(value).replace("_", " ").title()
        return str(value)

    def summary_display(self, item: SummaryItem) -> str:
        if item.kind == "money":
            return format_money(item.value, self.currency)
        if item.kind == "number":
            return f"{int(item.value):,}"
        if item.kind == "percent":
            return f"{item.value}%"
        return str(item.value)
