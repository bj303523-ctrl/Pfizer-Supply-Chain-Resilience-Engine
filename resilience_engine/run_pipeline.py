"""Orchestrate the full ETL, scoring, output, and dashboard generation flow."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from html import escape
from pathlib import Path

import pandas as pd

from resilience_engine.advisor.exposure import build_exposure_scores, build_site_product_recommendations
from resilience_engine.advisor.margin import build_margin_at_risk
from resilience_engine.config import OUT_DIR, load_settings
from resilience_engine.dashboard import write_dashboard
from resilience_engine.scenarios import SCENARIOS, apply_scenario
from resilience_engine.connectors.acled import fetch_acled
from resilience_engine.connectors.eodhd import fetch_eodhd
from resilience_engine.connectors.fda_shortages import fetch_fda_shortages
from resilience_engine.connectors.fred import fetch_fred
from resilience_engine.connectors.orange_book import fetch_orange_book
from resilience_engine.connectors.public_locations import build_route_geometry
from resilience_engine.connectors.pfizer_proxy import (
    build_distribution_channel_proxy,
    build_pfizer_network_map,
    build_product_demand_criticality_proxy,
    build_route_exposure_proxy,
    build_supplier_dependency_proxy,
)
from resilience_engine.connectors.portwatch import fetch_portwatch
from resilience_engine.connectors.sec_financials import fetch_pfizer_financials
from resilience_engine.transform.normalize import (
    combine_normalized,
    normalize_acled,
    normalize_eodhd,
    normalize_sec_financials,
    normalize_fred,
    normalize_network_sites,
    normalize_orange_book,
    normalize_portwatch,
    normalize_distribution_channel,
    normalize_fda_shortages,
    normalize_product_demand_criticality,
    normalize_route_exposure,
    normalize_supplier_dependency,
)


@dataclass(frozen=True)
class SourceRun:
    """Audit record tying each extracted source to its normalized rows."""

    name: str
    raw_rows: int
    normalized: pd.DataFrame


def run(mock: bool = False, scenario: str = "baseline") -> None:
    """Run the complete resilience pipeline and write all output artifacts."""

    settings = load_settings()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    fred = fetch_fred(settings, mock=mock)
    portwatch = fetch_portwatch(settings, mock=mock)
    acled = fetch_acled(settings, mock=mock)
    eodhd = fetch_eodhd(settings, mock=mock)
    sec_financials = fetch_pfizer_financials(settings, mock=mock)
    orange_book = fetch_orange_book(mock=mock)
    fda_shortages = fetch_fda_shortages(mock=mock)
    network_sites = build_pfizer_network_map()
    supplier_dependency = build_supplier_dependency_proxy()
    route_exposure = build_route_exposure_proxy()
    route_geometry = build_route_geometry(route_exposure)
    product_demand = build_product_demand_criticality_proxy()
    distribution_channels = build_distribution_channel_proxy()

    source_runs = [
        SourceRun("FRED", len(fred), normalize_fred(fred)),
        SourceRun("PortWatch", len(portwatch), normalize_portwatch(portwatch)),
        SourceRun("ACLED", len(acled), normalize_acled(acled)),
        SourceRun("EODHD", len(eodhd), normalize_eodhd(eodhd)),
        SourceRun("SEC Pfizer financials", len(sec_financials), normalize_sec_financials(sec_financials)),
        SourceRun("FDA Orange Book", len(orange_book), normalize_orange_book(orange_book)),
        SourceRun("FDA Drug Shortages", len(fda_shortages), normalize_fda_shortages(fda_shortages)),
        SourceRun("Pfizer network map proxy", len(network_sites), normalize_network_sites(network_sites)),
        SourceRun("Supplier dependency proxy", len(supplier_dependency), normalize_supplier_dependency(supplier_dependency)),
        SourceRun("Pfizer route exposure proxy", len(route_exposure), normalize_route_exposure(route_exposure)),
        SourceRun("Product demand criticality proxy", len(product_demand), normalize_product_demand_criticality(product_demand)),
        SourceRun("Distribution channel proxy", len(distribution_channels), normalize_distribution_channel(distribution_channels)),
    ]

    normalized = combine_normalized([source.normalized for source in source_runs])
    normalized, supplier_dependency, route_exposure, product_demand = apply_scenario(
        scenario,
        normalized,
        supplier_dependency,
        route_exposure,
        product_demand,
    )
    scores = build_exposure_scores(normalized)
    site_product_recommendations = build_site_product_recommendations(
        normalized,
        network_sites,
        supplier_dependency,
        route_exposure,
        product_demand,
    )
    margin_at_risk = build_margin_at_risk(sec_financials, site_product_recommendations)

    normalized.to_csv(OUT_DIR / "normalized_signals.csv", index=False)
    scores.to_csv(OUT_DIR / "resilience_recommendations.csv", index=False)
    site_product_recommendations.to_csv(OUT_DIR / "site_product_recommendations.csv", index=False)
    margin_at_risk.to_csv(OUT_DIR / "margin_at_risk.csv", index=False)
    network_sites.to_csv(OUT_DIR / "pfizer_network_map.csv", index=False)
    route_exposure.to_csv(OUT_DIR / "pfizer_route_exposure.csv", index=False)
    route_geometry.to_csv(OUT_DIR / "pfizer_route_geometry.csv", index=False)
    sec_financials.to_csv(OUT_DIR / "pfizer_sec_financials.csv", index=False)
    fda_shortages.to_csv(OUT_DIR / "fda_drug_shortages_watchlist.csv", index=False)
    product_demand.to_csv(OUT_DIR / "product_demand_criticality.csv", index=False)
    distribution_channels.to_csv(OUT_DIR / "distribution_channel_proxy.csv", index=False)
    source_status = _source_status_frame(source_runs)
    source_status.to_csv(OUT_DIR / "source_status.csv", index=False)
    corporate_dir = OUT_DIR / "corporate"
    _write_corporate_exports(
        corporate_dir,
        {
            "Site_Product_Recommendations.csv": site_product_recommendations,
            "Regional_Resilience_Recommendations.csv": scores,
            "Margin_At_Risk.csv": margin_at_risk,
            "Source_Status_Audit.csv": source_status,
            "Normalized_Risk_Signals.csv": normalized,
            "Route_Exposure.csv": route_exposure,
            "Route_Geometry.csv": route_geometry,
            "Network_Map.csv": network_sites,
            "Product_Demand_Criticality.csv": product_demand,
            "Distribution_Channel_Analysis.csv": distribution_channels,
        },
    )

    if scenario != "baseline":
        scores.to_csv(OUT_DIR / f"resilience_recommendations_{scenario}.csv", index=False)
        site_product_recommendations.to_csv(OUT_DIR / f"site_product_recommendations_{scenario}.csv", index=False)

    write_dashboard(
        OUT_DIR / "dashboard.html",
        scenario,
        source_status,
        scores,
        site_product_recommendations,
        normalized,
        route_geometry,
        margin_at_risk,
    )
    _write_executive_packet(
        OUT_DIR / "00_corporate_review_packet.md",
        OUT_DIR / "00_corporate_review_packet.html",
        OUT_DIR / "Strategic_Resilience_Report.html",
        scenario,
        source_status,
        scores,
        site_product_recommendations,
        margin_at_risk,
    )

    _print_source_status(source_runs)
    print(f"Wrote {OUT_DIR / 'normalized_signals.csv'}")
    print(f"Wrote {OUT_DIR / 'resilience_recommendations.csv'}")
    print(f"Wrote {OUT_DIR / 'site_product_recommendations.csv'}")
    print(f"Wrote {OUT_DIR / 'margin_at_risk.csv'}")
    print(f"Wrote {OUT_DIR / 'dashboard.html'}")
    print(f"Wrote {OUT_DIR / '00_corporate_review_packet.md'}")
    print(f"Wrote {OUT_DIR / '00_corporate_review_packet.html'}")
    print(f"Wrote {OUT_DIR / 'Strategic_Resilience_Report.html'}")
    print(f"Wrote polished corporate CSVs in {corporate_dir}")


def _print_source_status(source_runs: list[SourceRun]) -> None:
    """Print a concise terminal audit of raw rows and normalized source labels."""

    print("Source run status:")
    for record in _source_status_frame(source_runs).to_dict("records"):
        print(f"- {record['source_name']}: {record['raw_rows']} raw rows; source labels: {record['source_labels']}")


def _source_status_frame(source_runs: list[SourceRun]) -> pd.DataFrame:
    """Build the source audit table written to `source_status.csv`."""

    rows = []
    for source in source_runs:
        labels = sorted(str(label) for label in source.normalized["source"].dropna().unique())
        rows.append(
            {
                "source_name": source.name,
                "raw_rows": source.raw_rows,
                "normalized_rows": len(source.normalized),
                "source_labels": ", ".join(labels) if labels else "NO_NORMALIZED_ROWS",
            }
        )
    return pd.DataFrame(rows)


def _write_corporate_exports(output_dir: Path, tables: dict[str, pd.DataFrame]) -> None:
    """Write manager-facing CSV copies with polished filenames and headers."""

    output_dir.mkdir(parents=True, exist_ok=True)
    for filename, frame in tables.items():
        _business_frame(frame).to_csv(output_dir / filename, index=False)


def _business_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Return a corporate-readable copy of a technical output DataFrame."""

    polished = frame.copy()
    for column in polished.columns:
        if polished[column].dtype == "object":
            polished[column] = polished[column].map(lambda value: _business_cell(value, column))
    polished = polished.rename(columns={column: _business_header(column) for column in polished.columns})
    return polished


