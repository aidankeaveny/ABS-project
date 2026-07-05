"""Fetch batter standing heights from the MLB Stats API."""

import re
import time
import logging

import requests
import pandas as pd

log = logging.getLogger(__name__)

STATS_API = "https://statsapi.mlb.com/api/v1"


def _height_to_inches(h: str) -> float | None:
    """Convert '6\' 2"' → 74.0 inches."""
    m = re.match(r"(\d+)'\s*(\d+)", h.strip())
    if m:
        return float(int(m.group(1)) * 12 + int(m.group(2)))
    return None


def fetch_batter_heights(batter_ids: list[int], delay: float = 0.2) -> pd.DataFrame:
    """
    Look up standing height for each batter_id via the Stats API.
    Returns a DataFrame with columns [batter_id, height_in].
    Missing lookups produce height_in = NaN.
    """
    rows = []
    for i, bid in enumerate(batter_ids):
        try:
            data = requests.get(f"{STATS_API}/people/{bid}", timeout=10).json()
            person = data.get("people", [{}])[0]
            h_str = person.get("height", "")
            rows.append({"batter_id": bid, "height_in": _height_to_inches(h_str)})
        except Exception as exc:
            log.warning(f"Height lookup failed for batter_id={bid}: {exc}")
            rows.append({"batter_id": bid, "height_in": None})

        if (i + 1) % 50 == 0:
            log.info(f"  {i+1}/{len(batter_ids)} batters fetched")
        time.sleep(delay)

    return pd.DataFrame(rows)
