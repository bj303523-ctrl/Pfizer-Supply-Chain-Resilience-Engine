"""Load public coordinate references and build site-to-port route geometry."""

from __future__ import annotations

import pandas as pd

from resilience_engine.config import DATA_DIR


REFERENCE_DIR = DATA_DIR / "reference"


def load_site_locations() -> pd.DataFrame:
    """Load public/proxy site coordinates from the reference CSV."""

    return pd.read_csv(REFERENCE_DIR / "site_locations.csv")


def load_port_locations() -> pd.DataFrame:
    """Load public/proxy port coordinates from the reference CSV."""

    return pd.read_csv(REFERENCE_DIR / "port_locations.csv")


def build_route_geometry(route_exposure: pd.DataFrame) -> pd.DataFrame:
    """Join route exposure rows to coordinates and calculate proxy distance."""

    sites = load_site_locations().rename(
        columns={
            "latitude": "site_latitude",
            "longitude": "site_longitude",
            "source_note": "site_coordinate_note",
        }
    )
    ports = load_port_locations().rename(
        columns={
            "port_name": "primary_port",
            "latitude": "port_latitude",
            "longitude": "port_longitude",
            "source_note": "port_coordinate_note",
        }
    )
    geometry = route_exposure.merge(
        sites[["site_id", "site_latitude", "site_longitude", "site_coordinate_note"]],
        on="site_id",
        how="left",
    ).merge(
        ports[["primary_port", "port_latitude", "port_longitude", "port_coordinate_note"]],
        on="primary_port",
        how="left",
    )
    geometry["route_distance_km_proxy"] = geometry.apply(_haversine_distance, axis=1)
    geometry["geometry_note"] = "Public coordinate proxy; not Pfizer internal logistics lane data"
    return geometry


def _haversine_distance(row: pd.Series) -> float:
    """Calculate great-circle distance between site and port coordinates."""

    import math

    required = ["site_latitude", "site_longitude", "port_latitude", "port_longitude"]
    if any(pd.isna(row.get(column)) for column in required):
        return 0.0

    lat1 = math.radians(float(row["site_latitude"]))
    lon1 = math.radians(float(row["site_longitude"]))
    lat2 = math.radians(float(row["port_latitude"]))
    lon2 = math.radians(float(row["port_longitude"]))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    hav = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return round(6371.0 * 2 * math.atan2(math.sqrt(hav), math.sqrt(1 - hav)), 1)
