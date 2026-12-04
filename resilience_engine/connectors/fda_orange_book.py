"""Parse FDA Orange Book files into Pfizer-relevant product/regulatory rows."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from pathlib import Path
import sqlite3
from zipfile import ZipFile

import pandas as pd
import requests

from resilience_engine.config import DATA_DIR, PROJECT_ROOT


FDA_ORANGE_BOOK_ZIP_URL = "https://www.fda.gov/media/76860/download"
PFIZER_APPLICANT_KEYWORDS = ("PFIZER", "HOSPIRA", "PHARMACIA", "WYETH")
STERILE_ROUTE_KEYWORDS = ("INJECT", "INTRAVENOUS", "IV", "PARENTERAL", "INFUSION")
JOIN_KEYS = ["Appl_Type", "Appl_No", "Product_No"]
SQLITE_PATH = DATA_DIR / "cache" / "orange_book.sqlite"


def fetch_orange_book_products(mock: bool = False, timeout: int = 30) -> pd.DataFrame:
    """Return relevant Orange Book product rows using cache, local files, or download."""

    if mock:
        return _mock_orange_book_products()

    cached = _read_cache()
    if not cached.empty:
        return _filter_relevant_products(cached)

    try:
        products, patents, exclusivities = _load_orange_book_files(timeout)
        cleaned = _clean_and_join(products, patents, exclusivities)
        _write_cache(cleaned)
        return _filter_relevant_products(cleaned)
    except Exception:
        return _mock_orange_book_products()


def _load_orange_book_files(timeout: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load products, patent, and exclusivity tables from local files or FDA ZIP."""

    local_dir = _find_local_orange_book_dir()
    if local_dir:
        return (
            _read_tilde_file(local_dir / "products.txt"),
            _read_tilde_file(local_dir / "patent.txt"),
            _read_tilde_file(local_dir / "exclusivity.txt"),
        )

    response = requests.get(FDA_ORANGE_BOOK_ZIP_URL, timeout=timeout)
    response.raise_for_status()
    with ZipFile(BytesIO(response.content)) as archive:
        return (
            _read_tilde_member(archive, "products.txt"),
            _read_tilde_member(archive, "patent.txt"),
            _read_tilde_member(archive, "exclusivity.txt"),
        )


def _find_local_orange_book_dir() -> Path | None:
    """Find the newest extracted `EOBZIP_*` folder with required FDA text files."""

    for candidate in sorted(PROJECT_ROOT.glob("EOBZIP_*"), reverse=True):
        if candidate.is_dir() and all((candidate / name).exists() for name in ["products.txt", "patent.txt", "exclusivity.txt"]):
            return candidate
    return None


def _read_tilde_member(archive: ZipFile, suffix: str) -> pd.DataFrame:
    """Read a tilde-delimited member from an FDA Orange Book ZIP archive."""

    member = _find_member(archive, suffix)
    with archive.open(member) as handle:
        return pd.read_csv(handle, sep="~", dtype=str, encoding="latin-1").fillna("")


def _read_tilde_file(path: Path) -> pd.DataFrame:
    """Read a local FDA tilde-delimited text file with legacy-safe encodings."""

    for encoding in ("latin-1", "cp1252", "utf-8"):
        try:
            return pd.read_csv(path, sep="~", dtype=str, encoding=encoding).fillna("")
        except UnicodeDecodeError:
            continue
    return pd.read_csv(path, sep="~", dtype=str, encoding="latin-1").fillna("")


def _clean_and_join(products: pd.DataFrame, patents: pd.DataFrame, exclusivities: pd.DataFrame) -> pd.DataFrame:
    """Clean FDA keys, join product/patent/exclusivity data, and add model fields."""

    for frame in (products, patents, exclusivities):
        for key in JOIN_KEYS:
            if key in frame.columns:
                frame[key] = frame[key].astype(str).str.strip()

    patent_summary = _patent_summary(patents)
    exclusivity_summary = _exclusivity_summary(exclusivities)
    joined = products.merge(patent_summary, on=JOIN_KEYS, how="left").merge(exclusivity_summary, on=JOIN_KEYS, how="left")

    joined["source"] = "FDA_ORANGE_BOOK"
    joined["date"] = date.today().isoformat()
    joined["medical_necessity"] = joined.apply(_medical_necessity_proxy, axis=1)
    joined["product"] = _product_label(joined)
    joined["approval_type"] = joined.get("Appl_Type", "")
    joined["te_code"] = joined.get("TE_Code", "")
    joined["patent_count"] = pd.to_numeric(joined.get("patent_count", 0), errors="coerce").fillna(0).astype(int)
    joined["exclusivity_count"] = pd.to_numeric(joined.get("exclusivity_count", 0), errors="coerce").fillna(0).astype(int)
    return joined


def _patent_summary(patents: pd.DataFrame) -> pd.DataFrame:
    """Aggregate patent counts and patent metadata by Orange Book join keys."""

    if patents.empty:
        return pd.DataFrame(columns=JOIN_KEYS + ["patent_count", "latest_patent_expiration", "patent_use_codes"])
    return patents.groupby(JOIN_KEYS, as_index=False).agg(
        patent_count=("Patent_No", "nunique"),
        latest_patent_expiration=("Patent_Expire_Date_Text", "max"),
        patent_use_codes=("Patent_Use_Code", lambda values: ", ".join(sorted({value for value in values if value}))),
    )


