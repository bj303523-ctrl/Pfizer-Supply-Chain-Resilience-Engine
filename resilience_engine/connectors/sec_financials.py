"""Fetch public Pfizer financial statement facts from SEC EDGAR."""

from __future__ import annotations

from datetime import date

import pandas as pd
import requests

from resilience_engine.config import Settings


PFIZER_CIK = "0000078003"
SEC_COMPANYFACTS_URL = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{PFIZER_CIK}.json"
DEFAULT_SEC_USER_AGENT = "PfizerSupplyChainResilienceEngine student-contact@example.com"


US_GAAP_TAGS = {
    "Revenues": "revenue",
    "RevenueFromContractWithCustomerExcludingAssessedTax": "revenue",
    "CostOfRevenue": "cost_of_revenue",
    "CostOfGoodsAndServicesSold": "cost_of_revenue",
    "GrossProfit": "gross_profit",
    "InventoryNet": "inventory",
    "OperatingIncomeLoss": "operating_income",
}


def fetch_pfizer_financials(settings: Settings, mock: bool = False) -> pd.DataFrame:
    """Return recent Pfizer SEC Companyfacts rows for selected US GAAP metrics."""

    if mock:
        return _mock_financials()

    headers = {"User-Agent": settings.sec_user_agent or DEFAULT_SEC_USER_AGENT}
    try:
        response = requests.get(SEC_COMPANYFACTS_URL, headers=headers, timeout=settings.request_timeout)
        response.raise_for_status()
    except requests.RequestException:
        raise RuntimeError("SEC Companyfacts request failed; check network access and SEC_USER_AGENT.") from None
    facts = response.json().get("facts", {}).get("us-gaap", {})

    rows = []
    for tag, metric in US_GAAP_TAGS.items():
        units = facts.get(tag, {}).get("units", {})
        for item in units.get("USD", []):
            if item.get("form") not in {"10-K", "10-Q"}:
                continue
            rows.append(
                {
                    "date": item.get("end"),
                    "fiscal_year": item.get("fy"),
                    "fiscal_period": item.get("fp"),
                    "form": item.get("form"),
                    "metric": metric,
                    "value": item.get("val"),
                    "source": "SEC_COMPANYFACTS",
                    "entity": "Pfizer Inc.",
                }
            )

    frame = pd.DataFrame(rows)
    if frame.empty:
        return _mock_financials()

    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame = frame.dropna(subset=["date", "value"]).sort_values(["metric", "date"])
    latest = frame.groupby(["metric", "fiscal_year", "fiscal_period"], as_index=False).tail(1)
    return latest.sort_values("date").tail(80).reset_index(drop=True)


def _mock_financials() -> pd.DataFrame:
    """Return deterministic Pfizer financial rows for offline testing."""

    today = date.today().isoformat()
    return pd.DataFrame(
        [
            {"date": today, "fiscal_year": 2025, "fiscal_period": "FY", "form": "10-K", "metric": "revenue", "value": 63600000000, "source": "SEC_COMPANYFACTS_MOCK", "entity": "Pfizer Inc."},
            {"date": today, "fiscal_year": 2025, "fiscal_period": "FY", "form": "10-K", "metric": "cost_of_revenue", "value": 20400000000, "source": "SEC_COMPANYFACTS_MOCK", "entity": "Pfizer Inc."},
            {"date": today, "fiscal_year": 2025, "fiscal_period": "FY", "form": "10-K", "metric": "gross_profit", "value": 43200000000, "source": "SEC_COMPANYFACTS_MOCK", "entity": "Pfizer Inc."},
            {"date": today, "fiscal_year": 2025, "fiscal_period": "FY", "form": "10-K", "metric": "inventory", "value": 9800000000, "source": "SEC_COMPANYFACTS_MOCK", "entity": "Pfizer Inc."},
        ]
    )