def _business_header(column: str) -> str:
    """Convert a snake-case technical column into a readable business header."""

    known = {
        "raw_rows": "Raw Rows",
        "normalized_rows": "Normalized Rows",
        "source_labels": "Source Labels",
        "site_id": "Site ID",
        "ISO3": "ISO3",
        "te_code": "TE Code",
        "route_distance_km_proxy": "Route Distance KM Proxy",
    }
    if column in known:
        return known[column]
    special = {"portwatch": "PortWatch", "companyfacts": "Companyfacts"}
    acronyms = {"id", "api", "sec", "fda", "km", "fred", "acled", "eodhd", "imf", "cik", "ppi", "cpi"}
    return " ".join(
        special[word.lower()]
        if word.lower() in special
        else word.upper()
        if word.lower() in acronyms
        else word.capitalize()
        for word in str(column).replace("_", " ").split()
    )


def _business_cell(value: object, column: str) -> object:
    """Polish display strings in corporate CSV exports without changing numbers."""

    if pd.isna(value):
        return value
    text = str(value)
    if column == "source_name":
        return _business_header(text)
    if column in {"metric", "entity"}:
        return _business_entity_text(text)
    if column in {
        "product_family",
        "treatment_area",
        "network_role",
        "supplier_tier",
        "channel",
        "category",
        "region",
        "route_region",
        "shortage_status",
        "dosage_form",
        "risk_level",
        "priority",
    }:
        return _business_display_text(text)
    if column in {"source", "source_name", "source_labels", "top_signal_entities", "category", "metric", "financial_basis"}:
        return _business_label_text(text)
    return text


