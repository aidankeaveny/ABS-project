"""
Step 7: Compare 2026 MLB challenge decisions against d*(S).

For each challenge, asks: was d > d*(S)? This is the Romer-style evaluation —
we're comparing actual decisions to the theoretically optimal threshold.
"""

import numpy as np
import pandas as pd


def encode_state(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add state columns needed for d_star_table join.

    Adds:
      half_num     : 0=top, 1=bottom
      runners      : 3-bit int (r1*4 + r2*2 + r3*1)
      score_diff   : home_score - away_score, clipped to [-10, 10]
      inning_cap   : inning capped at 10
      is_home_team : True if challenging team is home team
      pre_balls    : balls before the pitch (API gives post-pitch count)
      pre_strikes  : strikes before the pitch

    The API count reflects the state AFTER the pitch:
      - called strike: pre_strikes = strikes - 1
      - called ball:   pre_balls   = balls   - 1
    """
    df = df.copy()

    # half
    half_raw = df["half"].astype(str).str.lower()
    df["half_num"] = np.where(half_raw.isin(["bottom", "bot", "1"]), 1, 0)

    # runners (on_1b/on_2b/on_3b may be bool, 0/1 int, or NaN)
    for col in ["on_1b", "on_2b", "on_3b"]:
        df[col] = df[col].fillna(False).astype(bool)
    df["runners"] = (
        df["on_1b"].astype(int) * 4
        + df["on_2b"].astype(int) * 2
        + df["on_3b"].astype(int)
    )

    # score_diff (home - away) — fill NaN scores with 0 before arithmetic
    home = pd.to_numeric(df["home_score"], errors="coerce").fillna(0)
    away = pd.to_numeric(df["away_score"], errors="coerce").fillna(0)
    df["score_diff"] = (home - away).clip(-10, 10).astype(int)

    # inning cap — fill NaN innings with 1 as a safe fallback
    df["inning_cap"] = pd.to_numeric(df["inning"], errors="coerce").fillna(1).clip(1, 10).astype(int)

    # challenging team
    df["is_home_team"] = df["challenge_team_id"] == df["home_team_id"]

    # pre-pitch count: API returns post-pitch count (after the challenged call)
    balls_raw   = pd.to_numeric(df["balls"],   errors="coerce").fillna(0).astype(int)
    strikes_raw = pd.to_numeric(df["strikes"], errors="coerce").fillna(0).astype(int)

    is_strike = df["call_code"] == "C"
    df["pre_balls"]   = np.where(is_strike, balls_raw, (balls_raw   - 1).clip(0))
    df["pre_strikes"] = np.where(is_strike, (strikes_raw - 1).clip(0), strikes_raw)

    return df


def reconstruct_k(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add 'k' column: challenges remaining for the challenging team at time of challenge.

    Rules:
      - Both teams start each game with k=2
      - Successful challenge (is_overturned=True): k retained (no change)
      - Failed challenge (is_overturned=False): k decreases by 1
      - Extra innings replenishment: at the start of each extra inning (>=10),
        any team with k=0 receives k=1

    Requires columns: game_pk, inning, half_num, pitch_number,
                      challenge_team_id, home_team_id, is_overturned.
    """
    df = df.copy()

    if "half_num" not in df.columns:
        half_raw = df["half"].astype(str).str.lower()
        df["half_num"] = np.where(half_raw.isin(["bottom", "bot", "1"]), 1, 0)

    df = df.sort_values(["game_pk", "inning", "half_num", "pitch_number"]).reset_index(drop=True)

    k_col = []
    for game_pk, group in df.groupby("game_pk", sort=False):
        home_k = 2
        away_k = 2
        last_replenish_inn = 9  # last inning where extra-innings replenishment was applied

        for _, row in group.iterrows():
            curr_inn = int(row["inning"])

            # Extra innings replenishment: apply once per new extra inning number
            if curr_inn >= 10 and curr_inn > last_replenish_inn:
                for xi in range(last_replenish_inn + 1, curr_inn + 1):
                    if xi >= 10:
                        if away_k == 0:
                            away_k = 1
                        if home_k == 0:
                            home_k = 1
                last_replenish_inn = curr_inn

            is_home = row["challenge_team_id"] == row["home_team_id"]
            k_before = home_k if is_home else away_k
            k_col.append(min(int(k_before), 2))

            if not row["is_overturned"]:
                if is_home:
                    home_k = max(0, home_k - 1)
                else:
                    away_k = max(0, away_k - 1)

    df["k"] = k_col
    return df


def join_d_star(challenges: pd.DataFrame, d_star: pd.DataFrame) -> pd.DataFrame:
    """
    Merge challenge rows with d_star_table on game state keys.

    Expects challenges to have columns added by encode_state() and reconstruct_k():
      inning_cap, half_num, outs, runners, score_diff, pre_balls, pre_strikes, k, call_code

    Returns the challenge dataframe with d_star, tau, A, B, should_challenge appended.
    Rows that don't match any d_star state are kept but d_star columns will be NaN.
    """
    # Build a join-key frame from the challenges side using the encoded columns
    key = challenges[["inning_cap", "half_num", "outs", "runners", "score_diff",
                       "pre_balls", "pre_strikes", "k", "call_code"]].rename(columns={
        "inning_cap": "inning",
        "half_num":   "half",
        "pre_balls":  "balls",
        "pre_strikes": "strikes",
    })

    ds_cols = d_star[["inning", "half", "outs", "runners", "score_diff",
                      "balls", "strikes", "k", "call_code",
                      "tau", "A", "B", "d_star", "should_challenge"]]

    joined = key.merge(ds_cols, on=["inning", "half", "outs", "runners", "score_diff",
                                    "balls", "strikes", "k", "call_code"],
                       how="left")

    result = challenges.copy()
    result["tau"]              = joined["tau"].values
    result["A"]                = joined["A"].values
    result["B"]                = joined["B"].values
    result["d_star"]           = joined["d_star"].values
    result["should_challenge"] = joined["should_challenge"].values
    return result


def classify_decisions(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add optimal_to_challenge column.

    Called strikes (C): optimal iff d > d_star  (continuous threshold)
    Called balls   (B): optimal iff should_challenge == True
                        (binary: p_flat=0.53 > tau for this game state)

    Rows where neither criterion applies (d_star NaN AND should_challenge NaN) get NaN.
    """
    df = df.copy()
    is_strike = df["call_code"] == "C"
    is_ball   = df["call_code"] == "B"

    optimal = pd.Series(np.nan, index=df.index)
    optimal.loc[is_strike] = (df.loc[is_strike, "d"] > df.loc[is_strike, "d_star"]).astype(float)
    optimal.loc[is_ball]   = (df.loc[is_ball, "should_challenge"] == True).astype(float)

    df["optimal_to_challenge"] = optimal.astype(bool)
    return df
