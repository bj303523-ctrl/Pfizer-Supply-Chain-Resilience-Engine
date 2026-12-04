"""Compatibility wrapper for the FDA Orange Book product connector."""

from __future__ import annotations

import pandas as pd

from resilience_engine.connectors.fda_orange_book import fetch_orange_book_products


def fetch_orange_book(mock: bool = False) -> pd.DataFrame:
    """Return FDA Orange Book product rows using the canonical connector."""

    return fetch_orange_book_products(mock=mock)
