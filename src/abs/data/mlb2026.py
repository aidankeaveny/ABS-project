"""
Pull 2026 MLB ABS challenge data (sport_id=1, season=2026).
Thin wrapper around milb.pull_challenges with MLB-specific defaults.
"""

from pathlib import Path
from .milb import pull_challenges

DATA_DIR = Path(__file__).resolve().parents[3] / "data"


def pull_mlb2026_challenges(output_path: Path | None = None, delay: float = 0.5) -> "pd.DataFrame":
    if output_path is None:
        output_path = DATA_DIR / "processed" / "mlb2026_challenges.parquet"
    return pull_challenges(
        sport_id=1,
        seasons=[2026],
        output_path=output_path,
        delay=delay,
    )
