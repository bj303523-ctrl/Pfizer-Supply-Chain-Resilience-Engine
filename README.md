# Pfizer Strategic Resilience Decision Engine

**Python | Supply Chain Analytics | Risk Modeling | Decision Support**

A public-data digital twin prototype evaluating supply
continuity risk, external cost pressures, and operational
resilience across a simulated pharmaceutical supply network.

## Interactive Executive Dashboard

[**Launch Live Interactive Dashboard →**](https://bj303523-ctrl.github.io/Pfizer-Supply-Chain-Resilience-Engine/data/out/dashboard.html)

![Executive Dashboard](dashboard-preview.png)
<img width="1440" height="716" alt="Screenshot 2026-12-04 at 2 50 30 PM" src="https://github.com/user-attachments/assets/0a9a6d50-5ea8-44c7-aba7-709975027f45" />


## Project Overview
...

This project is a Python-based supply chain resilience analytics prototype for Pfizer's sterile injectable network. It integrates live public volatility signals, official public regulatory data, public financial filings, and Pfizer-relevant public/proxy operating assumptions to evaluate the trade-off between operational cost pressure and supply continuity risk.

The engine produces an executive dashboard, site/product recommendations, route exposure intelligence, regional resilience scores, margin-at-risk estimates, and scenario outputs.

This is a public-data digital twin prototype. It does not claim access to Pfizer internal ERP, SAP, supplier, customer, route, or margin data.

## Description

Built a Python-based supply chain resilience decision engine for a Pfizer sterile injectable network simulation, integrating live FRED, PortWatch, ACLED, EODHD, SEC, and FDA data to score operational cost pressure, supply continuity risk, route exposure, and margin-at-risk, producing executive recommendations and scenario-ready dashboard outputs.

## Business Question

The project is designed to answer:

> Which Pfizer-relevant site-product-route combinations are most exposed to external volatility, and what mitigation actions should leadership prioritize to protect supply continuity while managing financial risk?

## Architecture

```text
Live/public/proxy sources
  FRED | PortWatch | ACLED | EODHD | SEC | FDA | Pfizer public/proxy layers
        |
        v
Connector layer
  resilience_engine/connectors
        |
        v
Normalization layer
  date | region | category | metric | value | risk_level | source | entity
        |
        v
Advisor layer
  cost pressure | continuity risk | site/product risk | margin-at-risk | scenarios
        |
        v
Outputs
  CSV files | source audit | executive dashboard
```

## Data Sources

| Category | Source | Status | Purpose |
| --- | --- | --- | --- |
| Macroeconomic | FRED API | Live API | CPI, pharma PPI, interest rates, labor-cost pressure |
| Logistics | IMF PortWatch / ArcGIS endpoint | Live API | Port activity and trade-flow pressure |
| Geopolitical | ACLED | Live API | Conflict, protest, and event intensity |
| Market / Financial | EODHD | Live API | Pfizer equity and commodity proxy movement |
| Financial Statement | SEC EDGAR Companyfacts | Live public API | Pfizer revenue, cost, gross profit, inventory, operating income |
| Product / Regulatory | FDA Orange Book | Official public file / local cache | Product and regulatory context |
| Drug Shortage | FDA shortage watchlist seed | Local proxy seed | Sterile injectable shortage sensitivity |
| Pfizer Network | Public/proxy model | Proxy | Site, product-family, and route mapping |
| Supplier Dependency | Synthetic model | Synthetic | Primary/secondary supplier exposure and lead-time variance |
| Demand / Channel | Public/proxy model | Proxy | Medical necessity, demand volatility, and distribution pressure |

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m resilience_engine.run_pipeline --mock
```

The mock run uses deterministic proxy data and writes outputs to `data/out/`.

## Live Run

Populate `.env` with the available API credentials and settings, then run:

```bash
scripts/run_live.sh
```

Or directly:

```bash
python -m resilience_engine.run_pipeline
```

The dashboard is written to:

```text
data/out/dashboard.html
```

## Environment Variables

The live pipeline reads configuration from `.env` using `python-dotenv`.

```text
FRED_API_KEY=
ACLED_EMAIL=
ACLED_API_KEY=
ACLED_PASSWORD=
ACLED_TOKEN_URL=
ACLED_EVENTS_URL=
ACLED_CLIENT_ID=
ACLED_CLIENT_SECRET=
ACLED_ACCESS_TOKEN=
ACLED_START_DATE=
ACLED_LOOKBACK_DAYS=365
EODHD_API_KEY=
EODHD_SYMBOLS=
PORTWATCH_URL=
PORTWATCH_MAX_RECORDS=5000
SEC_USER_AGENT=Your Name your.email@example.com
```

Do not commit `.env`. Use `.env.example` for non-secret configuration examples.

## ACLED Authentication

The ACLED connector supports multiple patterns because account configurations can differ.

Order attempted:

1. `ACLED_ACCESS_TOKEN` as a bearer token.
2. `ACLED_TOKEN_URL` + `ACLED_EMAIL` + `ACLED_PASSWORD` to request a temporary token.
3. Legacy `ACLED_EMAIL` + `ACLED_API_KEY`.
4. Mock data if no usable ACLED credentials are configured.

The connector does not print passwords, tokens, or API keys.

## SEC EDGAR Access

SEC EDGAR does not require an API key for Companyfacts, but it does require a descriptive `User-Agent`.

Example:

```text
SEC_USER_AGENT=PfizerSupplyChainProject your.email@example.com
```

## FDA Orange Book Handling

The FDA Orange Book files use a tilde delimiter and legacy encodings. The project handles this by:

- Reading `products.txt`, `patent.txt`, and `exclusivity.txt`.
- Using `sep="~"`.
- Treating application and product numbers as strings.
- Trying legacy encodings such as `latin-1` and `cp1252`.
- Joining files on `Appl_Type`, `Appl_No`, and `Product_No`.
- Caching cleaned records in SQLite at `data/cache/orange_book.sqlite`.

If local extracted Orange Book files are present, the pipeline uses them before attempting a download.

## Decision Logic

The advisor layer calculates:

- Cost pressure score.
- Continuity risk score.
- Regional resilience score.
- Site/product risk score.
- Priority band.
- Recommended action.
- Directional margin-at-risk.

The scoring formulas are documented in [docs/methodology.md](docs/methodology.md).

## Dashboard

The dashboard includes:

- Executive Recommendation Queue.
- Route Exposure Decision View.
- Trade Route Watchlist.
- Mitigation Impact Outlook.
- Margin-at-Risk Estimate.
- Regional Resilience Outlook.
- Signal Mix.
- Source Status.

The route section intentionally uses named trade-route language instead of a map because the available route data is public/proxy, not Pfizer internal lane geometry.

## Scenarios

Run scenarios with:

```bash
scripts/run_scenario.sh supplier_outage
scripts/run_scenario.sh port_disruption
scripts/run_scenario.sh oil_spike
scripts/run_scenario.sh geopolitical_escalation
```

Supported scenarios:

| Scenario | Purpose |
| --- | --- |
| `supplier_outage` | Raises supplier concentration and lead-time pressure |
| `port_disruption` | Raises route and logistics pressure |
| `oil_spike` | Raises commodity, market, and logistics pressure |
| `geopolitical_escalation` | Raises ACLED/geopolitical and route pressure |

## Key Outputs

| File | Purpose |
| --- | --- |
| `data/out/dashboard.html` | Executive dashboard |
| `data/out/source_status.csv` | Source audit |
| `data/out/normalized_signals.csv` | Golden-record signal table |
| `data/out/resilience_recommendations.csv` | Regional resilience scores |
| `data/out/site_product_recommendations.csv` | Site/product recommendation queue |
| `data/out/margin_at_risk.csv` | SEC-based directional margin-at-risk |
| `data/out/pfizer_network_map.csv` | Pfizer public/proxy operating map |
| `data/out/pfizer_route_exposure.csv` | Route exposure proxy |
| `data/out/pfizer_route_geometry.csv` | Public site-to-port distance proxy |

## Documentation

| Document | Purpose |
| --- | --- |
| [docs/executive_summary.md](docs/executive_summary.md) | Polished case-study summary |
| [docs/methodology.md](docs/methodology.md) | Scoring formulas and process |
| [docs/assumptions.md](docs/assumptions.md) | Proxy assumptions and limitations |
| [docs/data_dictionary.md](docs/data_dictionary.md) | Output and field definitions |
| [docs/api_and_data_access_guide.md](docs/api_and_data_access_guide.md) | API and source access guidance |

## Testing

Run:

```bash
python -m pytest -q
```

## What Is Real Versus Proxy

Real/live:

- FRED
- PortWatch
- ACLED
- EODHD
- SEC EDGAR Companyfacts

Official public/local:

- FDA Orange Book

Proxy/synthetic:

- Pfizer site/product mapping
- Supplier dependency
- Route exposure
- Demand criticality
- Distribution channel pressure
- FDA shortage watchlist seed

## Limitations

This project should be interpreted as a strategic analytics prototype.

It is not:

- Pfizer internal operating data.
- A production control tower.
- Accounting-grade margin reporting.
- A regulatory or financial reporting system.
- A substitute for internal supplier, route, customer, or demand files.

## Final Project Status

The current version is ready as a working end-to-end prototype. It is suitable for a portfolio, class presentation, interview discussion, or case-study demonstration when presented transparently as a public-data decision engine with clearly disclosed proxy assumptions.
