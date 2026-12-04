"""Render the static executive dashboard from pipeline output tables."""

from __future__ import annotations

from html import escape
from pathlib import Path

import pandas as pd


def write_dashboard(
    output_path: Path,
    scenario: str,
    source_status: pd.DataFrame,
    regional_scores: pd.DataFrame,
    site_product_recommendations: pd.DataFrame,
    normalized: pd.DataFrame,
    route_geometry: pd.DataFrame | None = None,
    margin_at_risk: pd.DataFrame | None = None,
) -> None:
    """Write a self-contained HTML dashboard for the selected scenario."""

    top_sites = site_product_recommendations.head(5).copy()
    relevant_regions = _relevant_regional_scores(regional_scores, site_product_recommendations)
    route_view = _route_risk_view(site_product_recommendations, route_geometry)
    impact_view = _mitigation_impact_view(site_product_recommendations)
    signal_mix = _signal_mix_view(normalized)
    margin_view = margin_at_risk if margin_at_risk is not None else pd.DataFrame()
    source_status_display = source_status.rename(
        columns={
            "source_name": "Source",
            "raw_rows": "Raw Rows",
            "normalized_rows": "Normalized Rows",
            "source_labels": "Source Labels",
        }
    )

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Pfizer Supply Chain Resilience Dashboard</title>
  <style>
    body {{ margin: 0; font-family: Arial, sans-serif; color: #1f2933; background: #f5f7fa; }}
    header {{ background: #12355b; color: white; padding: 30px 38px; }}
    main {{ padding: 28px 36px; max-width: 1220px; margin: 0 auto; }}
    h1 {{ margin: 0 0 6px; font-size: 30px; }}
    h2 {{ margin: 30px 0 12px; font-size: 20px; }}
    h3 {{ margin: 0 0 8px; font-size: 16px; }}
    .subtle {{ color: #d7e2ee; margin: 0; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 14px; }}
    .card {{ background: white; border: 1px solid #d9e2ec; border-radius: 8px; padding: 16px; }}
    .metric {{ font-size: 28px; font-weight: 700; }}
    .caption {{ color: #52606d; font-size: 13px; margin: 6px 0 0; }}
    .split {{ display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(320px, .9fr); gap: 16px; align-items: stretch; }}
    .route-grid {{ display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(340px, .85fr); gap: 16px; align-items: stretch; }}
    table {{ width: 100%; border-collapse: collapse; background: white; border: 1px solid #d9e2ec; }}
    th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid #edf2f7; vertical-align: top; }}
    th {{ background: #eef4f8; font-size: 13px; text-transform: uppercase; letter-spacing: .04em; }}
    .bar {{ height: 10px; background: #d9e2ec; border-radius: 999px; overflow: hidden; }}
    .bar span {{ display: block; height: 100%; background: #2f80ed; }}
    .priority-critical {{ color: #b42318; font-weight: 700; }}
    .priority-high {{ color: #b54708; font-weight: 700; }}
    .priority-medium {{ color: #175cd3; font-weight: 700; }}
    .priority-monitor {{ color: #067647; font-weight: 700; }}
    .drivers {{ margin: 0; padding-left: 18px; }}
    .drivers li {{ margin: 0 0 4px; }}
    .map-card {{ background: white; border: 1px solid #d9e2ec; border-radius: 8px; padding: 16px; }}
    .route-context {{ display: grid; gap: 14px; }}
    .route-note {{ background: #f8fafc; border: 1px solid #d9e2ec; border-radius: 8px; padding: 14px; }}
    .route-note ul {{ margin: 8px 0 0; padding-left: 18px; }}
    .route-note li {{ margin-bottom: 6px; }}
    .route-lane {{ border-top: 1px solid #d9e2ec; padding: 12px 0; }}
    .route-lane:first-child {{ border-top: 0; padding-top: 2px; }}
    .lane-title {{ display: flex; justify-content: space-between; gap: 12px; font-weight: 700; }}
    .lane-meta {{ color: #52606d; font-size: 13px; margin-top: 4px; }}
    .lane-action {{ margin: 8px 0 0; }}
    .legend {{ display: flex; flex-wrap: wrap; gap: 12px; color: #52606d; font-size: 13px; margin-top: 8px; }}
    .legend span::before {{ content: ""; display: inline-block; width: 14px; height: 3px; margin-right: 6px; vertical-align: middle; background: #175cd3; }}
    .legend .critical::before {{ background: #b42318; }}
    .legend .high::before {{ background: #b54708; }}
    .legend .medium::before {{ background: #175cd3; }}
    .legend .monitor::before {{ background: #067647; }}
    .impact-row {{ display: grid; grid-template-columns: 170px 1fr 74px; gap: 10px; align-items: center; margin: 10px 0; }}
    .impact-bars {{ display: grid; gap: 4px; }}
    .impact-bars div {{ height: 10px; border-radius: 999px; }}
    .current {{ background: #b42318; }}
    .short {{ background: #2f80ed; }}
    .long {{ background: #067647; }}
    .note {{ background: #fff8e6; border: 1px solid #f6d58f; padding: 12px 14px; border-radius: 8px; color: #513c06; }}
    @media (max-width: 860px) {{ .split, .route-grid {{ grid-template-columns: 1fr; }} }}
  </style>
</head>
<body>
  <header>
    <h1>Pfizer Supply Chain Resilience Dashboard</h1>
    <p class="subtle">Scenario: {escape(_display_label(scenario))} | Public/proxy operating model with live external risk feeds</p>
  </header>
  <main>
    <section class="grid">
      <div class="card"><div class="metric">{len(normalized):,}</div><div>Normalized risk signals</div></div>
      <div class="card"><div class="metric">{len(site_product_recommendations):,}</div><div>Site/product exposure rows</div></div>
      <div class="card"><div class="metric">{len(regional_scores):,}</div><div>Regions scored</div></div>
      <div class="card"><div class="metric">{escape(_display_label(str(site_product_recommendations.iloc[0]["priority"]))) if not site_product_recommendations.empty else "n/a"}</div><div>Highest Current Priority</div></div>
    </section>

    <h2>Executive Recommendation Queue</h2>
    {_recommendations_table(top_sites)}

    <h2>Route Exposure Decision View</h2>
    <section class="route-grid">
      <div class="map-card">
        <h3>Recommended Route Actions</h3>
        {_route_action_table(route_view)}
      </div>
      <div class="route-context">
        <div class="route-note">
          <h3>Executive Interpretation</h3>
          {_route_summary(route_view)}
          <p class="caption">Route intelligence uses public manufacturing-site and port proxies, not Pfizer internal lane-level shipment records.</p>
        </div>
        <div class="route-note">
          <h3>Trade Route Watchlist</h3>
          {_trade_route_watchlist(route_view)}
          <p class="caption">This replaces the map with lane-specific language: origin, port gateway, risk status, and executive action.</p>
        </div>
      </div>
    </section>

    <h2>Mitigation Impact Outlook</h2>
    <section class="map-card">
      <h3>Estimated Exposure Cost Index Before and After Recommended Actions</h3>
      {_impact_chart(impact_view)}
      <p class="caption">The numbers at right show current exposure index to long-term target index. The middle bar is the short-term expected state after tactical mitigation. These are directional planning estimates, not booked cost or margin dollars.</p>
    </section>

    <h2>Margin-at-Risk Estimate</h2>
    <p class="caption">Uses SEC company-level Pfizer financials allocated by site/product risk share. This is a directional planning estimate, not Pfizer internal product margin.</p>
    {_margin_table(margin_view)}

    <h2>Regional Resilience Outlook</h2>
    <p class="caption">Focused on regions connected to the current sterile injectable network and live route signals. Scores are now normalized by signal intensity, so high-volume PortWatch countries are not automatically scored as zero.</p>
    {_regional_table(relevant_regions)}

    <h2>Signal Mix</h2>
    <p class="caption">Signal count is the number of normalized records feeding the model. High/Critical Share shows how much of each signal category is currently elevated.</p>
    {_signal_mix_table(signal_mix)}

    <h2>Source Status</h2>
    {source_status_display.to_html(index=False, escape=True)}
  </main>
</body>
</html>
"""
    output_path.write_text(html, encoding="utf-8")


def _recommendations_table(frame: pd.DataFrame) -> str:
    """Render the executive site/product recommendation queue as HTML."""

    rows = []
    for _, row in frame.iterrows():
        priority_key = str(row["priority"]).lower()
        priority = escape(_display_label(priority_key))
        rows.append(
            "<tr>"
            f"<td class='priority-{escape(priority_key)}'>{priority}</td>"
            f"<td>{escape(str(row['site']))}</td>"
            f"<td>{escape(_display_label(str(row['product_family'])))}</td>"
            f"<td>{escape(str(row['primary_port']))}</td>"
            f"<td>{float(row['site_product_risk_score']):.1f}<div class='bar'><span style='width:{float(row['site_product_risk_score']):.0f}%'></span></div></td>"
            f"<td>{_drivers_list(str(row['top_risk_drivers']))}</td>"
            f"<td>{escape(str(row['recommended_action']))}</td>"
            "</tr>"
        )
    return "<table><thead><tr><th>Priority</th><th>Manufacturing Site</th><th>Product Family</th><th>Primary Port</th><th>Risk Score</th><th>Key Drivers</th><th>Recommended Action</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"


def _regional_table(frame: pd.DataFrame) -> str:
    """Render regional resilience scores and actions as an HTML table."""

    rows = []
    for _, row in frame.iterrows():
        score = float(row["resilience_score"])
        rows.append(
            "<tr>"
            f"<td>{escape(str(row['region']))}</td>"
            f"<td>{_resilience_band(score)}</td>"
            f"<td>{score:.1f}<div class='bar'><span style='width:{score:.0f}%'></span></div></td>"
            f"<td>{float(row['cost_pressure_score']):.1f}</td>"
            f"<td>{float(row['continuity_risk_score']):.1f}</td>"
            f"<td>{escape(str(row['recommended_action']))}</td>"
            "</tr>"
        )
    return "<table><thead><tr><th>Region</th><th>Band</th><th>Resilience Score</th><th>Cost Pressure</th><th>Continuity Risk</th><th>Recommended Action</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"


def _relevant_regional_scores(regional_scores: pd.DataFrame, recommendations: pd.DataFrame) -> pd.DataFrame:
    """Select the regions most relevant to the modeled Pfizer network."""

    if regional_scores.empty:
        return regional_scores
    regions = set(recommendations["region"].dropna().astype(str)) if not recommendations.empty else set()
    regions.update(recommendations["primary_port"].dropna().astype(str) if "primary_port" in recommendations else [])
    focus = regional_scores[regional_scores["region"].astype(str).isin(regions | {"United States", "Netherlands", "Singapore", "Global"})].copy()
    if focus.empty:
        focus = regional_scores.sort_values("resilience_score").head(8).copy()
    return focus.sort_values("resilience_score").head(8)


def _resilience_band(score: float) -> str:
    """Convert a numeric resilience score to a labeled display band."""

    if score < 35:
        return "<span class='priority-critical'>Constrained</span>"
    if score < 55:
        return "<span class='priority-high'>Elevated Risk</span>"
    if score < 75:
        return "<span class='priority-medium'>Manageable</span>"
    return "<span class='priority-monitor'>Resilient</span>"


def _route_risk_view(recommendations: pd.DataFrame, route_geometry: pd.DataFrame | None = None) -> pd.DataFrame:
    """Join route recommendations to optional geometry and assign route status."""

    if recommendations.empty:
        return pd.DataFrame()
    frame = recommendations.copy()
    frame["priority_key"] = frame["priority"].astype(str).str.lower()
    frame["route_status"] = frame["priority_key"].map(
        {
            "critical": "critical",
            "high": "high",
            "medium": "medium",
            "monitor": "monitor",
        }
    ).fillna("monitor")
    if route_geometry is not None and not route_geometry.empty:
        geometry_columns = [
            "site",
            "primary_port",
            "site_latitude",
            "site_longitude",
            "port_latitude",
            "port_longitude",
            "route_distance_km_proxy",
        ]
        available = [column for column in geometry_columns if column in route_geometry.columns]
        if {"site", "primary_port"}.issubset(available):
            frame = frame.merge(route_geometry[available], on=["site", "primary_port"], how="left")
    return frame.sort_values("site_product_risk_score", ascending=False)


def _route_action_table(frame: pd.DataFrame) -> str:
    """Render route-specific recommended actions as an HTML table."""

    rows = []
    for _, row in frame.iterrows():
        status = escape(str(row["route_status"]))
        route_explanation = _route_explanation(row)
        rows.append(
            "<tr>"
            f"<td class='priority-{status}'>{escape(_display_label(status))}</td>"
            f"<td>{escape(str(row['site']))}</td>"
            f"<td>{escape(str(row['primary_port']))}</td>"
            f"<td>{float(row['site_product_risk_score']):.1f}</td>"
            f"<td>{escape(route_explanation)}</td>"
            f"<td>{escape(str(row['recommended_action']))}</td>"
            "</tr>"
        )
    return "<table><thead><tr><th>Status</th><th>Site</th><th>Port</th><th>Risk</th><th>Route Explanation</th><th>Action</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"


def _route_summary(frame: pd.DataFrame) -> str:
    """Render the executive route interpretation summary."""

    if frame.empty:
        return "<p>No route exposure data available.</p>"
    top = frame.iloc[0]
    site = escape(str(top["site"]))
    port = escape(str(top["primary_port"]))
    product = escape(_display_label(str(top["product_family"])))
    status = escape(_display_label(str(top["route_status"])))
    action = escape(str(top["recommended_action"]))
    risk = float(top["site_product_risk_score"])
    route_count = len(frame)
    elevated_count = int(frame["route_status"].isin(["critical", "high"]).sum())
    return (
        "<ul>"
        f"<li><strong>Primary watch lane:</strong> {product} from {site} through {port} is currently marked {status} with a {risk:.1f} exposure score.</li>"
        f"<li><strong>Portfolio readout:</strong> {elevated_count} of {route_count} modeled routes are in Critical or High status.</li>"
        f"<li><strong>Decision posture:</strong> {action}</li>"
        "</ul>"
    )


def _trade_route_watchlist(frame: pd.DataFrame) -> str:
    """Render named trade lanes with severity, score, distance, and action."""

    if frame.empty:
        return "<p>No trade route data available.</p>"
    lanes = []
    for _, row in frame.head(5).iterrows():
        status = str(row["route_status"])
        site = escape(str(row["site"]))
        port = escape(str(row["primary_port"]))
        product = escape(_display_label(str(row["product_family"])))
        risk = float(row["site_product_risk_score"])
        action = escape(str(row["recommended_action"]))
        distance = row.get("route_distance_km_proxy")
        if pd.notna(distance):
            distance_text = f" | Approx. public-proxy distance: {float(distance):,.0f} km"
        else:
            distance_text = ""
        lanes.append(
            "<div class='route-lane'>"
            "<div class='lane-title'>"
            f"<span>{site} to {port}</span>"
            f"<span class='priority-{escape(status)}'>{escape(_display_label(status))}</span>"
            "</div>"
            f"<div class='lane-meta'>{product} | Exposure score: {risk:.1f}{escape(distance_text)}</div>"
            f"<p class='lane-action'><strong>Recommended move:</strong> {action}.</p>"
            "</div>"
        )
    return "".join(lanes)


def _route_explanation(row: pd.Series) -> str:
    """Build one plain-English route explanation for the dashboard table."""

    site = str(row["site"])
    port = str(row["primary_port"])
    product = _display_label(str(row["product_family"]))
    priority = _display_label(str(row["route_status"]))
    return f"{product} flow from {site} through {port}; route is marked {priority} based on site/product exposure and live external risk signals."


def _mitigation_impact_view(recommendations: pd.DataFrame) -> pd.DataFrame:
    """Create current, short-term, and target exposure indices for the chart."""

    if recommendations.empty:
        return pd.DataFrame()
    frame = recommendations.copy()
    frame["current_index"] = frame["site_product_risk_score"].astype(float)
    frame["short_term_index"] = (frame["current_index"] * 0.86).clip(lower=0)
    frame["long_term_index"] = (frame["current_index"] * 0.68).clip(lower=0)
    frame["client_segment"] = frame["treatment_area"].astype(str)
    return frame[["client_segment", "product_family", "current_index", "short_term_index", "long_term_index"]]


def _impact_chart(frame: pd.DataFrame) -> str:
    """Render the mitigation impact outlook as horizontal HTML bars."""

    if frame.empty:
        return "<p>No mitigation impact data available.</p>"
    rows = []
    for _, row in frame.iterrows():
        label = f"{_display_label(str(row['client_segment']))} / {_display_label(str(row['product_family']))}"
        current = float(row["current_index"])
        short = float(row["short_term_index"])
        long = float(row["long_term_index"])
        rows.append(
            "<div class='impact-row'>"
            f"<div>{escape(label)}</div>"
            "<div class='impact-bars'>"
            f"<div class='current' style='width:{current:.0f}%'></div>"
            f"<div class='short' style='width:{short:.0f}%'></div>"
            f"<div class='long' style='width:{long:.0f}%'></div>"
            "</div>"
            f"<div>{current:.0f} → {long:.0f}<br><span class='caption'>Current to Target</span></div>"
            "</div>"
        )
    legend = "<div class='legend'><span class='critical'>Current exposure</span><span class='medium'>Short-term after mitigation</span><span class='monitor'>Long-term target state</span></div>"
    return legend + "".join(rows)


def _margin_table(frame: pd.DataFrame) -> str:
    """Render the top margin-at-risk rows as an HTML table."""

    if frame.empty:
        return "<p>No margin-at-risk estimate available.</p>"
    rows = []
    for _, row in frame.head(5).iterrows():
        rows.append(
            "<tr>"
            f"<td>{escape(str(row['site']))}</td>"
            f"<td>{escape(_display_label(str(row['product_family'])))}</td>"
            f"<td>{_money(float(row['allocated_revenue_proxy']))}</td>"
            f"<td>{_money(float(row['current_margin_proxy']))}</td>"
            f"<td>{_money(float(row['margin_at_risk_short_term']))}</td>"
            f"<td>{_money(float(row['margin_at_risk_long_term_target']))}</td>"
            "</tr>"
        )
    return "<table><thead><tr><th>Site</th><th>Product Family</th><th>Allocated Revenue Proxy</th><th>Current Margin Proxy</th><th>Short-Term Margin at Risk</th><th>Long-Term Target Risk</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"


def _money(value: float) -> str:
    """Format large financial values in compact dollar notation."""

    if abs(value) >= 1_000_000_000:
        return f"${value / 1_000_000_000:.2f}B"
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:.1f}M"
    return f"${value:,.0f}"


def _signal_mix_view(normalized: pd.DataFrame) -> pd.DataFrame:
    """Summarize signal volume and elevated-risk share by category."""

    if normalized.empty:
        return pd.DataFrame()
    frame = normalized.copy()
    frame["is_elevated"] = frame["risk_level"].isin(["high", "critical"])
    summary = (
        frame.groupby("category", as_index=False)
        .agg(
            signal_count=("metric", "count"),
            elevated_signals=("is_elevated", "sum"),
            distinct_metrics=("metric", "nunique"),
        )
        .sort_values("elevated_signals", ascending=False)
    )
    summary["high_critical_share"] = summary["elevated_signals"] / summary["signal_count"]
    summary["category"] = summary["category"].apply(_display_label)
    summary["interpretation"] = summary["high_critical_share"].apply(_signal_interpretation)
    return summary


def _signal_mix_table(frame: pd.DataFrame) -> str:
    """Render the signal mix summary as an HTML table."""

    if frame.empty:
        return "<p>No signal mix data available.</p>"
    rows = []
    for _, row in frame.iterrows():
        share = float(row["high_critical_share"]) * 100
        rows.append(
            "<tr>"
            f"<td>{escape(str(row['category']))}</td>"
            f"<td>{int(row['signal_count']):,}</td>"
            f"<td>{int(row['distinct_metrics']):,}</td>"
            f"<td>{share:.1f}%<div class='bar'><span style='width:{share:.0f}%'></span></div></td>"
            f"<td>{escape(str(row['interpretation']))}</td>"
            "</tr>"
        )
    return "<table><thead><tr><th>Signal Category</th><th>Records</th><th>Metrics</th><th>High/Critical Share</th><th>Interpretation</th></tr></thead><tbody>" + "".join(rows) + "</tbody></table>"


def _signal_interpretation(share: float) -> str:
    """Translate an elevated-signal share into executive-readable language."""

    if share >= 0.50:
        return "Material pressure; include in executive review"
    if share >= 0.20:
        return "Watchlist signal; monitor and validate assumptions"
    if share > 0:
        return "Limited elevated signals"
    return "No elevated signals in current feed"


def _display_label(value: str) -> str:
    """Convert model identifiers into polished dashboard labels."""

    known = {
        "demand_criticality": "Demand Criticality",
        "route_exposure": "Route Exposure",
        "supplier_dependency": "Supplier Dependency",
        "market_financial": "Market / Financial",
        "product_regulatory": "Product / Regulatory",
        "network_site": "Network Site",
        "distribution_channel": "Distribution Channel",
        "macroeconomic": "Macroeconomic",
        "geopolitical": "Geopolitical",
        "logistics": "Logistics",
    }
    normalized = str(value).strip()
    if normalized.lower() in known:
        return known[normalized.lower()]
    words = normalized.replace("_", " ").replace("/", " / ").split()
    minor_words = {"and", "or", "of", "to", "for", "with", "via"}
    formatted = []
    for index, word in enumerate(words):
        lower = word.lower()
        if index > 0 and lower in minor_words:
            formatted.append(lower)
        else:
            formatted.append(lower.capitalize())
    return " ".join(formatted)


def _drivers_list(value: str) -> str:
    """Render a semicolon/comma separated driver string as an HTML list."""

    separators = value.replace(";", ",")
    items = [item.strip() for item in separators.split(",") if item.strip()]
    if not items:
        return ""
    rows = "".join(f"<li>{escape(_display_label(item))}</li>" for item in items)
    return f"<ul class='drivers'>{rows}</ul>"
