"""Build public/proxy Pfizer operating layers used by the resilience engine."""

from __future__ import annotations

from datetime import date

import pandas as pd


def build_pfizer_network_proxy() -> pd.DataFrame:
    """Return the Pfizer network proxy; kept for backward-compatible imports."""

    return build_pfizer_network_map()


def build_pfizer_network_map() -> pd.DataFrame:
    """Create a public/proxy map of Pfizer-relevant sites and product families."""

    today = date.today().isoformat()
    return pd.DataFrame(
        [
            {
                "date": today,
                "site_id": "PFE-KAL",
                "site": "Kalamazoo, MI",
                "region": "US Midwest",
                "product_family": "sterile anti-infectives",
                "network_role": "sterile injectables and API proxy",
                "site_criticality": 0.90,
                "public_source_basis": "Pfizer public manufacturing/site references and public location proxy",
                "source_note": "City-level Pfizer Kalamazoo manufacturing-site proxy; verify against latest Pfizer annual report/site page before final submission",
            },
            {
                "date": today,
                "site_id": "PFE-ROM",
                "site": "Rocky Mount, NC",
                "region": "US East Coast",
                "product_family": "sterile oncology",
                "network_role": "sterile injectables proxy",
                "site_criticality": 0.95,
                "public_source_basis": "Pfizer public manufacturing/site references and public location proxy",
                "source_note": "City-level Pfizer Rocky Mount manufacturing-site proxy; verify against latest Pfizer annual report/site page before final submission",
            },
            {
                "date": today,
                "site_id": "PFE-MCP",
                "site": "McPherson, KS",
                "region": "US Midwest",
                "product_family": "sterile analgesics",
                "network_role": "sterile injectables proxy",
                "site_criticality": 0.85,
                "public_source_basis": "Pfizer public manufacturing/site references and public location proxy",
                "source_note": "City-level Pfizer McPherson manufacturing-site proxy; verify against latest Pfizer annual report/site page before final submission",
            },
            {
                "date": today,
                "site_id": "PFE-PUU",
                "site": "Puurs, Belgium",
                "region": "Western Europe",
                "product_family": "sterile vaccines and biologics",
                "network_role": "sterile manufacturing proxy",
                "site_criticality": 0.80,
                "public_source_basis": "Pfizer public manufacturing/site references and public location proxy",
                "source_note": "City-level Pfizer Puurs manufacturing-site proxy; verify against latest Pfizer annual report/site page before final submission",
            },
            {
                "date": today,
                "site_id": "PFE-SGP",
                "site": "Singapore",
                "region": "Southeast Asia",
                "product_family": "sterile regional supply",
                "network_role": "regional supply proxy",
                "site_criticality": 0.70,
                "public_source_basis": "Pfizer public manufacturing/site references and public location proxy",
                "source_note": "City-level Pfizer Singapore site proxy; verify against latest Pfizer annual report/site page before final submission",
            },
        ]
    )


def build_supplier_dependency_proxy() -> pd.DataFrame:
    """Create synthetic primary/secondary supplier dependency assumptions."""

    today = date.today().isoformat()
    rows = []
    for record in build_pfizer_network_map().to_dict("records"):
        for tier, share, variance, single_source_risk in [
            ("primary", 0.70, 8.0, 0.65),
            ("secondary", 0.30, 5.0, 0.25),
        ]:
            rows.append(
                {
                    "date": today,
                    "site_id": record["site_id"],
                    "site": record["site"],
                    "region": record["region"],
                    "product_family": record["product_family"],
                    "supplier_tier": tier,
                    "dependency_share": share,
                    "lead_time_variance_days": variance,
                    "single_source_risk": single_source_risk,
                }
            )
    return pd.DataFrame(rows)


def build_route_exposure_proxy() -> pd.DataFrame:
    """Create public/proxy site-to-port route exposure assumptions."""

    today = date.today().isoformat()
    return pd.DataFrame(
        [
            {"date": today, "site_id": "PFE-KAL", "site": "Kalamazoo, MI", "region": "US Midwest", "product_family": "sterile anti-infectives", "primary_port": "New York/New Jersey", "route_region": "United States", "route_criticality": 0.78},
            {"date": today, "site_id": "PFE-ROM", "site": "Rocky Mount, NC", "region": "US East Coast", "product_family": "sterile oncology", "primary_port": "Charleston", "route_region": "United States", "route_criticality": 0.86},
            {"date": today, "site_id": "PFE-MCP", "site": "McPherson, KS", "region": "US Midwest", "product_family": "sterile analgesics", "primary_port": "Houston", "route_region": "United States", "route_criticality": 0.72},
            {"date": today, "site_id": "PFE-PUU", "site": "Puurs, Belgium", "region": "Western Europe", "product_family": "sterile vaccines and biologics", "primary_port": "Rotterdam", "route_region": "Netherlands", "route_criticality": 0.82},
            {"date": today, "site_id": "PFE-SGP", "site": "Singapore", "region": "Southeast Asia", "product_family": "sterile regional supply", "primary_port": "Singapore", "route_region": "Singapore", "route_criticality": 0.88},
        ]
    )


def build_product_demand_criticality_proxy() -> pd.DataFrame:
    """Create public/proxy demand criticality assumptions by product family."""

    today = date.today().isoformat()
    return pd.DataFrame(
        [
            {"date": today, "region": "United States", "product_family": "sterile anti-infectives", "treatment_area": "infectious disease", "medical_necessity_score": 0.92, "shortage_sensitivity": 0.88, "demand_volatility": 0.70},
            {"date": today, "region": "United States", "product_family": "sterile oncology", "treatment_area": "oncology", "medical_necessity_score": 0.96, "shortage_sensitivity": 0.90, "demand_volatility": 0.66},
            {"date": today, "region": "United States", "product_family": "sterile analgesics", "treatment_area": "pain management", "medical_necessity_score": 0.74, "shortage_sensitivity": 0.62, "demand_volatility": 0.58},
            {"date": today, "region": "Western Europe", "product_family": "sterile vaccines and biologics", "treatment_area": "immunology", "medical_necessity_score": 0.86, "shortage_sensitivity": 0.76, "demand_volatility": 0.62},
            {"date": today, "region": "Southeast Asia", "product_family": "sterile regional supply", "treatment_area": "multi-therapy", "medical_necessity_score": 0.70, "shortage_sensitivity": 0.58, "demand_volatility": 0.72},
        ]
    )


def build_distribution_channel_proxy() -> pd.DataFrame:
    """Create public/proxy downstream distribution channel pressure assumptions."""

    today = date.today().isoformat()
    return pd.DataFrame(
        [
            {"date": today, "region": "United States", "channel": "hospital systems", "dependency_share": 0.55, "service_level_sensitivity": 0.95, "demand_variability": 0.70},
            {"date": today, "region": "Global", "channel": "wholesaler distribution", "dependency_share": 0.35, "service_level_sensitivity": 0.80, "demand_variability": 0.60},
            {"date": today, "region": "Global", "channel": "government and tender supply", "dependency_share": 0.10, "service_level_sensitivity": 0.90, "demand_variability": 0.75},
        ]
    )
