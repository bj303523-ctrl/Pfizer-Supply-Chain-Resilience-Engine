"""Load the local FDA drug-shortage watchlist seed used by the model."""

from __future__ import annotations

from datetime import date

import pandas as pd

from resilience_engine.config import DATA_DIR


WATCHLIST_PATH = DATA_DIR / "reference" / "fda_drug_shortages_watchlist.csv"


def fetch_fda_shortages(mock: bool = False) -> pd.DataFrame:
    """Return shortage watchlist rows from disk or a deterministic fallback."""

    if WATCHLIST_PATH.exists():
        frame = pd.read_csv(WATCHLIST_PATH, dtype=str)
    else:
        frame = _fallback_shortages()
    frame["source"] = "FDA_DRUG_SHORTAGES_WATCHLIST"
    return frame


def _fallback_shortages() -> pd.DataFrame:
    """Return a minimal shortage proxy when the local watchlist file is absent."""

    today = date.today().isoformat()
    return pd.DataFrame(
        [
            {
                "date": today,
                "drug_name": "sterile injectable shortage proxy",
                "therapeutic_area": "multi-therapy",
                "dosage_form": "injectable",
                "shortage_status": "watchlist",
                "shortage_reason": "sterile injectable shortage sensitivity proxy",
                "medical_necessity_score": 0.85,
                "source_note": "Fallback shortage watchlist proxy",
            }
        ]
    )
