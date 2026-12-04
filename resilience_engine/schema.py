"""Shared schema constants and risk-threshold helpers for normalized signals."""

from __future__ import annotations

CANONICAL_COLUMNS = [
    "date",
    "region",
    "category",
    "metric",
    "value",
    "risk_level",
    "source",
    "entity",
]


RISK_ORDER = {
    "low": 1,
    "medium": 2,
    "high": 3,
    "critical": 4,
}


def risk_level(value: float, low: float, medium: float, high: float) -> str:
    """Convert a numeric value into the engine's four-level risk taxonomy."""

    if value >= high:
        return "critical"
    if value >= medium:
        return "high"
    if value >= low:
        return "medium"
    return "low"
