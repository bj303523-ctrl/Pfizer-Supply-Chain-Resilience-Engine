"""Fetch Pfizer equity and commodity market proxy data from EODHD."""

from __future__ import annotations

from datetime import date

import pandas as pd
import requests

from resilience_engine.config import Settings


DEFAULT_SYMBOLS = {
    "PFE.US": "pfizer_equity",
    "CL.F": "crude_oil",
    "NG.F": "natural_gas",
}


def fetch_eodhd(settings: Settings, mock: bool = False) -> pd.DataFrame:
    """Return EODHD daily price history for configured symbols."""

    if mock or not settings.eodhd_api_key:
        return _mock_eodhd()

    symbols = _configured_symbols(settings.eodhd_symbols)
    frames: list[pd.DataFrame] = []
    for symbol, metric in symbols.items():
        try:
            response = requests.get(
                f"https://eodhistoricaldata.com/api/eod/{symbol}",
                params={"api_token": settings.eodhd_api_key, "fmt": "json", "period": "d"},
                timeout=settings.request_timeout,
            )
            response.raise_for_status()
        except requests.RequestException:
            raise RuntimeError(f"EODHD request failed for symbol {symbol}; check network access and EODHD_API_KEY.") from None
        frame = pd.DataFrame(response.json())
        if frame.empty or "close" not in frame.columns:
            continue
        frame["metric"] = metric
        frame["source"] = "EODHD"
        frames.append(frame[["date", "metric", "close", "source"]].rename(columns={"close": "value"}))

    return pd.concat(frames, ignore_index=True) if frames else _mock_eodhd()


def _configured_symbols(value: str | None) -> dict[str, str]:
    """Parse optional `SYMBOL:metric` configuration into a symbol map."""

    if not value:
        return DEFAULT_SYMBOLS
    symbols: dict[str, str] = {}
    for item in value.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" in item:
            symbol, metric = item.split(":", 1)
            symbols[symbol.strip()] = metric.strip()
        else:
            symbols[item] = item.lower().replace(".", "_")
    return symbols or DEFAULT_SYMBOLS


def _mock_eodhd() -> pd.DataFrame:
    """Return deterministic market rows for offline testing."""

    today = date.today().isoformat()
    return pd.DataFrame(
        [
            {"date": today, "metric": "pfizer_equity", "value": 27.1, "source": "EODHD_MOCK"},
            {"date": today, "metric": "crude_oil", "value": 82.4, "source": "EODHD_MOCK"},
            {"date": today, "metric": "natural_gas", "value": 3.1, "source": "EODHD_MOCK"},
        ]
    )