def _business_display_text(value: str) -> str:
    """Convert simple snake-case or lowercase business values into title case."""

    if not value or value.startswith("http"):
        return value
    if any(separator in value for separator in [". ", ";", ":", "/"]):
        return value
    words = value.replace("_", " ").split()
    minor = {"and", "or", "of", "to", "for", "with", "via"}
    acronyms = {"US", "USA", "UK", "EU", "FDA", "SEC", "API", "EODHD", "ACLED", "FRED", "IMF", "PPI", "CPI", "ISO3"}
    return " ".join(
        word.upper()
        if word.upper() in acronyms
        else word.lower()
        if index > 0 and word.lower() in minor
        else word.capitalize()
        for index, word in enumerate(words)
    )


def _business_entity_text(value: str) -> str:
    """Format entity and metric values while preserving useful variable underscores."""

    if not value or value.startswith("http"):
        return value
    if "(" in value and value.endswith(")"):
        prefix, suffix = value.rsplit("(", 1)
        return f"{prefix.strip()} ({_business_display_text(suffix[:-1].strip())})"
    if "_" in value and ":" not in value:
        return "_".join(part.upper() if part.upper() in {"API", "FDA", "SEC", "CIK", "PPI", "CPI"} else part.capitalize() for part in value.split("_"))
    return _business_display_text(value)


