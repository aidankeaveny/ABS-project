"""Pull Triple-A ABS challenge data, 2023-2025.

Usage:
    python scripts/pull_milb.py           # resume from checkpoint
    python scripts/pull_milb.py --reset   # delete checkpoint and re-pull from scratch

Use --reset when milb.py has been updated to pull new fields (e.g. trajectory
columns) and you need a full re-pull. The existing parquet is overwritten
at the end of the run.

Estimated runtime: ~75 min (~4,500 games at 1 req/sec).
Safe to interrupt and resume — checkpointing is automatic.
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

OUTPUT = Path(__file__).resolve().parents[1] / "data/processed/milb_challenges.parquet"

if __name__ == "__main__":
    reset = "--reset" in sys.argv
    if reset:
        checkpoint = OUTPUT.with_suffix(".checkpoint.json")
        if checkpoint.exists():
            checkpoint.unlink()
            print(f"Deleted checkpoint: {checkpoint}")
        if OUTPUT.exists():
            OUTPUT.unlink()
            print(f"Deleted existing parquet: {OUTPUT}")

    df = pull_challenges(
        sport_id=11,
        seasons=[2023, 2024, 2025],
        output_path=OUTPUT,
        delay=1.0,
    )
    print(f"\nDone. {len(df):,} challenge rows saved to {OUTPUT}")
