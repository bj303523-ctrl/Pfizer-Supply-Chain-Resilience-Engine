"""Fetch and page through PortWatch logistics data, including ArcGIS endpoints."""

from __future__ import annotations

from datetime import date
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import pandas as pd
import requests

from resilience_engine.config import Settings


ARCGIS_PAGE_SIZE = 2000


def fetch_portwatch(settings: Settings, mock: bool = False) -> pd.DataFrame:
    """Return PortWatch rows from the configured URL or deterministic mock data."""

    if mock or not settings.portwatch_url:
        return _mock_portwatch()

    if "FeatureServer" in settings.portwatch_url and "f=json" in settings.portwatch_url:
        return _fetch_arcgis_features(settings)

    try:
        response = requests.get(settings.portwatch_url, timeout=settings.request_timeout)
        response.raise_for_status()
    except requests.RequestException:
        raise RuntimeError("PortWatch request failed; check network access and PORTWATCH_URL.") from None

    if settings.portwatch_url.endswith(".csv"):
        return pd.read_csv(settings.portwatch_url)

    return _frame_from_json_payload(response.json())


def _fetch_arcgis_features(settings: Settings) -> pd.DataFrame:
    """Page through an ArcGIS FeatureServer endpoint up to the configured cap."""

    frames: list[pd.DataFrame] = []
    offset = 0

    while offset < settings.portwatch_max_records:
        remaining = settings.portwatch_max_records - offset
        page_size = min(ARCGIS_PAGE_SIZE, remaining)
        page_url = _with_query_params(
            settings.portwatch_url,
            {"resultOffset": offset, "resultRecordCount": page_size},
        )
        try:
            response = requests.get(page_url, timeout=settings.request_timeout)
            response.raise_for_status()
        except requests.RequestException:
            raise RuntimeError("PortWatch ArcGIS request failed; check network access, PORTWATCH_URL, and PORTWATCH_MAX_RECORDS.") from None
        payload = response.json()
        frame = _frame_from_json_payload(payload)
        if frame.empty:
            break

        frames.append(frame)
        exceeded_limit = bool(payload.get("exceededTransferLimit"))
        if len(frame) < page_size and not exceeded_limit:
            break
        offset += len(frame)

    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _with_query_params(url: str, params: dict[str, object]) -> str:
    """Merge query parameters into a URL while preserving existing parameters."""

    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query.update({key: str(value) for key, value in params.items()})
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def _frame_from_json_payload(payload: object) -> pd.DataFrame:
    """Convert common PortWatch JSON payload shapes into a DataFrame."""

    if isinstance(payload, dict) and "features" in payload:
        features = payload.get("features") or []
        rows = [feature.get("attributes", feature) for feature in features if isinstance(feature, dict)]
        return pd.DataFrame(rows)

    if isinstance(payload, dict) and "data" in payload:
        return pd.DataFrame(payload["data"])

    return pd.DataFrame(payload)


def _mock_portwatch() -> pd.DataFrame:
    """Return deterministic logistics rows for offline testing."""

    today = date.today()
    return pd.DataFrame(
        [
            _portwatch_row(today, "USNYC", "New York/New Jersey", "United States", "USA", "US East Coast", 22, 5, 38, 47, 1200, 180, 1550, 2100, 860, 130, 1100, 1500),
            _portwatch_row(today, "USCHS", "Charleston", "United States", "USA", "US East Coast", 18, 3, 29, 35, 920, 90, 1110, 1420, 700, 85, 930, 1200),
            _portwatch_row(today, "NLRTM", "Rotterdam", "Netherlands", "NLD", "Western Europe", 31, 12, 58, 71, 2100, 640, 2920, 3550, 1880, 540, 2600, 3180),
            _portwatch_row(today, "SGSIN", "Singapore", "Singapore", "SGP", "Southeast Asia", 44, 18, 83, 99, 2600, 880, 3800, 4700, 2420, 760, 3500, 4300),
        ]
    )


def _portwatch_row(
    current_date: date,
    portid: str,
    portname: str,
    country: str,
    iso3: str,
    region: str,
    portcalls_container: int,
    portcalls_tanker: int,
    portcalls_cargo: int,
    portcalls: int,
    import_container: int,
    import_tanker: int,
    import_cargo: int,
    imports: int,
    export_container: int,
    export_tanker: int,
    export_cargo: int,
    exports: int,
) -> dict[str, object]:
    """Build one mock PortWatch row with the columns used by the engine."""

    return {
        "year": current_date.year,
        "month": current_date.month,
        "day": current_date.day,
        "source": "IMF_PORTWATCH_MOCK",
        "portid": portid,
        "portname": portname,
        "country": country,
        "ISO3": iso3,
        "region": region,
        "portcalls_container": portcalls_container,
        "portcalls_tanker": portcalls_tanker,
        "portcalls_cargo": portcalls_cargo,
        "portcalls": portcalls,
        "import_container": import_container,
        "import_tanker": import_tanker,
        "import_cargo": import_cargo,
        "import": imports,
        "export_container": export_container,
        "export_tanker": export_tanker,
        "export_cargo": export_cargo,
        "export": exports,
    }
