"""Score regional and site/product exposure from normalized risk signals."""

from __future__ import annotations

import pandas as pd

from resilience_engine.schema import RISK_ORDER


CATEGORY_WEIGHTS = {
    "macroeconomic": 0.25,
    "market_financial": 0.15,
    "financial_statement": 0.20,
    "logistics": 0.25,
    "geopolitical": 0.20,
    "network_site": 0.25,
    "supplier_dependency": 0.20,
    "product_regulatory": 0.15,
    "route_exposure": 0.25,
    "demand_criticality": 0.25,
    "distribution_channel": 0.15,
    "drug_shortage": 0.25,
}


def build_exposure_scores(normalized: pd.DataFrame) -> pd.DataFrame:
    """Calculate regional cost pressure, continuity risk, and resilience scores."""

    scored = normalized.copy()
    scored["risk_numeric"] = scored["risk_level"].map(RISK_ORDER).fillna(1)
    scored["weight"] = scored["category"].map(CATEGORY_WEIGHTS).fillna(0.10)
    scored["weighted_risk"] = scored["risk_numeric"] * scored["weight"]
    scored["is_cost_signal"] = scored["category"].isin(["macroeconomic", "market_financial", "financial_statement"])
    scored["is_continuity_signal"] = scored["category"].isin(
        [
            "logistics",
            "geopolitical",
            "network_site",
            "supplier_dependency",
            "product_regulatory",
            "route_exposure",
            "demand_criticality",
            "distribution_channel",
            "drug_shortage",
        ]
    )

    by_region = (
        scored.groupby("region", as_index=False)
        .agg(
            weighted_risk=("weighted_risk", "mean"),
            total_weighted_risk=("weighted_risk", "sum"),
            average_risk=("risk_numeric", "mean"),
            signal_count=("metric", "count"),
            continuity_weighted_risk=("weighted_risk", lambda values: values[scored.loc[values.index, "is_continuity_signal"]].sum()),
            continuity_weight=("weight", lambda values: values[scored.loc[values.index, "is_continuity_signal"]].sum()),
        )
        .sort_values("average_risk", ascending=False)
    )

    macro_market = scored[scored["category"].isin(["macroeconomic", "market_financial", "financial_statement"])]
    cost_pressure = float((macro_market["weighted_risk"].sum() / max(macro_market["weight"].sum(), 1)) * 25)

    by_region["cost_pressure_score"] = round(cost_pressure, 2)
    by_region["continuity_risk_score"] = by_region.apply(
        lambda row: round((row["continuity_weighted_risk"] / max(row["continuity_weight"], 1)) * 25, 2),
        axis=1,
    )
    by_region["resilience_score"] = by_region.apply(
        lambda row: round(max(0, 100 - (0.30 * row["cost_pressure_score"] + 0.60 * row["continuity_risk_score"] + row["average_risk"] * 2.5)), 2),
        axis=1,
    )
    by_region["recommended_action"] = by_region.apply(_recommend_action, axis=1)
    return by_region.drop(columns=["continuity_weighted_risk", "continuity_weight"])


def _recommend_action(row: pd.Series) -> str:
    """Choose a regional action based on cost, continuity, and resilience scores."""

    if row["continuity_risk_score"] >= 65 and row["average_risk"] >= 2.5:
        return "Activate dual-source plan and raise safety stock for critical injectables"
    if row["continuity_risk_score"] >= 50:
        return "Increase inventory buffer and qualify alternate logistics route"
    if row["cost_pressure_score"] >= 55:
        return "Review margin exposure and rebalance production to lower-cost sites"
    if row["resilience_score"] >= 75:
        return "Optimize margin while monitoring volatility signals"
    return "Monitor weekly and prepare contingency playbook"


def build_site_product_recommendations(
    normalized: pd.DataFrame,
    network_map: pd.DataFrame,
    supplier_dependency: pd.DataFrame,
    route_exposure: pd.DataFrame,
    product_demand: pd.DataFrame,
) -> pd.DataFrame:
    """Join operating proxies to regional scores and rank site/product actions."""

    region_scores = build_exposure_scores(normalized)[
        ["region", "cost_pressure_score", "continuity_risk_score", "resilience_score"]
    ].rename(columns={"resilience_score": "regional_resilience_score"})

    supplier_scores = (
        supplier_dependency.assign(
            supplier_pressure=lambda frame: frame["dependency_share"].astype(float)
            * frame["lead_time_variance_days"].astype(float)
            * (1 + frame["single_source_risk"].astype(float))
        )
        .groupby(["site_id", "product_family"], as_index=False)
        .agg(
            supplier_pressure=("supplier_pressure", "sum"),
            primary_dependency_share=("dependency_share", "max"),
            max_lead_time_variance_days=("lead_time_variance_days", "max"),
        )
    )

    demand_scores = product_demand.assign(
        demand_pressure=lambda frame: frame["medical_necessity_score"].astype(float) * 0.45
        + frame["shortage_sensitivity"].astype(float) * 0.40
        + frame["demand_volatility"].astype(float) * 0.15
    )[["product_family", "treatment_area", "demand_pressure"]]

    route_scores = route_exposure[["site_id", "product_family", "primary_port", "route_criticality"]]

    recommendations = (
        network_map.merge(supplier_scores, on=["site_id", "product_family"], how="left")
        .merge(route_scores, on=["site_id", "product_family"], how="left", suffixes=("", "_route"))
        .merge(demand_scores, on="product_family", how="left")
        .merge(region_scores, on="region", how="left")
    )

    for column in [
        "supplier_pressure",
        "primary_dependency_share",
        "max_lead_time_variance_days",
        "route_criticality",
        "demand_pressure",
        "cost_pressure_score",
        "continuity_risk_score",
    ]:
        recommendations[column] = pd.to_numeric(recommendations[column], errors="coerce").fillna(0)

    recommendations["site_product_risk_score"] = recommendations.apply(_site_product_risk_score, axis=1)
    recommendations["priority"] = recommendations["site_product_risk_score"].apply(_priority)
    recommendations["top_risk_drivers"] = recommendations.apply(_top_risk_drivers, axis=1)
    recommendations["top_signal_entities"] = recommendations.apply(lambda row: _top_signal_entities(normalized, row), axis=1)
    recommendations["recommended_action"] = recommendations.apply(_site_product_action, axis=1)
    recommendations["priority"] = recommendations["priority"].apply(_display_label)
    recommendations["product_family"] = recommendations["product_family"].apply(_display_label)
    recommendations["treatment_area"] = recommendations["treatment_area"].apply(_display_label)
    recommendations["top_risk_drivers"] = recommendations["top_risk_drivers"].apply(
        lambda value: "; ".join(_display_label(item.strip()) for item in value.split(","))
    )
    recommendations["explanation"] = recommendations.apply(_explanation, axis=1)

    columns = [
        "priority",
        "site",
        "region",
        "product_family",
        "treatment_area",
        "primary_port",
        "site_product_risk_score",
        "cost_pressure_score",
        "continuity_risk_score",
        "supplier_pressure",
        "route_criticality",
        "demand_pressure",
        "top_risk_drivers",
        "top_signal_entities",
        "explanation",
        "recommended_action",
    ]
    return recommendations[columns].sort_values("site_product_risk_score", ascending=False)


