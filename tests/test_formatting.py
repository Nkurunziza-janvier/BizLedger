"""Formatting helpers used throughout the interface."""

from __future__ import annotations

from datetime import datetime, timedelta

from app.core.formatting import (
    format_date,
    format_datetime,
    format_time_ago,
    initials,
    truncate,
)
from app.core.money import format_money, parse_money


def test_time_ago_handles_recent_and_older_times():
    now = datetime.now()

    assert format_time_ago(None) == "—"
    assert format_time_ago(now) == "Just now"
    assert format_time_ago(now - timedelta(minutes=5)) == "5 min ago"
    assert format_time_ago(now - timedelta(hours=2)).startswith("Today")
    assert format_time_ago(now - timedelta(days=1)).startswith("Yesterday")
    assert format_time_ago(now - timedelta(days=3)) == (now - timedelta(days=3)).strftime(
        "%a, %d %b"
    )
    assert format_time_ago(now - timedelta(days=40)) == (now - timedelta(days=40)).strftime(
        "%d %b %Y"
    )


def test_date_helpers_and_initials():
    value = datetime(2026, 1, 9, 14, 5)
    assert format_date(value) == "09 Jan 2026"
    assert format_datetime(value) == "09 Jan 2026, 14:05"
    assert initials("Aline Uwase") == "AU"
    assert initials("BizLedger") == "BI"
    assert initials("") == "B"
    assert truncate("abcdefghij", 4) == "abc…"


def test_money_helpers_round_and_parse():
    assert format_money("1234.5", "RWF") == "1,235 RWF"
    assert format_money("1234.5", "USD") == "1,234.50 USD"
    assert format_money("-250", "RWF", signed=True) == "-250 RWF"
    assert parse_money("1,234.50") == parse_money("1234.5")
