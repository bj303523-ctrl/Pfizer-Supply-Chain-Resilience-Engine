# Strategic Resilience Report

Scenario: baseline

## 1. Executive Dashboard

Open first:

```text
data/out/dashboard.html
```

The dashboard is the executive-facing visual artifact. It contains the recommendation queue, trade route watchlist, mitigation impact outlook, margin-at-risk estimate, regional resilience outlook, signal mix, and source status.

## 2. Recommendation Summary

Highest priority lane: Rocky Mount, NC / Sterile Oncology via Charleston with a 71.6 exposure score. Recommended action: Pre-qualify alternate port lane and reserve expedited logistics capacity.

Elevated priorities: 2 of 5 Site/Product Rows.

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

Financial note: Directional Short-Term Margin-At-Risk totals $5,133,543,526; Long-term Target Exposure totals $2,823,448,940.

Regional score rows: 9

## 4. Source Audit

Source audit file:

```text
data/out/corporate/Source_Status_Audit.csv
```

- FRED: 4 raw rows; labels: FRED Mock
- PortWatch: 4 raw rows; labels: IMF PortWatch Mock
- ACLED: 4 raw rows; labels: ACLED Mock
- EODHD: 3 raw rows; labels: EODHD Mock
- SEC Pfizer financials: 4 raw rows; labels: SEC Companyfacts Mock
- FDA Orange Book: 4 raw rows; labels: FDA Orange Book Proxy
- FDA Drug Shortages: 5 raw rows; labels: FDA Drug Shortages Watchlist
- Pfizer network map proxy: 5 raw rows; labels: Pfizer Public Proxy
- Supplier dependency proxy: 10 raw rows; labels: Synthetic Supplier Map
- Pfizer route exposure proxy: 5 raw rows; labels: Pfizer Route Proxy
- Product demand criticality proxy: 5 raw rows; labels: Public Demand Proxy
- Distribution channel proxy: 3 raw rows; labels: Pfizer Channel Proxy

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