def _exclusivity_summary(exclusivities: pd.DataFrame) -> pd.DataFrame:
    """Aggregate exclusivity counts and codes by Orange Book join keys."""

    if exclusivities.empty:
        return pd.DataFrame(columns=JOIN_KEYS + ["exclusivity_count", "latest_exclusivity_date", "exclusivity_codes"])
    return exclusivities.groupby(JOIN_KEYS, as_index=False).agg(
        exclusivity_count=("Exclusivity_Code", "nunique"),
        latest_exclusivity_date=("Exclusivity_Date", "max"),
        exclusivity_codes=("Exclusivity_Code", lambda values: ", ".join(sorted({value for value in values if value}))),
    )


def _filter_relevant_products(products: pd.DataFrame) -> pd.DataFrame:
    """Keep Pfizer-related or sterile-route rows, with a bounded fallback sample."""

    applicant_col = _first_existing(products, ["Applicant", "Applicant_Full_Name", "applicant", "applicant_full_name"])
    route_col = _first_existing(products, ["DF;Route", "Route", "route", "dosage_form_route"])
    if applicant_col:
        applicant_mask = products[applicant_col].fillna("").str.upper().str.contains("|".join(PFIZER_APPLICANT_KEYWORDS), regex=True)
    else:
        applicant_mask = pd.Series(False, index=products.index)
    if route_col:
        route_mask = products[route_col].fillna("").str.upper().str.contains("|".join(STERILE_ROUTE_KEYWORDS), regex=True)
    else:
        route_mask = pd.Series(False, index=products.index)

    relevant = products[applicant_mask | route_mask].copy()
    if relevant.empty:
        relevant = products.head(250).copy()
    return relevant.head(500).reset_index(drop=True)


def _read_cache() -> pd.DataFrame:
    """Read cached cleaned Orange Book rows from SQLite when available."""

    if not SQLITE_PATH.exists():
        return pd.DataFrame()
    with sqlite3.connect(SQLITE_PATH) as connection:
        return pd.read_sql_query("select * from orange_book_products", connection)


def _write_cache(products: pd.DataFrame) -> None:
    """Write cleaned Orange Book rows to SQLite for faster dashboard refreshes."""

    SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
    sqlite_safe = products.copy()
    sqlite_safe.columns = _sqlite_safe_columns(sqlite_safe.columns)
    with sqlite3.connect(SQLITE_PATH) as connection:
        sqlite_safe.to_sql("orange_book_products", connection, if_exists="replace", index=False)


def _sqlite_safe_columns(columns: pd.Index) -> list[str]:
    """Return unique SQLite-safe column names while preserving readability."""

    seen: set[str] = set()
    safe_columns = []
    for column in columns:
        candidate = str(column)
        key = candidate.lower()
        if key in seen:
            suffix = 2
            while f"{key}_{suffix}" in seen:
                suffix += 1
            candidate = f"{candidate}_{suffix}"
            key = candidate.lower()
        seen.add(key)
        safe_columns.append(candidate)
    return safe_columns


def _find_member(archive: ZipFile, suffix: str) -> str:
    """Find a ZIP member whose name ends with the requested file suffix."""

    for name in archive.namelist():
        if name.lower().endswith(suffix):
            return name
    raise FileNotFoundError(f"Could not find {suffix} in FDA Orange Book ZIP")


def _first_existing(frame: pd.DataFrame, candidates: list[str]) -> str | None:
    """Return the first candidate column present in a DataFrame."""

    for candidate in candidates:
        if candidate in frame.columns:
            return candidate
    return None


def _product_label(frame: pd.DataFrame) -> pd.Series:
    """Build a lowercase product label from the best available product column."""

    product_col = _first_existing(frame, ["Ingredient", "ingredient", "active_ingredient", "Trade_Name", "trade_name"])
    if product_col:
        return frame[product_col].fillna("FDA Orange Book product").astype(str).str.lower()
    return pd.Series(["FDA Orange Book product"] * len(frame), index=frame.index)


def _medical_necessity_proxy(row: pd.Series) -> str:
    """Assign a public-data medical-necessity proxy from product text keywords."""

    text = " ".join(str(value).upper() for value in row.values if pd.notna(value))
    if any(keyword in text for keyword in ("ONCOLOGY", "ANTIBIOTIC", "EPINEPHRINE", "NOREPINEPHRINE", "INSULIN")):
        return "critical"
    if any(keyword in text for keyword in ("INJECT", "INTRAVENOUS", "IV", "INFUSION")):
        return "high"
    return "medium"


def _mock_orange_book_products() -> pd.DataFrame:
    """Return deterministic Orange Book-style rows for offline testing."""

    today = date.today().isoformat()
    return pd.DataFrame(
        [
            {"date": today, "product": "sterile injectable anti-infective proxy", "approval_type": "NDA", "medical_necessity": "critical", "te_code": "AP", "source": "FDA_ORANGE_BOOK_PROXY"},
            {"date": today, "product": "sterile injectable oncology proxy", "approval_type": "NDA", "medical_necessity": "critical", "te_code": "AP", "source": "FDA_ORANGE_BOOK_PROXY"},
            {"date": today, "product": "sterile injectable analgesic proxy", "approval_type": "ANDA", "medical_necessity": "high", "te_code": "AP", "source": "FDA_ORANGE_BOOK_PROXY"},
            {"date": today, "product": "sterile injectable electrolyte proxy", "approval_type": "ANDA", "medical_necessity": "medium", "te_code": "AP", "source": "FDA_ORANGE_BOOK_PROXY"},
        ]
    )