def _business_label_text(value: str) -> str:
    """Convert source labels and snake-case fragments into readable text."""

    replacements = {
        "FRED_MOCK": "FRED Mock",
        "IMF_PORTWATCH_MOCK": "IMF PortWatch Mock",
        "ACLED_MOCK": "ACLED Mock",
        "EODHD_MOCK": "EODHD Mock",
        "SEC_COMPANYFACTS_MOCK": "SEC Companyfacts Mock",
        "FDA_ORANGE_BOOK_PROXY": "FDA Orange Book Proxy",
        "FDA_DRUG_SHORTAGES_WATCHLIST": "FDA Drug Shortages Watchlist",
        "PFIZER_PUBLIC_PROXY": "Pfizer Public Proxy",
        "SYNTHETIC_SUPPLIER_MAP": "Synthetic Supplier Map",
        "PFIZER_ROUTE_PROXY": "Pfizer Route Proxy",
        "PUBLIC_DEMAND_PROXY": "Public Demand Proxy",
        "PFIZER_CHANNEL_PROXY": "Pfizer Channel Proxy",
        "IMF_PORTWATCH": "IMF PortWatch",
        "SEC_COMPANYFACTS": "SEC Companyfacts",
        "FDA_ORANGE_BOOK": "FDA Orange Book",
    }
    text = value
    for raw, polished in replacements.items():
        text = text.replace(raw, polished)
    fragments = []
    for fragment in text.split(":"):
        clean_fragment = fragment.strip()
        if clean_fragment.startswith("http"):
            fragments.append(fragment)
        elif "_" in clean_fragment or (clean_fragment.islower() and clean_fragment.replace(" ", "").isalpha()):
            fragments.append(_business_header(fragment))
        else:
            fragments.append(fragment)
    return ": ".join(fragments)


