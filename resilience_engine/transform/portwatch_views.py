"""Build compact Pfizer-relevant views from wide PortWatch logistics data."""

from __future__ import annotations

import pandas as pd


PORTWATCH_ID_COLUMNS = ["date", "year", "month", "day", "portid", "portname", "country", "ISO3", "source"]

PFIZER_RELEVANT_FLOW_COLUMNS = [
    "portcalls_container",
    "portcalls_tanker",
    "portcalls_cargo",
    "portcalls",
    "import_container",
    "import_tanker",
    "import_cargo",
    "import",
    "export_container",
    "export_tanker",
    "export_cargo",
    "export",
]


def prepare_portwatch_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Clean PortWatch columns, synthesize dates, and coerce flow metrics to numeric."""

    prepared = frame.copy()
    prepared.columns = [column.strip() for column in prepared.columns]

    if "date" not in prepared.columns and {"year", "month", "day"}.issubset(prepared.columns):
        prepared["date"] = pd.to_datetime(
            prepared[["year", "month", "day"]].rename(columns={"year": "year", "month": "month", "day": "day"}),
            errors="coerce",
        ).dt.date.astype(str)

    for column in PFIZER_RELEVANT_FLOW_COLUMNS:
        if column in prepared.columns:
            prepared[column] = pd.to_numeric(prepared[column], errors="coerce").fillna(0)

    if "portname" not in prepared.columns and "port" in prepared.columns:
        prepared["portname"] = prepared["port"]

    if "country" not in prepared.columns and "region" in prepared.columns:
        prepared["country"] = prepared["region"]

    return prepared


def build_port_activity_view(frame: pd.DataFrame) -> pd.DataFrame:
    """Return port-call activity columns used to inspect congestion pressure."""

    prepared = prepare_portwatch_frame(frame)
    columns = _available_columns(prepared, PORTWATCH_ID_COLUMNS + ["portcalls", "portcalls_cargo", "portcalls_container", "portcalls_tanker"])
    return prepared[columns].copy()


def build_trade_flow_view(frame: pd.DataFrame) -> pd.DataFrame:
    """Return import/export flow columns used to inspect trade movement pressure."""

    prepared = prepare_portwatch_frame(frame)
    columns = _available_columns(
        prepared,
        PORTWATCH_ID_COLUMNS
        + ["import", "import_cargo", "import_container", "import_tanker", "export", "export_cargo", "export_container", "export_tanker"],
    )
    return prepared[columns].copy()


def build_country_pressure_view(frame: pd.DataFrame) -> pd.DataFrame:
    """Aggregate PortWatch metrics by country/date for regional pressure analysis."""

    prepared = prepare_portwatch_frame(frame)
    group_columns = _available_columns(prepared, ["date", "country", "ISO3"])
    flow_columns = _available_columns(prepared, PFIZER_RELEVANT_FLOW_COLUMNS)
    if not group_columns or not flow_columns:
        return pd.DataFrame(columns=group_columns + flow_columns)
    return prepared.groupby(group_columns, as_index=False)[flow_columns].sum()


def build_pfizer_portwatch_signal_view(frame: pd.DataFrame) -> pd.DataFrame:
    """Create the logistics metrics consumed by the normalized signal layer."""

    prepared = prepare_portwatch_frame(frame)
    signal = prepared.copy()
    signal["port_activity_index"] = _sum_existing(signal, ["portcalls_cargo", "portcalls_container", "portcalls_tanker", "portcalls"])
    signal["inbound_supply_flow"] = _sum_existing(signal, ["import_cargo", "import_container", "import_tanker", "import"])
    signal["outbound_supply_flow"] = _sum_existing(signal, ["export_cargo", "export_container", "export_tanker", "export"])
    signal["container_dependency_index"] = _sum_existing(signal, ["portcalls_container", "import_container", "export_container"])
    signal["energy_route_dependency_index"] = _sum_existing(signal, ["portcalls_tanker", "import_tanker", "export_tanker"])

    columns = _available_columns(
        signal,
        PORTWATCH_ID_COLUMNS
        + [
            "port_activity_index",
            "inbound_supply_flow",
            "outbound_supply_flow",
            "container_dependency_index",
            "energy_route_dependency_index",
        ],
    )
    return signal[columns].copy()


def _sum_existing(frame: pd.DataFrame, columns: list[str]) -> pd.Series:
    """Sum only the requested columns that are present in a PortWatch payload."""

    available = [column for column in columns if column in frame.columns]
    if not available:
        return pd.Series([0.0] * len(frame), index=frame.index)
    return frame[available].sum(axis=1)


def _available_columns(frame: pd.DataFrame, columns: list[str]) -> list[str]:
    """Return a stable ordered list of columns that exist in the frame."""

    return [column for column in columns if column in frame.columns]
