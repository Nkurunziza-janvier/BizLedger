"""Human-friendly dates, phone numbers and text helpers."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta


def start_of_day(value: date | datetime | None = None) -> datetime:
    value = value or datetime.now()
    if isinstance(value, datetime):
        value = value.date()
    return datetime.combine(value, time.min)


def end_of_day(value: date | datetime | None = None) -> datetime:
    return start_of_day(value) + timedelta(days=1)


def format_date(value: date | datetime | None, *, fallback: str = "—") -> str:
    if value is None:
        return fallback
    return value.strftime("%d %b %Y")


def format_datetime(value: date | datetime | None, *, fallback: str = "—") -> str:
    if value is None:
        return fallback
    return value.strftime("%d %b %Y, %H:%M")


def format_time_ago(value: datetime | None, *, fallback: str = "—") -> str:
    if value is None:
        return fallback
    now = datetime.now()
    diff = now - value
    seconds = int(diff.total_seconds())
    if seconds < 60:
        return "Just now"
    if seconds < 3600:
        minutes = seconds // 60
        return f"{minutes} min ago"
    if value.date() == now.date():
        return f"Today, {value.strftime('%H:%M')}"
    if value.date() == (now - timedelta(days=1)).date():
        return f"Yesterday, {value.strftime('%H:%M')}"
    if seconds < 7 * 86400:
        return value.strftime("%a, %d %b")
    return value.strftime("%d %b %Y")


def initials(name: str) -> str:
    parts = [part for part in (name or "").strip().split() if part]
    if not parts:
        return "B"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def truncate(text: str, length: int = 40) -> str:
    clean = (text or "").strip().replace("\n", " ")
    if len(clean) <= length:
        return clean
    return clean[: max(1, length - 1)].rstrip() + "…"


def friendly_error_message(exc: Exception) -> str:
    message = str(exc).strip()
    if not message:
        return "Something went wrong. Please try again."
    return message[0].upper() + message[1:]


def date_range_label(start: date, end: date) -> str:
    if start == end:
        return format_date(start)
    return f"{format_date(start)} – {format_date(end)}"