def _write_executive_packet(
    markdown_path: Path,
    html_path: Path,
    report_html_path: Path,
    scenario: str,
    source_status: pd.DataFrame,
    regional_scores: pd.DataFrame,
    site_product_recommendations: pd.DataFrame,
    margin_at_risk: pd.DataFrame,
) -> None:
    """Write review packets that order dashboard, CSV, and documentation outputs."""

    top = site_product_recommendations.iloc[0] if not site_product_recommendations.empty else None
    elevated = (
        site_product_recommendations["priority"].astype(str).str.lower().isin(["critical", "high"]).sum()
        if not site_product_recommendations.empty
        else 0
    )
    source_rows = "\n".join(
        f"- {row['source_name']}: {row['raw_rows']} raw rows; labels: {_business_label_text(str(row['source_labels']))}"
        for row in source_status.to_dict("records")
    )
    top_summary = "No site/product recommendation rows were generated."
    top_lane = "No site/product recommendation rows were generated."
    top_action = "No recommended action is available."
    if top is not None:
        top_lane = f"{top['site']} / {top['product_family']} via {top['primary_port']} with a {float(top['site_product_risk_score']):.1f} Exposure Score."
        top_action = str(top["recommended_action"])
        top_summary = (
            f"Highest priority lane: {top['site']} / {top['product_family']} via {top['primary_port']} "
            f"with a {float(top['site_product_risk_score']):.1f} exposure score. "
            f"Recommended action: {top['recommended_action']}."
        )
    margin_summary = "No margin-at-risk rows were generated."
    if not margin_at_risk.empty and "margin_at_risk_short_term" in margin_at_risk.columns:
        short_term = pd.to_numeric(margin_at_risk["margin_at_risk_short_term"], errors="coerce").fillna(0).sum()
        target = pd.to_numeric(margin_at_risk["margin_at_risk_long_term_target"], errors="coerce").fillna(0).sum()
        margin_summary = f"Directional Short-Term Margin-At-Risk totals ${short_term:,.0f}; Long-term Target Exposure totals ${target:,.0f}."

    packet = f"""# Strategic Resilience Report

Scenario: {scenario}

## 1. Executive Dashboard

Open first:

```text
data/out/dashboard.html
```

The dashboard is the executive-facing visual artifact. It contains the recommendation queue, trade route watchlist, mitigation impact outlook, margin-at-risk estimate, regional resilience outlook, signal mix, and source status.

## 2. Recommendation Summary

{top_summary}

Elevated priorities: {int(elevated)} of {len(site_product_recommendations)} Site/Product Rows.

Primary corporate-ready recommendation file:

```text
data/out/corporate/Site_Product_Recommendations.csv
```

## 3. Analysis Outputs

Review these after the dashboard:

```text
data/out/corporate/Regional_Resilience_Recommendations.csv
data/out/corporate/Margin_At_Risk.csv
data/out/corporate/Route_Exposure.csv
data/out/corporate/Route_Geometry.csv
data/out/corporate/Normalized_Risk_Signals.csv
```

Financial note: {margin_summary}

Regional score rows: {len(regional_scores)}

## 4. Source Audit

Source audit file:

```text
data/out/corporate/Source_Status_Audit.csv
```

{source_rows}

## 5. Supporting Documentation

Use these files to explain the process and assumptions:

```text
README.md
Docs/Executive_Summary.md
Docs/Methodology.md
Docs/Assumptions.md
Docs/Data_Dictionary.md
Docs/API_And_Data_Access_Guide.md
```

## Table of Contents

1. Open `data/out/dashboard.html`.
2. Review `data/out/corporate/Site_Product_Recommendations.csv`.
3. Review `data/out/corporate/Regional_Resilience_Recommendations.csv`.
4. Review `data/out/corporate/Margin_At_Risk.csv`.
5. Check `data/out/corporate/Source_Status_Audit.csv`.
6. Use the docs folder for methodology, assumptions, and data definitions.
"""
    markdown_path.write_text(packet, encoding="utf-8")
    html_path.write_text(
        _report_output_html(
            scenario,
            top_lane,
            top_action,
            int(elevated),
            len(site_product_recommendations),
            margin_summary,
            len(regional_scores),
            source_status,
        ),
        encoding="utf-8",
    )
    report_html_path.write_text(html_path.read_text(encoding="utf-8"), encoding="utf-8")


