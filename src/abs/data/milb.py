"""
Pull ABS challenge data from the MLB Stats API live game feed.

Works for any sport level:
    sportId=11  Triple-A (MiLB, used to fit p(d))
    sportId=1   MLB      (used for validation)

Output: parquet with one row per challenged pitch.
"""

import time
import json
import logging
from pathlib import Path

import requests
import pandas as pd

log = logging.getLogger(__name__)

STATS_API = "https://statsapi.mlb.com/api/v1"
DATA_DIR = Path(__file__).resolve().parents[3] / "data"

# ── Schema for challenge rows ──────────────────────────────────────────────

CHALLENGE_COLS = [
    "game_pk", "game_date", "sport_id",
    "home_team_id", "away_team_id",
    "play_id", "pitch_number",
    "batter_id", "pitcher_id", "catcher_id",
    "inning", "half",
    "balls", "strikes", "outs",
    "home_score", "away_score",
    "on_1b", "on_2b", "on_3b",
    "plate_x", "plate_z",
    "sz_top", "sz_bot",
    # Kinematic trajectory at y0 ≈ 50 ft — used to correct plate_x/plate_z
    # from Statcast front-of-plate (pre-2026) to ABS midpoint measurement point
    "vX0", "vY0", "vZ0",
    "aX", "aY", "aZ",
    "x0", "y0", "z0",
    "pitch_type",
    "call_code",          # B=ball, C=called_strike
    "is_overturned",
    "review_type",        # e.g. "MJ" in Triple-A
    "challenge_team_id",
]


# ── API helpers ────────────────────────────────────────────────────────────

