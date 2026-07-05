# ABS Challenge — Project Steps

## Step 1 — Repo scaffold
Initialize directory structure, requirements.txt, .gitignore, empty source packages.

## Step 2 — Pull MiLB Statcast data
Use pybaseball to pull Triple-A 2022–2025 challenge data from Baseball Savant.
For each challenged pitch: plate_x, plate_z, overturn outcome, batter height,
challenger type (batter vs catcher/pitcher), game state variables.
Target: ~12,000 challenges. Cache to data/raw/milb_statcast/.

## Step 3 — Compute d for each pitch
Using each batter's personalized zone (top = 53.5% height, bottom = 27%, width = 17 in),
compute signed distance d from nearest zone edge using Option 2 framing:
  d > 0 = challenge is correct (regardless of challenger type)
  d < 0 = challenge is incorrect
Save to data/processed/challenges_with_d.parquet.

## Step 4 — Fit p(d)
With d and overturn outcome, fit a logistic regression baseline:
  p(d) = 1 / (1 + exp(-(alpha + beta*d)))
Then check:
  - Asymmetry around d=0 (systematic umpire bias)
  - Zone-edge dependence (top/bottom vs left/right)
  - Pitch type dependence (breaking balls vs fastballs)
  - Separate curves for batter vs catcher/pitcher
Verify monotonicity explicitly. Best model becomes canonical p(d).

## Step 5 — Compute tau(S) from WPA tables
Pull WPA tables from Baseball Reference. Compute A(S) and B(S,k) for k in {0,1,2}
across all meaningful game states. Then:
  tau(S) = B(S,k) / (A(S) + B(S,k))
Handle k=0 extra innings replenishment case explicitly (Corollary 4).

## Step 6 — Produce d*(S)
Invert p(d) numerically at each tau(S):
  d*(S) = p_inv(tau(S))
Output a table: every game state -> optimal distance threshold in inches.
This is the headline deliverable.

## Step 7 — Validate against 2026 MLB data
Pull 2026 challenge data from Baseball Savant ABS dashboard (~2,400 challenges now).
For each actual challenge: was d > d*(S)?
Produce breakdown by game state, challenger type, team.
Full Romer-style analysis when June data is available.