def _site_product_risk_score(row: pd.Series) -> float:
    """Calculate the bounded 0-100 risk score for one site/product row."""

    score = (
        row["site_criticality"] * 15
        + row["supplier_pressure"] * 1.5
        + row["route_criticality"] * 12
        + row["demand_pressure"] * 15
        + row["continuity_risk_score"] * 0.20
        + row["cost_pressure_score"] * 0.08
    )
    return round(min(100, max(0, score)), 2)


def _priority(score: float) -> str:
    """Map a numeric site/product risk score to a priority band."""

    if score >= 80:
        return "critical"
    if score >= 65:
        return "high"
    if score >= 50:
        return "medium"
    return "monitor"


def _display_label(value: str) -> str:
    """Convert snake-case or lowercase labels into business-readable text."""

    words = str(value).replace("_", " ").split()
    minor_words = {"and", "or", "of", "to", "for", "with", "via"}
    formatted = []
    for index, word in enumerate(words):
        lower = word.lower()
        if index > 0 and lower in minor_words:
            formatted.append(lower)
        else:
            formatted.append(lower.capitalize())
    return " ".join(formatted)


def _top_risk_drivers(row: pd.Series) -> str:
    """Identify the top modeled contributors to a site/product recommendation."""

    drivers = {
        "site criticality": row["site_criticality"] * 22,
        "supplier dependency": row["supplier_pressure"] * 4,
        "route exposure": row["route_criticality"] * 18,
        "demand criticality": row["demand_pressure"] * 22,
        "regional continuity": row["continuity_risk_score"] * 0.25,
        "cost pressure": row["cost_pressure_score"] * 0.10,
    }
    top = sorted(drivers, key=drivers.get, reverse=True)[:3]
    return ", ".join(top)


def _site_product_action(row: pd.Series) -> str:
    """Select an explainable mitigation action for one site/product row."""

    if row["priority"] == "critical":
        return "Dual-source critical inputs, raise safety stock, and qualify alternate route"
    if row["route_criticality"] >= 0.85 and row["continuity_risk_score"] >= 60:
        return "Pre-qualify alternate port lane and reserve expedited logistics capacity"
    if row["demand_pressure"] >= 0.85:
        return "Protect allocation for medically critical product family and monitor shortage signals"
    if row["supplier_pressure"] >= 8 and row["route_criticality"] >= 0.80:
        return "Reduce supplier concentration and validate route-specific contingency inventory"
    if row["supplier_pressure"] >= 8:
        return "Reduce supplier concentration and validate secondary supplier readiness"
    if row["route_criticality"] >= 0.80:
        return "Pre-qualify alternate port lane and monitor route disruption weekly"
    if row["demand_pressure"] >= 0.80:
        return "Protect allocation for medically critical product family"
    return "Monitor exposure and refresh contingency assumptions monthly"


def _top_signal_entities(normalized: pd.DataFrame, row: pd.Series) -> str:
    """Return the strongest source entities relevant to a recommendation row."""

    candidate_regions = {row["region"], row.get("route_region"), "United States", "Global"}
    candidates = normalized[normalized["region"].isin([region for region in candidate_regions if pd.notna(region)])].copy()
    if candidates.empty:
        return "No matching source rows"

    candidates["risk_numeric"] = candidates["risk_level"].map(RISK_ORDER).fillna(1)
    candidates["weight"] = candidates["category"].map(CATEGORY_WEIGHTS).fillna(0.10)
    candidates["weighted_risk"] = candidates["risk_numeric"] * candidates["weight"]
    top = candidates.sort_values("weighted_risk", ascending=False).head(3)
    return "; ".join(
        f"{record['source']}:{record['category']}:{record['metric']}:{record['entity']}"
        for record in top.to_dict("records")
    )


def _explanation(row: pd.Series) -> str:
    """Build the plain-English explanation shown in outputs and dashboard."""

    return (
        f"{row['site']} / {row['product_family']} is {row['priority']} priority because the strongest drivers are "
        f"{row['top_risk_drivers']}. Recommended action: {row['recommended_action']}."
    )