def _report_output_html(
    scenario: str,
    top_lane: str,
    top_action: str,
    elevated_count: int,
    recommendation_count: int,
    margin_summary: str,
    regional_count: int,
    source_status: pd.DataFrame,
) -> str:
    """Render a clickable report output hub for dashboard, CSVs, and docs."""

    source_rows = "".join(
        "<tr>"
        f"<td>{escape(str(row['source_name']))}</td>"
        f"<td>{int(row['raw_rows'])}</td>"
        f"<td>{escape(_business_label_text(str(row['source_labels'])))}</td>"
        "</tr>"
        for row in source_status.to_dict("records")
    )
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Pfizer Supply Chain Report</title>
  <style>
    body {{ margin: 0; font-family: Arial, sans-serif; color: #1f2933; background: #f5f7fa; }}
    header {{ background: #12355b; color: white; padding: 30px 38px; }}
    main {{ max-width: 1120px; margin: 0 auto; padding: 28px 36px; }}
    h1 {{ margin: 0 0 6px; font-size: 30px; }}
    h2 {{ margin: 28px 0 12px; font-size: 20px; }}
    h3 {{ margin: 0 0 8px; font-size: 16px; }}
    p {{ line-height: 1.45; }}
    .subtle {{ color: #d7e2ee; margin: 0; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 14px; }}
    .card {{ background: white; border: 1px solid #d9e2ec; border-radius: 8px; padding: 16px; }}
    .primary {{ border-color: #12355b; }}
    a {{ color: #175cd3; font-weight: 700; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    ol {{ background: white; border: 1px solid #d9e2ec; border-radius: 8px; padding: 18px 18px 18px 38px; }}
    li {{ margin-bottom: 8px; }}
    table {{ width: 100%; border-collapse: collapse; background: white; border: 1px solid #d9e2ec; }}
    th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid #edf2f7; vertical-align: top; }}
    th {{ background: #eef4f8; font-size: 13px; text-transform: uppercase; letter-spacing: .04em; }}
    .note {{ background: #fff8e6; border: 1px solid #f6d58f; border-radius: 8px; padding: 14px; color: #513c06; }}
    .summary-list {{ display: grid; gap: 12px; margin: 0; }}
    .summary-item {{ border-bottom: 1px solid #edf2f7; padding-bottom: 12px; }}
    .summary-item:last-child {{ border-bottom: 0; padding-bottom: 0; }}
    .summary-label {{ display: block; color: #52606d; font-size: 12px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; margin-bottom: 4px; }}
    .summary-value {{ margin: 0; }}
  </style>
</head>
<body>
  <header>
    <h1>Pfizer Supply Chain Report</h1>
    <p class="subtle">Scenario: {escape(str(scenario))} | Open the dashboard first, then review the linked recommendation and analysis files.</p>
  </header>
  <main>
    <section class="card primary">
      <h2>Start Here</h2>
      <p><a href="dashboard.html">Open Executive Dashboard</a></p>
      <p>The dashboard is the executive-facing visual artifact. The linked CSV and documentation files below provide the detailed recommendations, analysis, source audit, and methodology support.</p>
    </section>

    <h2>Table of Contents</h2>
    <ol>
      <li><a href="dashboard.html">Executive Dashboard</a></li>
      <li><a href="corporate/Site_Product_Recommendations.csv">Site/Product Recommendations.csv</a></li>
      <li><a href="corporate/Regional_Resilience_Recommendations.csv">Regional Resilience Recommendations.csv</a></li>
      <li><a href="corporate/Margin_At_Risk.csv">Margin-at-Risk.csv</a></li>
      <li><a href="corporate/Source_Status_Audit.csv">Source Status Audit.csv</a></li>
      <li><a href="../../README.md">Project Overview</a> and documentation files</li>
    </ol>

    <h2>Recommendation Summary</h2>
    <section class="card">
      <div class="summary-list">
        <div class="summary-item">
          <span class="summary-label">Highest Priority Lane</span>
          <p class="summary-value">{escape(top_lane)}</p>
        </div>
        <div class="summary-item">
          <span class="summary-label">Recommended Action</span>
          <p class="summary-value">{escape(top_action)}.</p>
        </div>
        <div class="summary-item">
          <span class="summary-label">Elevated Priorities</span>
          <p class="summary-value">{elevated_count} of {recommendation_count} Site/Product Rows.</p>
        </div>
        <div class="summary-item">
          <span class="summary-label">Financial Outlook</span>
          <p class="summary-value">{escape(_business_sentence(margin_summary))}</p>
        </div>
        <div class="summary-item">
          <span class="summary-label">Regional Coverage</span>
          <p class="summary-value">{regional_count} Regional Score Rows.</p>
        </div>
      </div>
    </section>

    <h2>Recommendation and Analysis Files</h2>
    <section class="grid">
      <div class="card"><h3>Recommendations</h3><p><a href="corporate/Site_Product_Recommendations.csv">Site_Product_Recommendations.csv</a></p><p>Priority queue by site, product family, route, drivers, and action.</p></div>
      <div class="card"><h3>Regional Analysis</h3><p><a href="corporate/Regional_Resilience_Recommendations.csv">Regional_Resilience_Recommendations.csv</a></p><p>Cost pressure, continuity risk, resilience score, and regional action.</p></div>
      <div class="card"><h3>Financial Analysis</h3><p><a href="corporate/Margin_At_Risk.csv">Margin_At_Risk.csv</a></p><p>SEC-based directional margin-at-risk by site/product row.</p></div>
      <div class="card"><h3>Route Analysis</h3><p><a href="corporate/Route_Exposure.csv">Route_Exposure.csv</a></p><p><a href="corporate/Route_Geometry.csv">Route_Geometry.csv</a></p></div>
      <div class="card"><h3>Signal Data</h3><p><a href="corporate/Normalized_Risk_Signals.csv">Normalized_Risk_Signals.csv</a></p><p>Golden-record normalized signal table.</p></div>
      <div class="card"><h3>Source Audit</h3><p><a href="corporate/Source_Status_Audit.csv">Source_Status_Audit.csv</a></p><p>Live, local, proxy, synthetic, or mock source labels.</p></div>
    </section>

    <h2>Documentation Files</h2>
    <section class="grid">
      <div class="card"><h3>Project Overview</h3><p><a href="../../README.md">README.md</a></p></div>
      <div class="card"><h3>Executive Summary</h3><p><a href="../../docs/executive_summary.md">Docs/Executive_Summary.md</a></p></div>
      <div class="card"><h3>Methodology</h3><p><a href="../../docs/methodology.md">Docs/Methodology.md</a></p></div>
      <div class="card"><h3>Assumptions</h3><p><a href="../../docs/assumptions.md">Docs/Assumptions.md</a></p></div>
      <div class="card"><h3>Data Dictionary</h3><p><a href="../../docs/data_dictionary.md">Docs/Data_Dictionary.md</a></p></div>
      <div class="card"><h3>API Guide</h3><p><a href="../../docs/api_and_data_access_guide.md">Docs/API_And_Data_Access_Guide.md</a></p></div>
    </section>

    <h2>Source Status Snapshot</h2>
    <table>
      <thead><tr><th>Source</th><th>Raw Rows</th><th>Labels</th></tr></thead>
      <tbody>{source_rows}</tbody>
    </table>

    <p class="note">If this packet was generated from a mock run, source labels will include MOCK or PROXY. Run scripts/run_live.sh to refresh this packet with live-source output.</p>
  </main>
</body>
</html>
"""


def _business_sentence(value: str) -> str:
    """Polish sentence-level business copy in report summary text."""

    return value.replace("; long-term", "; Long-term")


def main() -> None:
    """Parse command-line arguments and execute the pipeline."""

    parser = argparse.ArgumentParser(description="Run the Pfizer resilience ETL pipeline.")
    parser.add_argument("--mock", action="store_true", help="Use deterministic proxy data instead of live APIs.")
    parser.add_argument("--scenario", default="baseline", choices=sorted(SCENARIOS), help="Run a disruption scenario.")
    args = parser.parse_args()
    run(mock=args.mock, scenario=args.scenario)


if __name__ == "__main__":
    main()
