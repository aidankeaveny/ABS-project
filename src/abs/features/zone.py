"""Fixed strike zone boundaries from player standing height.

ABS uses a zone fixed at each batter's spring training standing height:
  top = 0.535 × height   bottom = 0.27 × height
measured in feet. This is independent of batting stance, unlike the
per-pitch sz_top/sz_bot Statcast records (which track actual crouch).

Using height-based fixed zones reduces per-pitch noise in d for batter
challenges (called strikes), where the top/bottom boundary is most relevant.
"""

import pandas as pd

_TOP_FRAC = 0.535
_BOT_FRAC = 0.270
_IN_TO_FT = 1 / 12


def compute_fixed_zone(
    df: pd.DataFrame,
    heights: pd.DataFrame,
) -> tuple[pd.Series, pd.Series]:
    """
    Return (sz_top, sz_bot) in feet, computed from each batter's standing
    height rather than per-pitch Statcast estimates.

    Parameters
    ----------
    df      : DataFrame with a batter_id column.
    heights : DataFrame with columns [batter_id, height_in] as produced by
              scripts/pull_batter_heights.py.

    Returns
    -------
    sz_top, sz_bot : pd.Series in feet, indexed like df.
                     Rows with missing height fall back to df["sz_top"] /
                     df["sz_bot"] so the computation is always complete.
    """
    height_map = heights.set_index("batter_id")["height_in"]
    height_in  = df["batter_id"].map(height_map)        # inches, may be NaN
    height_ft  = height_in * _IN_TO_FT

    sz_top_fixed = _TOP_FRAC * height_ft
    sz_bot_fixed = _BOT_FRAC * height_ft

    # Fall back to per-pitch values for any batter without a height lookup
    missing = height_ft.isna()
    sz_top_fixed[missing] = df.loc[missing, "sz_top"]
    sz_bot_fixed[missing] = df.loc[missing, "sz_bot"]

    return sz_top_fixed, sz_bot_fixed
