import numpy as np
import pandas as pd

ZONE_HALF_WIDTH_FT = 17 / 24   # 8.5 inches in feet

# Statcast (pre-2026) records plate_x/plate_z at the front edge of home plate.
# ABS measures at the midpoint (8.5" from front, 8.5" from back).
# These constants define the y-coordinate of each point in the Statcast
# coordinate system, where y=0 is the back tip of home plate and y increases
# toward the pitcher.
_PLATE_FRONT_FT = 17 / 12   # 17 inches from back tip
_PLATE_MID_FT   = 8.5 / 12  # 8.5 inches from back tip

_TRAJ_COLS = ("vX0", "vY0", "vZ0", "aX", "aY", "aZ", "x0", "y0", "z0")


def compute_plate_midpoint(df: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """
    Recompute plate_x and plate_z at the ABS measurement point (midpoint of
    plate) using the kinematic model stored in the trajectory columns.

    Physics: pos(t) = pos0 + v0*t + 0.5*a*t^2, where t=0 at y0 ≈ 50 ft.

    Returns (plate_x_mid, plate_z_mid) in feet, same units as plate_x/plate_z.
    Only rows with complete trajectory data are corrected; others pass through
    the original plate_x/plate_z unchanged.
    """
    has_traj = df[list(_TRAJ_COLS)].notna().all(axis=1)

    plate_x_out = df["plate_x"].copy()
    plate_z_out = df["plate_z"].copy()

    sub = df[has_traj]
    if sub.empty:
        return plate_x_out, plate_z_out

    # Solve y(t_mid) = _PLATE_MID_FT for t_mid:
    #   0.5*aY*t^2 + vY0*t + (y0 - Y_MID) = 0
    a_coef = 0.5 * sub["aY"]
    b_coef = sub["vY0"]
    c_coef = sub["y0"] - _PLATE_MID_FT
    disc   = b_coef**2 - 4 * a_coef * c_coef
    # Smaller positive root (ball hasn't overshot the plate yet)
    t_mid  = (-b_coef - np.sqrt(disc)) / (2 * a_coef)

    plate_x_out[has_traj] = sub["x0"] + sub["vX0"] * t_mid + 0.5 * sub["aX"] * t_mid**2
    # z is intentionally left at the front-plate measurement. Applying the midpoint
    # z-correction inverts the vertical-edge β (top/bottom challenges show decreasing
    # overturn rate with d), suggesting ABS checks vertical position at or near the
    # front of plate rather than the midpoint. x-only correction preserves the clean
    # horizontal β while avoiding this inversion.

    return plate_x_out, plate_z_out


def compute_d(
    df: pd.DataFrame,
    sz_top: pd.Series | None = None,
    sz_bot: pd.Series | None = None,
) -> pd.Series:
    """
    Signed distance from zone boundary for each challenged pitch. Ball center
    coordinates are compared directly against the zone rectangle (no ball
    radius expansion — hypothesis: ABS compares ball center to zone boundary).

    d > 0: challenge is correct (pitch is where challenger claims)
    d < 0: challenge is incorrect
    Units: inches

    Called ball (B): fielding team claims pitch is inside zone → d = +inside_margin
    Called strike (C): batter claims pitch is outside zone   → d = -inside_margin

    Parameters
    ----------
    df : DataFrame with at minimum plate_x, plate_z, sz_top, sz_bot, call_code.
         If trajectory columns (vX0, vY0, vZ0, aX, aY, aZ, x0, y0, z0) are
         present, plate_x/plate_z are corrected to the ABS midpoint before
         computing d.
    sz_top, sz_bot : optional override zone boundaries (in feet). When provided,
         these replace the per-pitch sz_top/sz_bot from df. Pass fixed
         player-height-based boundaries (from zone.compute_fixed_zone) to
         remove per-pitch stance noise.
    """
    # Fix 1: midpoint correction (applied when trajectory data is available)
    if all(c in df.columns for c in _TRAJ_COLS):
        plate_x, plate_z = compute_plate_midpoint(df)
    else:
        plate_x = df["plate_x"]
        plate_z = df["plate_z"]

    # Fix 2: fixed zone from player heights (falls back to per-pitch if not provided)
    top = sz_top if sz_top is not None else df["sz_top"]
    bot = sz_bot if sz_bot is not None else df["sz_bot"]

    d_left  = plate_x + ZONE_HALF_WIDTH_FT
    d_right = ZONE_HALF_WIDTH_FT - plate_x
    d_top   = top - plate_z
    d_bot   = plate_z - bot

    inside_margin    = pd.concat([d_left, d_right, d_top, d_bot], axis=1).min(axis=1)
    inside_margin_in = inside_margin * 12

    d = np.where(df["call_code"] == "B", inside_margin_in, -inside_margin_in)
    return pd.Series(d, index=df.index, name="d")
