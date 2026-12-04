"""Estimate directional margin-at-risk from SEC financials and risk scores."""

from __future__ import annotations

import pandas as pd


def build_margin_at_risk(
    sec_financials: pd.DataFrame,
    site_product_recommendations: pd.DataFrame,
) -> pd.DataFrame:
    """Allocate SEC company-level margin proxy across site/product risk rows."""

    latest = _latest_financial_snapshot(sec_financials)
    revenue = latest.get("revenue", 0.0)
    cost_of_revenue = latest.get("cost_of_revenue", 0.0)
    gross_profit = latest.get("gross_profit", revenue - cost_of_revenue)
    gross_margin = gross_profit / revenue if revenue else 0.0

    recommendations = site_product_recommendations.copy()
    if recommendations.empty:
        return pd.DataFrame()

    risk_weight = recommendations["site_product_risk_score"].astype(float)
    allocation_weight = risk_weight / risk_weight.sum() if risk_weight.sum() else risk_weight * 0
    recommendations["allocated_revenue_proxy"] = allocation_weight * revenue
    recommendations["current_margin_proxy"] = recommendations["allocated_revenue_proxy"] * gross_margin
    recommendations["margin_at_risk_short_term"] = recommendations["current_margin_proxy"] * (recommendations["site_product_risk_score"].astype(float) / 100) * 0.18
    recommendations["margin_at_risk_long_term_target"] = recommendations["margin_at_risk_short_term"] * 0.55
    recommendations["financial_basis"] = "SEC company-level revenue/gross margin allocated by site-product risk share"
    return recommendations[
        [
            "site",
            "product_family",
            "priority",
            "site_product_risk_score",
            "allocated_revenue_proxy",
            "current_margin_proxy",
            "margin_at_risk_short_term",
            "margin_at_risk_long_term_target",
            "financial_basis",
        ]
    ]


def _latest_financial_snapshot(sec_financials: pd.DataFrame) -> dict[str, float]:
    """Extract the latest numeric value for each SEC financial metric."""

    if sec_financials.empty:
        return {}
    frame = sec_financials.copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    latest_rows = frame.sort_values("date").groupby("metric", as_index=False).tail(1)
    return {str(row["metric"]): float(row["value"]) for row in latest_rows.to_dict("records") if pd.notna(row["value"])}
