"""Normalize each source-specific payload into the canonical signal schema."""

from __future__ import annotations

import pandas as pd

from resilience_engine.schema import CANONICAL_COLUMNS, risk_level
from resilience_engine.transform.portwatch_views import build_pfizer_portwatch_signal_view


def normalize_fred(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize FRED macroeconomic observations into canonical signal rows."""

    normalized = frame.copy()
    normalized["date"] = pd.to_datetime(normalized["date"], errors="coerce").dt.date.astype(str)
    normalized["region"] = "United States"
    normalized["category"] = "macroeconomic"
    normalized["value"] = pd.to_numeric(normalized["value"], errors="coerce")
    normalized["risk_level"] = normalized.apply(lambda row: _macro_risk(row["metric"], row["value"]), axis=1)
    normalized["entity"] = normalized["metric"]
    return normalized[CANONICAL_COLUMNS]


def normalize_portwatch(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize PortWatch logistics metrics into canonical signal rows."""

    signal_view = build_pfizer_portwatch_signal_view(frame)
    if signal_view.empty:
        return pd.DataFrame(columns=CANONICAL_COLUMNS)

    id_columns = [column for column in ["date", "country", "ISO3", "portid", "portname", "source"] if column in signal_view.columns]
    metric_columns = [
        "port_activity_index",
        "inbound_supply_flow",
        "outbound_supply_flow",
        "container_dependency_index",
        "energy_route_dependency_index",
    ]
    available_metrics = [column for column in metric_columns if column in signal_view.columns]

    normalized = signal_view.melt(
        id_vars=id_columns,
        value_vars=available_metrics,
        var_name="metric",
        value_name="value",
    )
    normalized["date"] = pd.to_datetime(normalized["date"], errors="coerce").dt.date.astype(str)
    normalized["region"] = normalized.get("country", normalized.get("ISO3", "Unknown"))
    normalized["category"] = "logistics"
    normalized["value"] = pd.to_numeric(normalized["value"], errors="coerce")
    normalized["risk_level"] = normalized.apply(lambda row: _portwatch_risk(row["metric"], row["value"]), axis=1)
    if "source" not in normalized.columns:
        normalized["source"] = "IMF_PORTWATCH"
    normalized["entity"] = normalized.apply(_portwatch_entity, axis=1)
    return normalized[CANONICAL_COLUMNS]


def normalize_acled(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize ACLED event data into geopolitical risk signal rows."""

    normalized = frame.copy()
    if normalized.empty:
        return pd.DataFrame(columns=CANONICAL_COLUMNS)

    if "event_date" in normalized.columns:
        normalized["date"] = normalized["event_date"]
    elif "date" not in normalized.columns:
        print(f"Warning: ACLED data missing date fields; columns: {list(normalized.columns)}")
        return pd.DataFrame(columns=CANONICAL_COLUMNS)

    if "region" not in normalized.columns:
        normalized["region"] = normalized.get("country", "Unknown")

    normalized["date"] = pd.to_datetime(normalized["date"], errors="coerce").dt.date.astype(str)
    normalized["category"] = "geopolitical"
    normalized["metric"] = "conflict_event_intensity"
    events = normalized["events"] if "events" in normalized.columns else pd.Series(1, index=normalized.index)
    fatalities = normalized["fatalities"] if "fatalities" in normalized.columns else pd.Series(0, index=normalized.index)
    normalized["events"] = pd.to_numeric(events, errors="coerce").fillna(1)
    normalized["fatalities"] = pd.to_numeric(fatalities, errors="coerce").fillna(0)
    normalized["value"] = normalized["events"] + normalized["fatalities"] * 0.5
    normalized["risk_level"] = normalized["value"].apply(lambda value: risk_level(float(value), 3, 8, 18))
    if "source" in normalized.columns and normalized["source"].astype(str).eq("ACLED_MOCK").all():
        normalized["source"] = "ACLED_MOCK"
    else:
        normalized["source"] = "ACLED"
    normalized["entity"] = normalized.get("country", normalized["region"])
    return normalized[CANONICAL_COLUMNS]


def normalize_eodhd(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize EODHD equity and commodity prices into market signal rows."""

    normalized = frame.copy()
    normalized["date"] = pd.to_datetime(normalized["date"], errors="coerce").dt.date.astype(str)
    normalized["region"] = "Global"
    normalized["category"] = "market_financial"
    normalized["value"] = pd.to_numeric(normalized["value"], errors="coerce")
    normalized["risk_level"] = normalized.apply(lambda row: _market_risk(row["metric"], row["value"]), axis=1)
    normalized["entity"] = normalized["metric"]
    return normalized[CANONICAL_COLUMNS]


def normalize_sec_financials(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize SEC Companyfacts financial metrics into global risk signals."""

    normalized = frame.copy()
    normalized["date"] = pd.to_datetime(normalized["date"], errors="coerce").dt.date.astype(str)
    normalized["region"] = "Global"
    normalized["category"] = "financial_statement"
    normalized["value"] = pd.to_numeric(normalized["value"], errors="coerce")
    normalized["risk_level"] = normalized.apply(lambda row: _financial_statement_risk(row["metric"], row["value"]), axis=1)
    normalized["source"] = normalized.get("source", "SEC_COMPANYFACTS")
    normalized["entity"] = normalized.get("entity", "Pfizer Inc.")
    return normalized[CANONICAL_COLUMNS]


def normalize_orange_book(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize FDA Orange Book product rows into product/regulatory signals."""

    normalized = frame.copy()
    normalized["date"] = pd.to_datetime(normalized["date"], errors="coerce").dt.date.astype(str)
    normalized["region"] = "United States"
    normalized["category"] = "product_regulatory"
    normalized["metric"] = "medical_necessity"
    normalized["value"] = normalized["medical_necessity"].map({"medium": 2, "high": 3, "critical": 4}).fillna(1)
    normalized["risk_level"] = normalized["medical_necessity"]
    if "source" not in normalized.columns:
        normalized["source"] = "FDA_ORANGE_BOOK_PROXY"
    normalized["entity"] = normalized["product"]
    return normalized[CANONICAL_COLUMNS]


def normalize_network_sites(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize Pfizer public/proxy site criticality into network-site signals."""

    normalized = frame.copy()
    normalized["category"] = "network_site"
    normalized["metric"] = "site_criticality"
    normalized["value"] = pd.to_numeric(normalized["site_criticality"], errors="coerce")
    normalized["risk_level"] = normalized["value"].apply(lambda value: risk_level(float(value), 0.70, 0.85, 0.93))
    normalized["source"] = "PFIZER_PUBLIC_PROXY"
    normalized["entity"] = normalized["site"]
    return normalized[CANONICAL_COLUMNS]


def normalize_supplier_dependency(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize synthetic supplier dependency into weighted lead-time signals."""

    normalized = frame.copy()
    normalized["category"] = "supplier_dependency"
    normalized["metric"] = "weighted_lead_time_variance"
    normalized["value"] = pd.to_numeric(normalized["dependency_share"], errors="coerce") * pd.to_numeric(
        normalized["lead_time_variance_days"], errors="coerce"
    )
    normalized["risk_level"] = normalized["value"].apply(lambda value: risk_level(float(value), 2, 5, 8))
    normalized["source"] = "SYNTHETIC_SUPPLIER_MAP"
    normalized["entity"] = normalized["site"] + " " + normalized["supplier_tier"]
    return normalized[CANONICAL_COLUMNS]


def normalize_route_exposure(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize public/proxy route exposure into route-criticality signals."""

    normalized = frame.copy()
    normalized["category"] = "route_exposure"
    normalized["metric"] = "route_criticality"
    normalized["value"] = pd.to_numeric(normalized["route_criticality"], errors="coerce")
    normalized["risk_level"] = normalized["value"].apply(lambda value: risk_level(float(value), 0.60, 0.75, 0.90))
    normalized["source"] = "PFIZER_ROUTE_PROXY"
    normalized["entity"] = normalized["site"] + " via " + normalized["primary_port"]
    return normalized[CANONICAL_COLUMNS]


def normalize_product_demand_criticality(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize demand criticality assumptions into product shortage pressure."""

    normalized = frame.copy()
    normalized["category"] = "demand_criticality"
    normalized["metric"] = "product_shortage_pressure"
    normalized["value"] = (
        pd.to_numeric(normalized["medical_necessity_score"], errors="coerce") * 0.45
        + pd.to_numeric(normalized["shortage_sensitivity"], errors="coerce") * 0.40
        + pd.to_numeric(normalized["demand_volatility"], errors="coerce") * 0.15
    )
    normalized["risk_level"] = normalized["value"].apply(lambda value: risk_level(float(value), 0.65, 0.80, 0.92))
    normalized["source"] = "PUBLIC_DEMAND_PROXY"
    normalized["entity"] = normalized["product_family"]
    return normalized[CANONICAL_COLUMNS]


def normalize_distribution_channel(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize distribution channel assumptions into service-pressure signals."""

    normalized = frame.copy()
    normalized["category"] = "distribution_channel"
    normalized["metric"] = "channel_service_pressure"
    normalized["value"] = (
        pd.to_numeric(normalized["dependency_share"], errors="coerce")
        * pd.to_numeric(normalized["service_level_sensitivity"], errors="coerce")
        * pd.to_numeric(normalized["demand_variability"], errors="coerce")
    )
    normalized["risk_level"] = normalized["value"].apply(lambda value: risk_level(float(value), 0.20, 0.35, 0.50))
    normalized["source"] = "PFIZER_CHANNEL_PROXY"
    normalized["entity"] = normalized["channel"]
    return normalized[CANONICAL_COLUMNS]


def normalize_fda_shortages(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize FDA shortage watchlist rows into shortage pressure signals."""

    normalized = frame.copy()
    normalized["date"] = pd.to_datetime(normalized["date"], errors="coerce").dt.date.astype(str)
    normalized["region"] = "United States"
    normalized["category"] = "drug_shortage"
    normalized["metric"] = "shortage_watchlist_pressure"
    normalized["value"] = pd.to_numeric(normalized["medical_necessity_score"], errors="coerce").fillna(0.75)
    normalized["risk_level"] = normalized["value"].apply(lambda value: risk_level(float(value), 0.70, 0.85, 0.95))
    normalized["source"] = normalized.get("source", "FDA_DRUG_SHORTAGES_WATCHLIST")
    normalized["entity"] = normalized["drug_name"]
    return normalized[CANONICAL_COLUMNS]


def combine_normalized(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """Concatenate normalized frames and drop rows missing required signal fields."""

    combined = pd.concat(frames, ignore_index=True)
    combined["date"] = pd.to_datetime(combined["date"], errors="coerce").dt.date.astype(str)
    return combined.dropna(subset=["date", "region", "category", "metric", "value"])


def _macro_risk(metric: str, value: float) -> str:
    """Map macroeconomic metrics to risk levels using metric-specific thresholds."""

    thresholds = {
        "interest_rate": (3.0, 5.0, 7.0),
        "pharma_preparation_ppi": (240.0, 260.0, 285.0),
        "consumer_price_index": (300.0, 320.0, 350.0),
        "labor_cost_index": (150.0, 170.0, 190.0),
    }
    return risk_level(float(value), *thresholds.get(metric, (50.0, 75.0, 90.0)))


def _market_risk(metric: str, value: float) -> str:
    """Map equity and commodity metrics to market/financial risk levels."""

    thresholds = {
        "pfizer_equity": (20.0, 15.0, 10.0),
        "crude_oil": (75.0, 95.0, 120.0),
        "natural_gas": (4.0, 6.0, 9.0),
    }
    if metric == "pfizer_equity":
        if value <= thresholds[metric][2]:
            return "critical"
        if value <= thresholds[metric][1]:
            return "high"
        if value <= thresholds[metric][0]:
            return "medium"
        return "low"
    return risk_level(float(value), *thresholds.get(metric, (50.0, 75.0, 90.0)))


def _financial_statement_risk(metric: str, value: float) -> str:
    """Map SEC financial metrics to directional financial-statement risk levels."""

    thresholds = {
        "cost_of_revenue": (15_000_000_000, 22_000_000_000, 30_000_000_000),
        "inventory": (8_000_000_000, 11_000_000_000, 15_000_000_000),
        "operating_income": (-1_000_000_000, -3_000_000_000, -6_000_000_000),
    }
    if metric == "operating_income":
        if value <= thresholds[metric][2]:
            return "critical"
        if value <= thresholds[metric][1]:
            return "high"
        if value <= thresholds[metric][0]:
            return "medium"
        return "low"
    if metric in {"revenue", "gross_profit"}:
        return "low"
    return risk_level(float(value), *thresholds.get(metric, (50.0, 75.0, 90.0)))


def _portwatch_risk(metric: str, value: float) -> str:
    """Map derived PortWatch metrics to logistics risk levels."""

    thresholds = {
        "port_activity_index": (35.0, 65.0, 95.0),
        "inbound_supply_flow": (1500.0, 3000.0, 4500.0),
        "outbound_supply_flow": (1200.0, 2600.0, 4000.0),
        "container_dependency_index": (900.0, 1800.0, 3000.0),
        "energy_route_dependency_index": (400.0, 900.0, 1500.0),
    }
    return risk_level(float(value), *thresholds.get(metric, (50.0, 75.0, 90.0)))


def _portwatch_entity(row: pd.Series) -> str:
    """Build a readable port entity label from PortWatch row metadata."""

    port = row.get("portname") or row.get("portid") or "Unknown port"
    country = row.get("country") or row.get("ISO3") or "Unknown country"
    return f"{port} ({country})"
