"""Pull 2026 MLB ABS challenge data (used for validation only, not for fitting p(d)).

Usage:
    python scripts/pull_2026.py
"""

import sys
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from abs.data.milb import pull_challenges

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%H:%M:%S",
)

OUTPUT = Path(__file__).resolve().parents[1] / "data/processed/mlb2026_challenges.parquet"

if __name__ == "__main__":
    df = pull_challenges(
        sport_id=1,
        seasons=[2026],
        output_path=OUTPUT,
        delay=1.0,
    )
    print(f"\nDone. {len(df):,} challenge rows saved to {OUTPUT}")
