"""Load project paths and runtime configuration from environment variables."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
OUT_DIR = DATA_DIR / "out"


@dataclass(frozen=True)
class Settings:
    """Runtime settings used by connectors and pipeline orchestration."""

    fred_api_key: str | None
    acled_email: str | None
    acled_api_key: str | None
    acled_password: str | None
    acled_token_url: str | None
    acled_client_id: str | None
    acled_client_secret: str | None
    acled_access_token: str | None
    acled_events_url: str | None
    acled_start_date: str | None
    acled_lookback_days: int
    eodhd_api_key: str | None
    eodhd_symbols: str | None
    sec_user_agent: str | None
    portwatch_url: str | None
    portwatch_max_records: int = 5000
    request_timeout: int = 30


def load_settings() -> Settings:
    """Load `.env` values and return a typed settings object for the pipeline."""

    load_dotenv(PROJECT_ROOT / ".env", override=True)
    return Settings(
        fred_api_key=_env("FRED_API_KEY"),
        acled_email=_env("ACLED_EMAIL"),
        acled_api_key=_env("ACLED_API_KEY"),
        acled_password=_env("ACLED_PASSWORD"),
        acled_token_url=_env("ACLED_TOKEN_URL"),
        acled_client_id=_env("ACLED_CLIENT_ID"),
        acled_client_secret=_env("ACLED_CLIENT_SECRET"),
        acled_access_token=_env("ACLED_ACCESS_TOKEN"),
        acled_events_url=_env("ACLED_EVENTS_URL"),
        acled_start_date=_env("ACLED_START_DATE"),
        acled_lookback_days=int(os.getenv("ACLED_LOOKBACK_DAYS", "365")),
        eodhd_api_key=_env("EODHD_API_KEY"),
        eodhd_symbols=_env("EODHD_SYMBOLS"),
        sec_user_agent=_env("SEC_USER_AGENT"),
        portwatch_url=_env("PORTWATCH_URL"),
        portwatch_max_records=int(os.getenv("PORTWATCH_MAX_RECORDS", "5000")),
    )


def _env(name: str) -> str | None:
    """Return a stripped environment variable value, normalizing URLs when needed."""

    value = os.getenv(name)
    if value is None:
        return None
    value = value.strip()
    if name.endswith("_URL"):
        value = _clean_url(value)
    return value or None


def _clean_url(value: str) -> str:
    """Extract a usable URL from plain text or pasted Markdown link syntax."""

    markdown_match = re.search(r"\((https?://[^)]+)\)", value)
    if markdown_match:
        return markdown_match.group(1).strip()

    bracket_match = re.search(r"https?://[^\]\s)]+", value)
    if bracket_match:
        return bracket_match.group(0).strip()

    return value.strip()