def _get(url: str, params: dict | None = None, retries: int = 3, backoff: float = 2.0) -> dict:
    for attempt in range(retries):
        try:
            resp = requests.get(url, params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            if attempt == retries - 1:
                raise
            wait = backoff ** attempt
            log.warning(f"Request failed ({exc}), retrying in {wait:.0f}s ...")
            time.sleep(wait)


def get_schedule(sport_id: int, season: int, game_type: str = "R",
                 completed_only: bool = True) -> list[int]:
    data = _get(f"{STATS_API}/schedule", params={
        "sportId": sport_id,
        "gameType": game_type,
        "season": season,
        "startDate": f"{season}-01-01",
        "endDate": f"{season}-12-31",
    })
    FINAL_CODES = {"F", "FO", "FR", "O", "OR"}  # Final, Final (other), Official
    pks = []
    for date in data.get("dates", []):
        for game in date.get("games", []):
            if completed_only:
                status = game.get("status", {}).get("statusCode", "")
                if status not in FINAL_CODES:
                    continue
            pks.append(game["gamePk"])
    return pks


def fetch_game_challenges(game_pk: int) -> list[dict]:
    data = _get(f"{STATS_API.replace('v1', 'v1.1')}/game/{game_pk}/feed/live")
    game_data = data.get("gameData", {})
    live_data = data.get("liveData", {})

    game_date = game_data.get("datetime", {}).get("officialDate", "")
    home_team_id = game_data.get("teams", {}).get("home", {}).get("id")
    away_team_id = game_data.get("teams", {}).get("away", {}).get("id")

    rows = []
    all_plays = live_data.get("plays", {}).get("allPlays", [])

    # Track running score: result.homeScore/awayScore is the score AFTER the play ends.
    # We record the score at the START of each play (before the at-bat result).
    running_home = 0
    running_away = 0

    for play in all_plays:
        matchup = play.get("matchup", {})
        about = play.get("about", {})
        result = play.get("result", {})

        # Score at the start of this play (before the at-bat ends)
        play_home_score = running_home
        play_away_score = running_away

        # runner state at start of play
        runners = {r["movement"]["originBase"]: True
                   for r in play.get("runners", [])
                   if r.get("movement", {}).get("originBase")}
        on_1b = "1B" in runners
        on_2b = "2B" in runners
        on_3b = "3B" in runners

        for event in play.get("playEvents", []):
            if not event.get("isPitch"):
                continue
            details = event.get("details", {})
            if not details.get("hasReview"):
                continue

            review = event.get("reviewDetails", {})
            pd_ = event.get("pitchData", {})
            coords = pd_.get("coordinates", {})
            count = event.get("count", {})

            rows.append({
                "game_pk":          game_pk,
                "game_date":        game_date,
                "sport_id":         game_data.get("game", {}).get("type", ""),
                "home_team_id":     home_team_id,
                "away_team_id":     away_team_id,
                "play_id":          event.get("playId"),
                "pitch_number":     event.get("pitchNumber"),
                "batter_id":        matchup.get("batter", {}).get("id"),
                "pitcher_id":       matchup.get("pitcher", {}).get("id"),
                "catcher_id":       matchup.get("postOnFirst", {}).get("id"),  # best proxy available
                "inning":           about.get("inning"),
                "half":             about.get("halfInning"),
                "balls":            count.get("balls"),
                "strikes":          count.get("strikes"),
                "outs":             count.get("outs"),
                "home_score":       play_home_score,
                "away_score":       play_away_score,
                "on_1b":            on_1b,
                "on_2b":            on_2b,
                "on_3b":            on_3b,
                "plate_x":          coords.get("pX"),
                "plate_z":          coords.get("pZ"),
                "sz_top":           pd_.get("strikeZoneTop"),
                "sz_bot":           pd_.get("strikeZoneBottom"),
                "vX0":              coords.get("vX0"),
                "vY0":              coords.get("vY0"),
                "vZ0":              coords.get("vZ0"),
                "aX":               coords.get("aX"),
                "aY":               coords.get("aY"),
                "aZ":               coords.get("aZ"),
                "x0":               coords.get("x0"),
                "y0":               coords.get("y0"),
                "z0":               coords.get("z0"),
                "pitch_type":       details.get("type", {}).get("code"),
                "call_code":        details.get("call", {}).get("code"),
                "is_overturned":    review.get("isOverturned", False),
                "review_type":      review.get("reviewType"),
                "challenge_team_id": review.get("challengeTeamId"),
            })

        # Update running score from post-play result
        running_home = result.get("homeScore", running_home)
        running_away = result.get("awayScore", running_away)

    return rows


# ── Main pull ──────────────────────────────────────────────────────────────

def pull_challenges(
    sport_id: int,
    seasons: list[int],
    output_path: Path,
    delay: float = 1.0,
) -> pd.DataFrame:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    checkpoint_path = output_path.with_suffix(".checkpoint.json")

    # load checkpoint so we can resume if interrupted
    done_pks: set[int] = set()
    if checkpoint_path.exists():
        done_pks = set(json.loads(checkpoint_path.read_text()))
        log.info(f"Resuming: {len(done_pks)} games already done")

    # Load previously saved rows so we don't lose data on resume
    existing: list[dict] = []
    if output_path.exists() and done_pks:
        try:
            existing = pd.read_parquet(output_path).to_dict("records")
            log.info(f"  Loaded {len(existing)} existing rows from {output_path.name}")
        except Exception:
            existing = []

    all_rows: list[dict] = list(existing)

    for season in seasons:
        log.info(f"Fetching schedule: sportId={sport_id} season={season}")
        pks = get_schedule(sport_id, season)
        log.info(f"  {len(pks)} games")

        new_pks = [pk for pk in pks if pk not in done_pks]
        log.info(f"  {len(new_pks)} new games to fetch")

        for i, pk in enumerate(new_pks):
            try:
                rows = fetch_game_challenges(pk)
                all_rows.extend(rows)
                done_pks.add(pk)
            except Exception as exc:
                log.warning(f"  FAILED game_pk={pk}: {exc}")

            # checkpoint every 100 games
            if (i + 1) % 100 == 0:
                checkpoint_path.write_text(json.dumps(list(done_pks)))
                log.info(f"  {i+1}/{len(new_pks)} new games, {len(all_rows)} challenges total")

            time.sleep(delay)

    checkpoint_path.write_text(json.dumps(list(done_pks)))

    df = pd.DataFrame(all_rows, columns=CHALLENGE_COLS)
    df.to_parquet(output_path, compression="snappy", index=False)
    log.info(f"Saved {len(df)} challenges to {output_path}")
    return df
