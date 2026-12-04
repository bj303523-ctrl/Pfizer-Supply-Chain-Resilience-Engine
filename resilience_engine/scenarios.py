"""Apply deterministic disruption scenarios before resilience scoring."""

from __future__ import annotations

import pandas as pd


SCENARIOS = {"baseline", "supplier_outage", "port_disruption", "oil_spike", "geopolitical_escalation"}


def apply_scenario(
    scenario: str,
    normalized: pd.DataFrame,
    supplier_dependency: pd.DataFrame,
    route_exposure: pd.DataFrame,
    product_demand: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return scenario-adjusted signal and operating-proxy tables."""

    if scenario not in SCENARIOS:
        allowed = ", ".join(sorted(SCENARIOS))
        raise ValueError(f"Unknown scenario '{scenario}'. Choose one of: {allowed}")

    if scenario == "baseline":
        return normalized, supplier_dependency, route_exposure, product_demand

    adjusted = normalized.copy()
    suppliers = supplier_dependency.copy()
    routes = route_exposure.copy()
    demand = product_demand.copy()

    if scenario == "supplier_outage":
        suppliers.loc[suppliers["supplier_tier"] == "primary", "dependency_share"] *= 1.25
        suppliers.loc[suppliers["supplier_tier"] == "primary", "lead_time_variance_days"] *= 1.50
        adjusted = _raise_category(adjusted, "supplier_dependency", 1.35)

    if scenario == "port_disruption":
        routes["route_criticality"] = (routes["route_criticality"].astype(float) * 1.25).clip(upper=1.0)
        adjusted = _raise_category(adjusted, "logistics", 1.40)
        adjusted = _raise_category(adjusted, "route_exposure", 1.30)

    if scenario == "oil_spike":
        adjusted.loc[adjusted["metric"].isin(["crude_oil", "natural_gas"]), "value"] *= 1.35
        adjusted = _raise_category(adjusted, "market_financial", 1.25)
        adjusted = _raise_category(adjusted, "logistics", 1.15)

    if scenario == "geopolitical_escalation":
        adjusted = _raise_category(adjusted, "geopolitical", 1.50)
        adjusted = _raise_category(adjusted, "route_exposure", 1.15)
        demand["demand_volatility"] = (demand["demand_volatility"].astype(float) * 1.10).clip(upper=1.0)

    return adjusted, suppliers, routes, demand


def _raise_category(frame: pd.DataFrame, category: str, factor: float) -> pd.DataFrame:
    """Increase values and risk bands for all normalized rows in a category."""

    adjusted = frame.copy()
    mask = adjusted["category"].eq(category)
    adjusted["value"] = pd.to_numeric(adjusted["value"], errors="coerce").astype(float)
    adjusted.loc[mask, "value"] = adjusted.loc[mask, "value"] * factor
    adjusted.loc[mask, "risk_level"] = adjusted.loc[mask, "risk_level"].map(_increase_risk_level).fillna(adjusted.loc[mask, "risk_level"])
    return adjusted


def _increase_risk_level(level: str) -> str:
    """Move a risk label up by one level without exceeding critical."""

    order = ["low", "medium", "high", "critical"]
    if level not in order:
        return level
    return order[min(order.index(level) + 1, len(order) - 1)]
