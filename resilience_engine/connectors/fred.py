"""Fetch macroeconomic indicators from FRED or deterministic mock data."""

from __future__ import annotations

from datetime import date

import pandas as pd
import requests

from resilience_engine.config import Settings


FRED_SERIES = {
    "CPIAUCSL": "consumer_price_index",
    "PCU325412325412": "pharma_preparation_ppi",
    "FEDFUNDS": "interest_rate",
    "CIU2010000000000I": "labor_cost_index",
}


def fetch_fred(settings: Settings, mock: bool = False) -> pd.DataFrame:
    """Return FRED observations for the configured macroeconomic series."""

    if mock or not settings.fred_api_key:
        return _mock_fred()

    frames: list[pd.DataFrame] = []
    for series_id, metric in FRED_SERIES.items():
        try:
            response = requests.get(
                "https://api.stlouisfed.org/fred/series/observations",
                params={
                    "series_id": series_id,
                    "api_key": settings.fred_api_key,
                    "file_type": "json",
                    "observation_start": "2024-01-01",
                },
                timeout=settings.request_timeout,
            )
            response.raise_for_status()
        except requests.RequestException as exc:
            raise RuntimeError(f"FRED request failed for series {series_id}; check network access and FRED_API_KEY.") from None
        frame = pd.DataFrame(response.json().get("observations", []))
        if frame.empty:
            continue
        frame["metric"] = metric
        frame["source"] = "FRED"
        frames.append(frame[["date", "metric", "value", "source"]])

    return pd.concat(frames, ignore_index=True) if frames else _mock_fred()


def _mock_fred() -> pd.DataFrame:
    """Return deterministic macroeconomic rows for offline testing."""

    today = date.today().replace(day=1).isoformat()
    return pd.DataFrame(
        [
            {"date": today, "metric": "consumer_price_index", "value": 313.2, "source": "FRED_MOCK"},
            {"date": today, "metric": "pharma_preparation_ppi", "value": 258.4, "source": "FRED_MOCK"},
            {"date": today, "metric": "interest_rate", "value": 5.25, "source": "FRED_MOCK"},
            {"date": today, "metric": "labor_cost_index", "value": 164.7, "source": "FRED_MOCK"},
        ]
    )
