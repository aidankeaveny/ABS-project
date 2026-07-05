# ABS Challenge Optimal Strategy

This project derives and empirically tests the theoretically optimal strategy for the MLB Automated Ball-Strike (ABS) Challenge System. The core result is a Markov Decision Process proof that the optimal challenge policy takes the form of a state-dependent threshold rule: challenge if and only if your estimated overturn probability exceeds a threshold τ(S) that depends on the current game state. The project then estimates τ(S) from data and compares it to actual 2026 MLB challenge decisions.

---

## Background

Under the 2026 ABS Challenge System, each team starts with 2 challenges per game. A successful challenge (call overturned) retains the challenge; a failed challenge loses it. In extra innings, a team that begins an inning with 0 challenges receives 1 new one.

The ABS strike zone is a 2D rectangle: 17 inches wide, top at 53.5% of each batter's measured standing height, bottom at 27%. Every player is individually measured in spring training. The zone is measured at the midpoint of home plate (8.5 inches from front and back).

---

## The Model in One Page

**State**: S = (inning, half, outs, runners, score differential, count, challenges remaining k).

**Value function**: V(S) = win probability under optimal play from state S.

**Threshold theorem**: At any state S with k ≥ 1 challenges remaining, challenge if and only if p > τ(S), where:

```
τ(S) = B(S,k) / (A(S) + B(S,k))

A(S)   = win probability gain from a successful overturn
B(S,k) = marginal value of having one additional challenge (option value)
```

**Distance threshold**: Given a monotone increasing function p(d) mapping signed distance from the zone boundary to overturn probability, there is an equivalent distance threshold d*(S) = p⁻¹(τ(S)). Challenge if and only if d > d*(S).

**Key corollaries**:
- τ(S) → 0 as the game approaches its end (challenge more aggressively late)
- τ(S) increases as k decreases (be more selective with your last challenge)
- τ(S) decreases in high-leverage states where A(S) is large
- At the extra innings boundary, replenishment creates a structural jump in τ(S) upward

The full proof and all corollaries are in `CLAUDE.md`.

---

## Pipeline

Run steps in order. Each step produces an output that the next step consumes.

```
scripts/pull_milb.py              → data/processed/milb_challenges.parquet
scripts/pull_batter_heights.py    → data/processed/batter_heights.parquet
notebooks/01_compute_d            → data/processed/challenges_with_d.parquet
notebooks/02b_fit_p_of_d_hybrid   → outputs/p_of_d_params.json
notebooks/03_compute_tau          → data/processed/tau_table.parquet
                                    data/processed/we_table.parquet
notebooks/04_compute_d_star       → data/processed/d_star_table.parquet
scripts/pull_2026.py              → data/processed/mlb2026_challenges.parquet
notebooks/05_validate_2026        → data/processed/mlb2026_validated.parquet
                                    outputs/validate_2026_results.txt
```

Notebooks 01 and 01b, and notebook 02, are exploratory/diagnostic and do not need to be re-run to reproduce the main results.

---

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

No API keys required. All data is pulled from the public MLB Stats API and Baseball Savant.

---

## Directory Structure

```
abs-project/
├── scripts/          Data pull entry points (run these directly)
├── notebooks/        Analysis pipeline, in numbered order
├── src/abs/          Python package (imported by notebooks and scripts)
│   ├── data/         API pull functions
│   ├── features/     Distance and zone computation
│   ├── models/       Model stubs (logic lives in the notebooks)
│   └── eval/         Challenge decision evaluation
├── data/
│   ├── raw/          Original API responses (not in git)
│   └── processed/    Parquet files (not in git, reproduced by pipeline)
└── outputs/          Text summaries, figures, model parameters
```

---

## Scripts

### `scripts/pull_milb.py`

Pulls all Triple-A (MiLB) challenge data for 2023–2025 from the MLB Stats API. Produces `milb_challenges.parquet` with one row per challenged pitch. This is the training dataset used to fit p(d).

```bash
python scripts/pull_milb.py           # resume from checkpoint if interrupted
python scripts/pull_milb.py --reset   # delete checkpoint and re-pull from scratch
```

Estimated runtime: ~75 minutes (~4,500 games at 1 request/second). Safe to interrupt — the script checkpoints every 100 games and resumes where it left off. Use `--reset` if the API schema changed and you need fresh data.

### `scripts/pull_2026.py`

Pulls 2026 MLB regular season challenge data. This is the validation dataset — it is never used to fit p(d). Run this after fitting the model.

