"""Fetch ACLED geopolitical events using bearer, temporary-token, or legacy auth."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pandas as pd
import requests

from resilience_engine.config import Settings


DEFAULT_ACLED_EVENTS_URL = "https://api.acleddata.com/acled/read"


def fetch_acled(settings: Settings, mock: bool = False) -> pd.DataFrame:
    """Return ACLED event rows using the first configured authentication pattern."""

    if mock:
        return _mock_acled()

    params = _event_params(settings)
    events_url = settings.acled_events_url or DEFAULT_ACLED_EVENTS_URL

    if settings.acled_access_token:
        return _fetch_with_bearer_token(settings, events_url, settings.acled_access_token, params)

    if settings.acled_token_url and settings.acled_email and settings.acled_password:
        token = _request_temporary_token(settings)
        return _fetch_with_bearer_token(settings, events_url, token, params)

    if settings.acled_email and settings.acled_api_key:
        return _fetch_with_legacy_key(settings, events_url, params)

    return _mock_acled()


def _event_params(settings: Settings) -> dict[str, object]:
    """Build the ACLED event query window and row limit."""

    start_date = settings.acled_start_date or (date.today() - timedelta(days=settings.acled_lookback_days)).isoformat()
    return {
        "event_date": start_date,
        "event_date_where": ">=",
        "limit": 5000,
    }


def _fetch_with_bearer_token(settings: Settings, url: str, token: str, params: dict[str, object]) -> pd.DataFrame:
    """Fetch ACLED events with an Authorization bearer token."""

    try:
        response = requests.get(
            url,
            params=params,
            headers={"Authorization": f"Bearer {token}"},
            timeout=settings.request_timeout,
        )
        response.raise_for_status()
    except requests.RequestException:
        raise RuntimeError("ACLED event request failed; check network access and ACLED token settings.") from None
    return _events_frame(response.json())


def _request_temporary_token(settings: Settings) -> str:
    """Request a temporary ACLED token without exposing credentials in output."""

    payload = _token_payloads(settings)[0]
    try:
        response = requests.post(settings.acled_token_url, data=payload, timeout=settings.request_timeout)
        if response.status_code in {400, 401, 403, 404, 405, 415}:
            for fallback_payload, mode in _fallback_token_payloads(settings):
                if mode == "json":
                    response = requests.post(settings.acled_token_url, json=fallback_payload, timeout=settings.request_timeout)
                else:
                    response = requests.post(settings.acled_token_url, data=fallback_payload, timeout=settings.request_timeout)
                if response.ok:
                    break
        response.raise_for_status()
    except requests.RequestException:
        raise RuntimeError("ACLED token request failed; check network access, ACLED_TOKEN_URL, ACLED_EMAIL, and ACLED_PASSWORD.") from None
    token = _extract_token(response.json())
    if not token:
        raise ValueError("ACLED token response did not include access_token, token, key, or api_key.")
    return token


def _token_payloads(settings: Settings) -> list[dict[str, str]]:
    """Build the primary token request payload for ACLED password auth."""

    base = {
        "username": settings.acled_email or "",
        "password": settings.acled_password or "",
        "grant_type": "password",
    }
    if settings.acled_client_id:
        base["client_id"] = settings.acled_client_id
    if settings.acled_client_secret:
        base["client_secret"] = settings.acled_client_secret
    return [base]


def _fallback_token_payloads(settings: Settings) -> list[tuple[dict[str, str], str]]:
    """Return alternate ACLED token payload shapes for account variations."""

    client_fields = {}
    if settings.acled_client_id:
        client_fields["client_id"] = settings.acled_client_id
    if settings.acled_client_secret:
        client_fields["client_secret"] = settings.acled_client_secret
    return [
        ({"email": settings.acled_email or "", "password": settings.acled_password or "", "grant_type": "password", **client_fields}, "data"),
        ({"username": settings.acled_email or "", "password": settings.acled_password or "", "grant_type": "password", **client_fields}, "json"),
        ({"email": settings.acled_email or "", "password": settings.acled_password or "", **client_fields}, "json"),
        ({"email": settings.acled_email or "", "password": settings.acled_password or "", **client_fields}, "data"),
    ]


def _fetch_with_legacy_key(settings: Settings, url: str, params: dict[str, object]) -> pd.DataFrame:
    """Fetch ACLED events using the legacy email and API-key query pattern."""

    try:
        response = requests.get(
            url,
            params={**params, "email": settings.acled_email, "key": settings.acled_api_key},
            timeout=settings.request_timeout,
        )
        response.raise_for_status()
    except requests.RequestException:
        raise RuntimeError("ACLED event request failed; check network access, ACLED_EMAIL, and ACLED_API_KEY.") from None
    return _events_frame(response.json())


def _events_frame(payload: Any) -> pd.DataFrame:
    """Convert ACLED response JSON variants into a flat DataFrame."""

    if isinstance(payload, dict):
        data = payload.get("data") or payload.get("events") or payload.get("results") or payload.get("features") or []
        if isinstance(data, list):
            rows = []
            for item in data:
                if isinstance(item, dict) and "attributes" in item:
                    rows.append(item["attributes"])
                else:
                    rows.append(item)
            return pd.DataFrame(rows)
    return pd.DataFrame(payload)


def _extract_token(payload: Any) -> str | None:
    """Find a token-like value in common ACLED token response structures."""

    if not isinstance(payload, dict):
        return None
    for key in ("access_token", "token", "key", "api_key"):
        value = payload.get(key)
        if value:
            return str(value)
    nested = payload.get("data")
    if isinstance(nested, dict):
        return _extract_token(nested)
    return None


def _mock_acled() -> pd.DataFrame:
    """Return deterministic geopolitical rows for offline testing."""

    today = date.today().isoformat()
    return pd.DataFrame(
        [
            {"event_date": today, "country": "United States", "region": "US East Coast", "event_type": "Protests", "fatalities": 0, "events": 5, "source": "ACLED_MOCK"},
            {"event_date": today, "country": "Belgium", "region": "Western Europe", "event_type": "Protests", "fatalities": 0, "events": 2, "source": "ACLED_MOCK"},
            {"event_date": today, "country": "Singapore", "region": "Southeast Asia", "event_type": "Strategic developments", "fatalities": 0, "events": 1, "source": "ACLED_MOCK"},
            {"event_date": today, "country": "Middle East Route Proxy", "region": "Middle East", "event_type": "Battles", "fatalities": 18, "events": 9, "source": "ACLED_MOCK"},
        ]
    )
