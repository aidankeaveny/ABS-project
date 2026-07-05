"""Build batter height lookup table from MLB Stats API.

Reads unique batter_ids from milb_challenges.parquet and fetches each
batter's standing height. Output saved to data/processed/batter_heights.parquet.

Usage:
    python scripts/pull_batter_heights.py

Runtime: ~1 min for ~1,000 unique batters at 0.2s/request.
Safe to re-run — overwrites output file.
"""

import sys
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd
from abs.data.people import fetch_batter_heights

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)

DATA = Path(__file__).resolve().parents[1] / "data/processed"

if __name__ == "__main__":
    milb = pd.read_parquet(DATA / "milb_challenges.parquet")
    mlb_path = DATA / "mlb2026_challenges.parquet"
    mlb = pd.read_parquet(mlb_path) if mlb_path.exists() else pd.DataFrame()
    all_ids = pd.concat([milb["batter_id"], mlb.get("batter_id", pd.Series(dtype=float))])
    batter_ids = sorted(all_ids.dropna().astype(int).unique().tolist())
    print(f"Fetching heights for {len(batter_ids)} unique batters (MiLB + MLB 2026)...")

    heights = fetch_batter_heights(batter_ids, delay=0.2)

    missing = heights["height_in"].isna().sum()
    print(f"Done. {len(heights)} batters, {missing} missing heights.")

    out = DATA / "batter_heights.parquet"
    heights.to_parquet(out, index=False)
    print(f"Saved to {out}")