```bash
python scripts/pull_2026.py
```

Same underlying code as `pull_milb.py`, just with `sport_id=1` (MLB) and `season=2026`.

### `scripts/pull_batter_heights.py`

Fetches each batter's standing height (in inches) from the Stats API people endpoint. Both the MiLB training data and the MLB 2026 data need this — the script reads batter IDs from both parquet files.

```bash
python scripts/pull_batter_heights.py
```

Produces `batter_heights.parquet` with columns `[batter_id, height_in]`. Runtime: ~5 minutes for ~1,400 batters.

---

## Source Package (`src/abs/`)

### `data/milb.py`

The core data pull module. Three public functions:

**`get_schedule(sport_id, season, game_type, completed_only)`**
Calls the Stats API schedule endpoint and returns a list of `game_pk` integers for all completed games in the given season and sport level. `sport_id=11` is Triple-A, `sport_id=1` is MLB.

**`fetch_game_challenges(game_pk)`**
Calls the Stats API v1.1 live game feed for a single game and returns a list of dicts, one per challenged pitch. It walks every play and every pitch event, filters to events with `hasReview=True`, and extracts:
- Game metadata (date, home/away team IDs)
- Pitch location: `plate_x`, `plate_z` in feet from center of plate, plus the full kinematic trajectory (`vX0`, `vY0`, `vZ0`, `aX`, `aY`, `aZ`, `x0`, `y0`, `z0`)
- Per-pitch strike zone: `sz_top`, `sz_bot` (Statcast estimates, stance-adjusted)
- Count at time of challenge: `balls`, `strikes`, `outs` — these are **post-pitch** counts (see count convention below)
- Base state: `on_1b`, `on_2b`, `on_3b`
- Score: `home_score`, `away_score` — recorded as the score **at the start of the at-bat** (before the play's outcome). The API puts post-play scores in `result.homeScore`, so the function tracks a running score and captures the pre-play value.
- Challenge outcome: `is_overturned` (bool), `review_type`, `challenge_team_id`

**`pull_challenges(sport_id, seasons, output_path, delay)`**
Orchestrates pulling all games across multiple seasons. Saves to parquet after completion. Checkpoints to a `.checkpoint.json` file alongside the parquet so interrupted runs can resume.

### `data/people.py`

**`fetch_batter_heights(batter_ids, delay)`**
Fetches each batter's standing height string (e.g. `"6' 2"`) from the Stats API people endpoint and converts it to inches. Returns a DataFrame with `[batter_id, height_in]`. The height is the player's listed standing height without cleats — the same measurement MLB uses to compute the ABS zone.

### `data/mlb2026.py`

Thin wrapper around `milb.pull_challenges` with `sport_id=1` and `season=2026`. Used by `scripts/pull_2026.py`.

### `data/wpa.py`

Stub. Win probability added (WPA) table loading logic is implemented directly in `notebooks/03_compute_tau.ipynb`.

### `features/distance.py`

Contains the two functions that compute the signed distance `d` for each challenged pitch.

**`compute_plate_midpoint(df)`**
The MLB Stats API records `plate_x` and `plate_z` at the **front edge** of home plate (17 inches from the back tip). ABS measures pitch location at the **midpoint** (8.5 inches from front and back). This function solves the kinematic equations to find where the pitch was at the midpoint:

```
pos(t) = pos0 + v0*t + 0.5*a*t²
```

where `t=0` is when the ball is at `y0 ≈ 50 feet` from the back tip. It finds the time `t_mid` when `y(t_mid) = 8.5 inches` and computes `x` at that time.

**Important**: only `plate_x` is corrected to the midpoint. `plate_z` is intentionally left at the front-of-plate measurement. Applying the z-correction empirically inverted the vertical-edge signal (overturn rate decreased with d for top/bottom challenges instead of increasing), suggesting ABS checks vertical position at or near the front of the plate rather than the midpoint. The x-only correction preserves the clean horizontal signal.

The mean z-drop from front to midpoint is approximately **0.98 inches** (range 0.65"–1.38" by pitch type, with breaking balls dropping more). This is a systematic offset in `plate_z` relative to ABS ground truth.

**`compute_d(df, sz_top, sz_bot)`**
Computes the signed distance from the zone boundary for each challenged pitch.

First it computes `inside_margin`: the minimum distance from the ball center to any of the four zone edges (left, right, top, bottom). A positive `inside_margin` means the ball center is inside the zone rectangle; negative means outside.

Then it applies the sign convention:
- **Called strike (C)** — batter claims the pitch was outside the zone: `d = -inside_margin`. If the ball center was genuinely outside (`inside_margin < 0`), then `d > 0` (correct challenge). If the ball center was inside (`inside_margin > 0`), then `d < 0` (wrong challenge).
- **Called ball (B)** — catcher/pitcher claims the pitch was inside the zone: `d = +inside_margin`. If the ball center was genuinely inside (`inside_margin > 0`), then `d > 0` (correct challenge). If outside, `d < 0` (wrong challenge).

This convention unifies both challenge types: `d > 0` always means the challenge is correct, `d < 0` always means wrong. The `sz_top` and `sz_bot` parameters allow passing fixed height-based zone boundaries (see `zone.py`) instead of the noisy per-pitch estimates.

**Coordinate system note**: `d` uses ball **center** coordinates, not ball edge. ABS is confirmed to use ball edge ("if any part of the ball is touching the zone, it is a strike"). The ball radius is approximately 1.45 inches. All downstream quantities (p(d), d*(S)) are calibrated in the same center-based coordinate system, so the offset is internally consistent. When interpreting absolute d values, subtract ~1.45" to convert to ABS-equivalent ball-edge coordinates.

### `features/zone.py`

**`compute_fixed_zone(df, heights)`**
Computes the ABS strike zone boundaries from each batter's standing height:
- `sz_top = 0.535 × height_ft`
- `sz_bot = 0.270 × height_ft`

Returns `(sz_top, sz_bot)` as Series in feet, indexed like `df`. Falls back to per-pitch `df["sz_top"]` / `df["sz_bot"]` for any batter without a height lookup.

The motivation: Statcast records `sz_top` and `sz_bot` per-pitch, adjusted for actual batting stance. ABS uses a fixed zone derived from each batter's spring training standing height and does not adjust for stance. Using the fixed zone reduces per-pitch noise in `d`, particularly for top/bottom edge challenges. The p(d) model was fitted on fixed-zone `d`, so validation must use fixed-zone `d` too.

### `eval/validate.py`

Contains the evaluation functions used in notebook 05.

**`encode_state(df)`**
Adds the game state columns needed to join against the d-star table:
- `half_num`: 0=top, 1=bottom
- `runners`: 3-bit integer encoding (on_1b × 4 + on_2b × 2 + on_3b × 1), giving values 0–7
- `score_diff`: home_score − away_score, clipped to [−10, 10]
- `inning_cap`: inning capped at 10 (extra innings beyond 10 are treated as 10)
- `is_home_team`: whether the challenging team is the home team
- `pre_balls`, `pre_strikes`: the count **before** the pitch

The count correction: the Stats API returns post-pitch counts. A called strike bumps the strike count, so `pre_strikes = strikes − 1`. A called ball bumps the ball count, so `pre_balls = balls − 1`. A strikeout uses `call_code = 'S'`, not `'C'`, so the maximum `strikes` for a called-strike challenge is 2 (pre_strikes = 1). Similarly, a walk uses `call_code = 'B'` but `balls = 4` post-pitch, which after correction gives `pre_balls = 3`.

**`reconstruct_k(df)`**
Adds the `k` column: challenges remaining for the challenging team at the moment each challenge was made. Works by replaying the game chronologically within each `game_pk`:
- Both teams start with `k = 2`
- On a failed challenge (`is_overturned = False`), that team's `k` decreases by 1
- On a successful challenge, `k` is retained (no change)
- At the start of each extra inning (≥ 10), any team with `k = 0` receives `k = 1`

Requires the dataframe to be sortable by `(game_pk, inning, half_num, pitch_number)`.

**`join_d_star(challenges, d_star)`**
Left-joins the challenge rows against the precomputed d-star table on the state key `(inning, half, outs, runners, score_diff, balls, strikes, k, call_code)`. Appends `tau`, `A`, `B`, `d_star`, and `should_challenge` columns. Unmatched rows (e.g. `k = 0` rows, which have no challenge decision) receive NaN.

**`classify_decisions(df)`**
Adds `optimal_to_challenge`:
- For called strikes (C): `optimal_to_challenge = (d > d_star)`
- For called balls (B): `optimal_to_challenge = (should_challenge == True)`, where `should_challenge` is a precomputed binary flag indicating whether the flat overturn probability for called balls (≈ 0.53) exceeds τ(S)

---

## Notebooks

### `00_test_data_pull.ipynb`

Sanity check: pulls a small sample of games and verifies the data pull is working. Not part of the production pipeline.

### `01_compute_d.ipynb`

Loads `milb_challenges.parquet`, fetches batter heights, computes fixed-zone boundaries, applies `compute_d`, and saves `challenges_with_d.parquet`. Also produces the key diagnostic plot of overturn rate vs d bin, which reveals the rising signal for called strikes (33% to 57%) and the flat pattern for called balls (~50% across all bins).

### `01b_called_balls_analysis.ipynb`

Investigates the flat overturn rate for called ball challenges. Conclusion: catchers pre-filter to near-boundary pitches using real-time perceptual information (glove position, trajectory feel, experience). By the time a called ball appears in the data as a challenge, it has already been selected to be near the true ABS zone boundary regardless of what our computed `d` says. Consequently, `d` carries no information about overturn probability for called balls, and the model uses a flat `p ≈ 0.53` for all called ball decisions.

### `02_fit_p_of_d.ipynb`

First attempt at fitting p(d) using only the challenged pitch data. Superseded — kept for reference only. The empirical β ≈ 0.10/inch fitted here is severely attenuated by selection truncation (batters only challenge near-boundary pitches, concentrating all data near d = 0 where the slope is hardest to estimate). The physics-based β = 1.20/inch derived here from an assumed σ_umpire = 1.50" was used in early versions of notebooks 03–05 but has been replaced by the hybrid fit.

### `02b_fit_p_of_d_hybrid.ipynb`

The current p(d) estimation. Combines two types of observations:

1. **Near-boundary (|d| < 3")**: Real ABS rulings from challenged pitches. These are concentrated near d = 0, which is exactly where we need reliable labels. Selection bias operates here (batters only challenge borderline pitches), but the outcome labels are unbiased conditional on a challenge occurring.

2. **Tails (|d| ≥ 3")**: All called pitches from the MiLB 2023–2025 Statcast feed, with imputed labels. A called strike on a pitch well inside the zone (d << 0) means the umpire got the call right — disagreement = False. A called strike on a pitch well outside the zone (d >> 0) means the umpire clearly missed it — disagreement = True. Label confidence is high at the tails because the ~2.15" maximum coordinate offset cannot flip a pitch across the boundary at ±3".

Fitting a single logistic regression on the combined dataset:

```
p(d) = 1 / (1 + exp(−(α + β·d)))
α = −0.0253,  β = 1.267/inch
```

Overall (hybrid) CV AUC = 0.983 — but this is dominated by the imputed tail data where discrimination is trivial. **Near-boundary AUC (|d| < 3", n = 8,197 real ABS calls) = 0.526**, barely above chance. The model's value is the physics-constrained β slope, not its AUC on near-boundary data.

The fitted β implies σ_total = π/(√3 × β) = 1.43", and back-calculating σ_umpire = √(σ_total² − σ_ABS²) = 1.42". This empirically grounded estimate of umpire location uncertainty is close to the 1.50" value assumed in the earlier physics model, validating the general approach.

Saves `outputs/p_of_d_params.json`.

### `03_compute_tau.ipynb`

Computes τ(S) = B(S,k) / (A(S) + B(S,k)) for every game state in the d-star table.

**A(S)**: the win probability gain from a successful challenge. Loaded from historical WPA (Win Probability Added) tables — the win probability change when a call is overturned in a given game state.

**B(S,k)**: the option value of one additional challenge. Estimated via backward induction over the remaining states in the game: a challenge is an option, not an obligation; having an extra one can never hurt and may help. B(S,k) is non-negative (Lemma 1) and decreasing in k (Lemma 1 corollary / concavity of V in k).

Saves `tau_table.parquet` and `we_table.parquet`.

### `04_compute_d_star.ipynb`

Computes d*(S) = p⁻¹(τ(S)) for each state in the tau table. Since p(d) = logistic(α + β·d), inversion gives:

```
d*(S) = (logit(τ(S)) − α) / β
```

For called balls, since p is treated as a flat constant (≈ 0.53), the decision is binary: `should_challenge = (0.53 > τ(S))`. There is no continuous distance threshold for called balls.

Special cases:
- τ(S) = 0: d*(S) = −∞ (always challenge — no threshold)
- τ(S) ≥ 1: d*(S) = +∞ (never challenge — no pitch is ever good enough)

Saves `d_star_table.parquet`.

### `05_validate_2026.ipynb`

Compares actual 2026 MLB challenge decisions against d*(S). For each challenge:
1. Pulls the challenge from `mlb2026_challenges.parquet`
2. Applies `encode_state` and `reconstruct_k`
3. Applies `compute_d` using the fixed zone from `batter_heights.parquet`
4. Joins against `d_star_table.parquet`
5. Classifies as optimal or suboptimal

Key findings from the 2026 season (March 25 – July 4, n = 4,148 challenges):
- **3.81% optimal rate** (95% bootstrap CI: 3.23%–4.39%): teams challenge in a game state and with a d value where the model says they should challenge only 3.81% of the time
- **For called strikes**: mean d = −0.02" at time of challenge; model threshold in competitive mid-game states is approximately d* ≈ +1.65" to +2.14". Teams challenge far below threshold (the Romer-style finding).
- **For called balls**: threshold is τ(S) < 0.53, satisfied in 22% of competitive game states — catchers are frequently challenging in low-leverage situations where the model says to wait
- **k-consistency (Corollary 2)**: teams with k=1 challenge with mean d = −1.33" vs k=2 at −1.22" — wrong direction, inconsistent with the model. Two-sided t-test: p = 0.126 (not significant). Corollary 2 holds algebraically in the model for any K2_RATIO < 1.
- **Leverage (Corollary 3)**: optimal challenges occur at 5.95× (≈ 6.0×) higher mean A(S) than suboptimal challenges (95% CI: 4.90×–7.18×); mean A optimal = 0.0593, mean A suboptimal = 0.0100

---

## Key Modeling Decisions

| Decision | Rationale |
|---|---|
| Fixed zone (53.5%/27% × height) instead of per-pitch sz_top/sz_bot | ABS uses fixed zone; per-pitch values are stance-adjusted and noisy |
| x corrected to plate midpoint; z left at front-of-plate | z-correction empirically inverted the vertical β; ABS appears to use front-of-plate z |
| Center-based coordinates (no ball-radius expansion) | p(d) and d*(S) are both calibrated in center coordinates; offset cancels in comparison |
| Flat p ≈ 0.53 for called balls | Catcher selection bias makes d uninformative for called balls (see notebook 01b) |
| Hybrid p(d) fit (tails + near-boundary) | Selection truncation makes pure challenged-pitch estimation impossible; hybrid anchors the tails |
| Training on MiLB 2023–2025, validation on MLB 2026 | Clean train/test split; never fit p(d) on validation data |
| WPA tables for A(S), backward induction for B(S,k) | Novel contribution is p(d) and threshold computation, not win probability modeling from scratch |

---

## Data Files

All data files in `data/processed/` are reproducible by running the pipeline. They are not checked into the repository.

| File | Description |
|---|---|
| `milb_challenges.parquet` | 17,894 MiLB challenge rows, 2023–2025 |
| `batter_heights.parquet` | Standing height in inches for 1,388 batters (MiLB + MLB 2026) |
| `challenges_with_d.parquet` | MiLB challenges with d computed (fixed zone, x-corrected) |
| `milb_all_called_strikes.parquet` | All MiLB called strikes (not just challenges), used as tail pseudo-labels |
| `tau_table.parquet` | τ(S) for all game states |
| `d_star_table.parquet` | d*(S) and should_challenge for all game states |
| `mlb2026_challenges.parquet` | 4,204 MLB 2026 challenge rows (4,148 after filtering and state matching) |
| `mlb2026_validated.parquet` | MLB 2026 challenges with d, d*, τ, A, B, optimal flag |

---

## Outputs

| File | Description |
|---|---|
| `outputs/p_of_d_params.json` | Fitted logistic parameters: α, β, AUC, sample sizes |
| `outputs/validate_2026_results.txt` | Full printed output from notebook 05 |
| `outputs/validate_2026_by_team.csv` | Per-team optimal challenge rates |
| `outputs/figures/` | Diagnostic plots from notebooks 01–05 |

---

## Count Convention

The Stats API returns post-pitch counts. For a called strike on a 1-1 count, the API returns `strikes = 2` (the count after the called strike). The `encode_state` function always subtracts 1 from the relevant counter before joining against the d-star table, which is keyed on pre-pitch counts. The maximum `pre_strikes` for a called-strike challenge is 1, because a strikeout uses `call_code = 'S'` and is filtered before this point. The maximum `pre_balls` for a called-ball challenge is 3, because a walk produces `balls = 4` post-pitch → `pre_balls = 3`.
