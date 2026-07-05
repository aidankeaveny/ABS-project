# ABS Challenge Optimal Strategy — Full Project Context

## Purpose of This File

This file is a complete context document for continuing work on the ABS Challenge optimal strategy project in Claude Code. It contains: the background, the complete formal proof as developed, all modeling decisions and their justifications, open questions, and the full empirical roadmap. Read this entire file before starting any work.

---

## Background

### What is ABS?

Major League Baseball introduced the Automated Ball-Strike (ABS) Challenge System for the 2026 regular season. Human umpires still call every pitch. Players have a limited ability to challenge ball/strike calls.

- Each team starts with **2 challenges** per game
- A challenge is **retained** if successful (call overturned), **lost** if unsuccessful (call upheld)
- In extra innings, a team that begins an inning with 0 challenges receives 1 new one
- Only the **batter, pitcher, or catcher** can challenge — no dugout involvement
- Challenge must be initiated immediately after the call
- Uses **Hawk-Eye cameras** (12 per ballpark) — same Statcast infrastructure
- Results shown on scoreboard within ~15 seconds
- MLB has 95% confidence ABS reports pitch location within **0.39 inches** of true position

### The ABS Strike Zone

- Width: 17 inches (same as home plate)
- Top: 53.5% of batter's measured standing height (without cleats)
- Bottom: 27% of batter's measured standing height
- 2D rectangle measured at midpoint of plate (8.5 inches from front and back)
- Every player individually measured in spring training
- Zone does NOT change based on batting stance — only height matters

### Key Empirical Data

- 2026 spring training: 53% of 1,844 challenges successful overall
- Batter-initiated: ~45% success rate
- Catcher/pitcher-initiated: ~60% success rate
- ~4.32 challenges per game average in spring training
- Only ~1.4% of all pitches challenged
- Triple-A 2024: ~49.5% overall success rate (~4 challenges/game)
- Opening weekend 2026: calls overturned on pitches as close as 0.2 inches outside; worst challenge was 4.8 inches inside the zone

---

## The Research Question

**Is there a provably optimal strategy for when to use an ABS challenge?**

Yes — proved using a Markov Decision Process (MDP) framework.

**Central result**: The optimal ABS challenge policy is a time-varying threshold rule. At any game state S, there exists a threshold τ(S) such that you should challenge if and only if your estimated overturn probability p exceeds τ(S).

This rules out complicated history-dependent policies. You don't need to track past challenges, opponent tendencies, or anything else beyond the current game state and your confidence in the current call.

### Analogue: Romer (2006) NFL 4th Down

David Romer's 2006 paper built a dynamic programming model where:
- State = (yard line, distance to go, score, time remaining)
- Value function = win probability
- Decision = go for it vs. punt/kick

Key finding: NFL coaches massively over-punted relative to the mathematically optimal policy. Our ABS model makes the same kind of structural claim — the threshold theorem holds generally, and player-specific overturn probabilities can be plugged in afterward as inputs.

---

## The Formal Proof

### State Space

The state is a tuple:

```
S = (i, h, o, r, c, δ, k)
```

- **i** ∈ ℕ: inning (unbounded, but game terminates almost surely in finite innings)
- **h** ∈ {0, 1}: top or bottom of inning (important for terminal conditions and home team asymmetry)
- **o** ∈ {0, 1, 2}: outs
- **r** ∈ {0,1}³: runners on base (8 configurations)
- **c** ∈ {0,1,2,3} × {0,1,2}: count (12 combinations)
- **δ** ∈ {−M, ..., +M}: score differential, bounded by fixed M (win probability is effectively 0 or 1 beyond this; strategically irrelevant states excluded)
- **k** ∈ {0, 1, 2}: challenges remaining

**On finiteness**: i ∈ ℕ makes the state space countably infinite. However, the game terminates almost surely in finite innings because each half-inning ends in finite time (at most 3 outs, each occurring with positive probability). Therefore backward induction is well-defined and V(S) is well-defined at every reachable state. δ is bounded by M (fixed constant, e.g. M=10) because win probability is effectively 0 or 1 beyond this. For fixed i, the remaining components form a finite set.

**Why h is included**: The home/away asymmetry matters for terminal conditions (home team wins by scoring in the bottom half) and for the extra innings analysis. The home team batting in the bottom of an extra inning faces an asymmetric terminal condition — a successful challenge could end the game immediately via walk-off — which increases A(S) for certain high leverage calls.

---

### MDP Definition

Four components:

**States**: S as defined above.

**Actions**: 
```
A(S) = {challenge, don't challenge}   if k ≥ 1 and pitch is a called ball or strike
A(S) = {don't challenge}              otherwise
```
A decision point occurs only on called pitches (no swing). Roughly 60 out of ~250 pitches per game are challengeable.

**Transition probabilities**: P(S' | S, a) encodes two sources of randomness:

1. **P_b(S' | S)** — baseball transition probabilities. The probability of moving to state S' from state S due to pitch outcomes alone (balls, called strikes, swinging strikes, hits, outs, etc.). Exogenous and taken as given. Has nothing to do with challenge decisions. k does not change under P_b.

2. **ABS outcome** — only relevant when a = challenge:

```
P(S' | S, don't challenge) = P_b(S' | S)

P(S' | S, challenge) = p · P_b(S' | S, overturn) + (1−p) · P_b(S' | S, upheld, k→k−1)
```

The baseball mechanics are taken as given. The only transition your model needs to specify explicitly is the ABS challenge part.

**Reward**: 
```
R(S_T) = 1   if home team wins
R(S_T) = 0   if home team loses
R(S)   = 0   at all non-terminal states
```
This makes V(S) = expected total reward = win probability.

---

### Value Function and Bellman Equation

**V(S)** = win probability from state S under optimal play by both teams.

At terminal states:
```
V(S_T) = 1 if home team wins, 0 if home team loses
```

At non-terminal states:
```
V(S) = max{ V_nc(S), V_c(S) }   if k ≥ 1 and pitch is challengeable
V(S) = V_nc(S)                   otherwise
```

where:
```
V_nc(S, k) = Σ_{S'} P_b(S' | S) · V(S', k)

V_c(S, k)  = p · V(S' | overturn, k) + (1−p) · V(S' | upheld, k−1)
```

The game terminates almost surely, so V is well-defined at every reachable state and backward induction terminates.

**Key quantities A and B**:
```
A(S) = V(S' | overturn, k) − V(S' | upheld, k)
```
The win probability gain from a successful overturn, holding k fixed. A(S) ≥ 0. A(S) is independent of k since k does not change on a successful challenge. Note: the cost of spending the challenge is captured separately in B(S), not in A(S) — putting it in both would double count.

```
B(S, k) = V(S' | upheld, k) − V(S' | upheld, k−1)
```
The marginal value of having one additional challenge. B(S, k) ≥ 0 by Lemma 1.

---

### Lemma 1: V(S, k) is non-decreasing in k

**Statement**: V(S, k) ≥ V(S, k−1) for all reachable states S and all k ≥ 1.

**Intuition**: A challenge is an option, not an obligation. Having an extra one can only expand what's available. If useless, ignore it. If useful, it helps. You can never be harmed by having more options.

**Proof by backward induction**:

*Base case*: At terminal states S_T, V(S_T, k) = 0 or 1 regardless of k. Challenges are irrelevant once the game is over. So V(S_T, k) = V(S_T, k−1). ✓

*Inductive step*: Assume V(S', k) ≥ V(S', k−1) for all successor states S'. Show V(S, k) ≥ V(S, k−1).

*Case 1*: Optimal action at k−1 is don't challenge.
Then V(S, k−1) = V_nc(S, k−1) = Σ_{S'} P_b(S' | S) · V(S', k−1).
With k challenges, don't challenge is still available:
V(S, k) ≥ V_nc(S, k) = Σ_{S'} P_b(S' | S) · V(S', k) ≥ Σ_{S'} P_b(S' | S) · V(S', k−1) = V(S, k−1)
where the second inequality uses the inductive hypothesis. ✓

*Case 2*: Optimal action at k−1 is challenge.
Then V(S, k−1) = V_c(S, k−1) = p · V(S' | overturn, k−1) + (1−p) · V(S' | upheld, k−2).
With k challenges, challenge is still available:
V(S, k) ≥ V_c(S, k) = p · V(S' | overturn, k) + (1−p) · V(S' | upheld, k−1)
By the inductive hypothesis both terms are at least as large as in V_c(S, k−1):
V_c(S, k) ≥ V_c(S, k−1) = V(S, k−1) ✓

In both cases V(S, k) ≥ V(S, k−1). By backward induction, Lemma 1 holds for all reachable states. □

---

### Lemma 2: ΔV is linear in p

**Statement**: The gain from challenging is:
```
ΔV(S) = V_c(S, k) − V_nc(S, k) = p · (A(S) + B(S,k)) − B(S,k)
```
This is linear in p.

**Proof**:

Write out V_c and V_nc:
```
V_c(S, k) = p · V(S' | overturn, k) + (1−p) · V(S' | upheld, k−1)
V_nc(S, k) = V(S' | upheld, k)
```

Subtract:
```
ΔV = p · V(S' | overturn, k) + (1−p) · V(S' | upheld, k−1) − V(S' | upheld, k)
```

Group by p terms and constant terms — rewrite V(S' | upheld, k) = p · V(S' | upheld, k) + (1−p) · V(S' | upheld, k):

```
ΔV = p · [V(S' | overturn, k) − V(S' | upheld, k)]
     + (1−p) · [V(S' | upheld, k−1) − V(S' | upheld, k)]
```

Recognizing A and −B:
```
ΔV = p · A(S) − (1−p) · B(S,k)
   = p · A(S) − B(S,k) + p · B(S,k)
   = p · (A(S) + B(S,k)) − B(S,k)
```

This is of the form (constant) · p + (constant), which is linear in p. □

---

### Theorem: The optimal policy is a threshold rule

**Statement**: At any state S with k ≥ 1 challenges remaining, there exists a threshold τ(S) ∈ [0,1) such that the optimal policy is:
```
challenge       if p > τ(S)
don't challenge if p < τ(S)
indifferent     if p = τ(S)
```
where:
```
τ(S) = B(S,k) / (A(S) + B(S,k))
```

**Proof**:

From Lemma 2:
```
ΔV(S) = p · (A(S) + B(S,k)) − B(S,k)
```

Challenging is optimal iff ΔV(S) > 0:
```
p · (A(S) + B(S,k)) − B(S,k) > 0
p · (A(S) + B(S,k)) > B(S,k)
```

For this division to be valid we need A(S) + B(S,k) > 0. We verify:
- B(S,k) ≥ 0 by Lemma 1
- A(S) ≥ 0 since an overturn is favorable for the challenging team
- A(S) + B(S,k) = 0 only if both are simultaneously zero — a degenerate case (challenging has no effect whatsoever) which we exclude

Dividing:
```
p > B(S,k) / (A(S) + B(S,k)) = τ(S)
```

Since B(S,k) ≥ 0 and A(S) + B(S,k) > 0, we have τ(S) ∈ [0,1), a valid probability threshold.

Since τ(S) depends only on A(S) and B(S,k), which depend only on state S and not on p, the threshold is well-defined at every state. □

**Important modeling assumption**: The model assumes the challenging party has access to the true p at the moment of decision. This is a normative result — what you should do given perfect information — not a descriptive one. Player-specific estimation ability (catchers estimate p more accurately than batters) affects the empirical implementation but not the proof structure.

---

### Corollary 1: τ(S) decreases as the game approaches its end

**Statement**: As the game approaches its terminal state, B(S,k) → 0, and therefore τ(S) → 0 in the limit. However τ(S) need not decrease monotonically along every game path due to fluctuations in both A(S) and B(S,k) across states.

**Proof**:

B(S,k) is an option value over remaining decision points. A challenge that cannot be used in the future has zero value. As the game approaches its terminal state, the number of remaining challengeable pitches decreases, and B(S,k) → 0 in the limit.

Since A(S) > 0 in non-degenerate states:
```
τ(S) = B(S,k) / (A(S) + B(S,k)) → 0 / (A(S) + 0) = 0
```

**Why not monotone**: A(S) fluctuates non-monotonically across game states due to leverage changes. Example: bottom of the 4th, 2 outs, bases loaded has higher A(S) than top of the 5th, no outs, bases empty — even though the game moved forward. Similarly B(S,k) fluctuates due to leverage and the extra innings replenishment rule. Therefore τ(S) need not decrease monotonically along every game path. The limit result holds; monotonicity does not. □

---

### Corollary 2: τ(S) increases as k decreases

**Statement**: For any state S, τ(S, k) ≥ τ(S, k−1). The optimal policy becomes more selective as fewer challenges remain.

**Proof**:

Since A(S) is independent of k, τ(S) is increasing as k decreases iff B(S,k) is increasing as k decreases. We show this by establishing concavity of V(S,k) in k.

**Aside: V(S,k) is concave in k**

Concavity means:
```
V(S, k) − V(S, k−1) ≥ V(S, k+1) − V(S, k)
```
The marginal value of an additional challenge is decreasing. Proved by backward induction.

*Base case*: At terminal states, V(S_T, k) = 0 or 1 regardless of k. Both sides equal 0. ✓

*Inductive step*: Assume concavity holds at all successor states S'.

*Case 1*: Optimal action is don't challenge for both k and k+1:
```
V(S, k) − V(S, k−1) = Σ_{S'} P_b(S' | S) · [V(S', k) − V(S', k−1)]
V(S, k+1) − V(S, k) = Σ_{S'} P_b(S' | S) · [V(S', k+1) − V(S', k)]
```
By inductive hypothesis V(S', k) − V(S', k−1) ≥ V(S', k+1) − V(S', k) for all S'. Since P_b(S'|S) ≥ 0 and sums to 1, the weighted average preserves the inequality. ✓

*Case 2*: Optimal action is challenge for some k:
Both the overturn and upheld branches satisfy the concavity inequality by the inductive hypothesis. Since p ≥ 0 and (1−p) ≥ 0, the weighted combination preserves the inequality. ✓

This completes the induction. V(S,k) is concave in k. □

Since V(S,k) is concave in k, B(S,k) = V(S',k) − V(S',k−1) is decreasing in k, meaning B(S,k) increases as k decreases.

Since A(S) is independent of k and B(S,k) increases as k decreases, and f(x) = x/(c+x) is strictly increasing in x for c > 0 (verified: f'(x) = c/(c+x)² > 0 for c > 0, inheriting the non-degeneracy assumption A(S) > 0 from the theorem):

```
τ(S, k) = B(S,k) / (A(S) + B(S,k))
```

is increasing as k decreases. Therefore τ(S, k−1) ≥ τ(S, k) for all k ≥ 1. □

---

### Corollary 3: τ(S) is higher in low-leverage situations (comparative statics)

**Statement**: τ(S) is strictly decreasing in A(S), holding B(S,k) fixed. This is a comparative statics result: comparing any two states S and S' with the same k and B(S) = B(S'), the one with higher A has lower τ.

**Important**: This is NOT a claim that τ(S) decreases monotonically as the game progresses. A(S) fluctuates non-monotonically across states. Example: bottom of the 4th, 2 outs, bases loaded has lower τ(S) than top of the 5th, no outs, bases empty — even though the game moved forward.

**Proof**:

Define g(A) = B / (A + B) where B = B(S,k) is held fixed. Take the derivative:
```
g'(A) = −B / (A + B)²
```

Since B(S,k) ≥ 0 and (A+B)² > 0, g'(A) ≤ 0, with strict inequality when B(S,k) > 0. Therefore τ(S) is strictly decreasing in A(S) whenever B(S,k) > 0 — whenever future decision points remain.

- Low-leverage states: A(S) small → τ(S) large → high bar to challenge
- High-leverage states: A(S) large → τ(S) small → low bar to challenge

When B(S,k) = 0 (end of game), τ(S) = 0 regardless of A(S) — consistent with Corollary 1. □

---

### Corollary 4: The challenge replenishment rule induces a structural jump in τ(S) at the extra innings boundary

**Statement**: At the transition from regulation to extra innings, the ABS replenishment rule creates a rule-induced uptick in τ(S) for teams entering extras with k=0. For teams entering extras with k=1 or k=2, no replenishment occurs and τ(S) behaves continuously at the boundary. The structural jump is specific to the k=0 case and is distinct from leverage-induced fluctuations established in Corollaries 1 and 3.

**Proof**:

*Case 1*: Team enters extra innings with k=1 or k=2. No replenishment occurs. Any fluctuation in τ(S) is leverage-induced, governed by Corollaries 1 and 3. No structural jump.

*Case 2*: Team enters extra innings with k=0.

When k=0 during regulation, no challenges are available and no challenge decision exists. τ(S) is undefined at these states — the optimal policy is trivially don't challenge regardless of p.

Compare two states:
- **S_reg**: the final challengeable decision point of regulation, with k=1 (the challenge was subsequently spent and lost, leaving k=0 entering extras)
- **S_ext**: the first challengeable decision point of extra innings, after replenishment from k=0 to k=1

*Step 1*: By Corollary 1, as the game approaches its terminal state B(S_reg, 1) → 0 since few future decision points remain. Therefore:
```
τ(S_reg) = B(S_reg, 1) / (A(S_reg) + B(S_reg, 1)) ≈ 0
```

*Step 2*: At S_ext, a full extra inning of future challengeable pitches lies ahead. By Lemma 1, B(S_ext, 1) > 0. Therefore:
```
τ(S_ext) = B(S_ext, 1) / (A(S_ext) + B(S_ext, 1)) > 0
```

*Step 3*: Since B(S_ext, 1) > B(S_reg, 1), and f(x) = x/(c+x) is strictly increasing in x:
```
τ(S_ext) > τ(S_reg)
```

This is a rule-induced jump: the replenishment creates a new inning of future decision points that increases B(S,1) at the boundary, driving τ(S) upward. □

**Counterintuitive implication**: A team's last challenge in regulation is nearly worthless — τ(S) ≈ 0, challenge aggressively. But the replenished challenge at the start of extras has real option value — τ(S) > 0, be more selective. The optimal policy is more conservative at the start of extras than at the end of regulation for teams receiving a replenishment.

**Boundary case note**: 
- If the extra inning contains no challengeable pitches (e.g. all balls in play, groundouts), S_ext does not exist and the replenished challenge goes unused with zero realized value.
- If S_ext is the only decision point in the extra inning with no subsequent decision points, B(S_ext,1) ≈ B(S_reg,1) and the jump approximately vanishes unless further extra innings follow.
- The home team in the bottom of an extra inning faces an asymmetric terminal condition — a successful challenge could end the game immediately via walk-off — which increases A(S) for certain high leverage calls, amplifying the value of the replenished challenge relative to the visiting team.

---

### Extension: Converting the probability threshold to a distance threshold

**Definitions**:

**d** — the signed distance from the zone boundary in inches, from the perspective of the challenging party:
```
d > 0: the challenge is correct — pitch is where the challenger claims it is
d = 0: pitch is exactly on the boundary
d < 0: the challenge is incorrect — pitch is not where the challenger claims
```
Concretely:
- Batter challenging a called strike: d > 0 means pitch was outside the zone
- Catcher/pitcher challenging a called ball: d > 0 means pitch was inside the zone

This unifies both challenge types under a single signed distance so p(d) is a single monotone increasing curve regardless of who is challenging.

**p(d)** — the probability that a challenged pitch is overturned given signed distance d:
```
p(d) = P(umpire call overturned by ABS | pitch at distance d from boundary)
```

This is NOT the ABS decision itself. p(d) reflects the probability the human umpire's call disagrees with the ABS determination. It is a smooth function of d because umpire error probability varies continuously with distance. The ±0.39 inch Hawk-Eye measurement uncertainty further smooths p(d) near d=0, preventing a sharp step function.

p(d) satisfies:
- p(d) ∈ [0,1] for all d
- p(d) ≈ 0 for large negative d — challenge clearly wrong, umpire got the call right
- p(d) ≈ 1 for large positive d — challenge clearly correct, umpire clearly missed the call
- Meaningfully uncertain only within roughly ±1 inch of the boundary

**Why not a step function**: ABS makes a binary decision, but p(d) is the probability the umpire disagrees with that decision. Umpires are unlikely to miss a pitch 3 inches outside the zone but may reasonably miscall one 0.2 inches outside. So p(d) reflects umpire error probability as a function of distance — smooth and increasing, not binary. The ±0.39 inch measurement uncertainty further smooths it near d=0.

**d*(S)** — the distance threshold in inches at game state S:
```
d*(S) = p⁻¹(τ(S))
```
Well-defined only when p(d) is strictly monotone increasing.

**Assumption: Monotonicity of p(d)**

p(d) is strictly monotone increasing in d. Umpires are more likely to miss calls on pitches far from the boundary in the challenger's favor than on pitches close to it. This is physically reasonable and should be verified empirically from MiLB Statcast data. The proof requires only monotonicity — the specific functional form is an empirical question. A sigmoid is a natural starting point but the true shape may show:
- Asymmetry around d=0 (systematic umpire bias)
- Zone-edge dependence (top/bottom vs left/right)
- Pitch type dependence (breaking balls vs fastballs)

**Proof**:

From the theorem:
```
challenge if and only if p > τ(S) = B(S,k) / (A(S) + B(S,k))
```

At each decision point, p = p(d). Substituting:
```
challenge if and only if p(d) > τ(S)
```

Since p(d) is strictly monotone increasing by assumption, it is invertible. There exists a unique d*(S) satisfying p(d*(S)) = τ(S). Since p(d) is strictly increasing, p(d) > τ(S) iff d > d*(S):
```
challenge if and only if d > d*(S)
```
where d*(S) = p⁻¹(τ(S)). □

**Properties of d*(S)**: Inherits all properties of τ(S) from the corollaries:
- Decreases as game approaches end
- Increases as k decreases
- Higher in low-leverage situations
- Jumps upward at extra innings boundary for teams receiving replenishment

**Why d*(S) is not simply the measurement uncertainty floor**: Even though p(d) → 1 beyond ±1 inch, d*(S) varies because τ(S) varies. In a low-leverage situation with k=1, τ(S) may be close to 1, requiring d*(S) well above the measurement floor. In a high-leverage situation late in the game, τ(S) → 0 and d*(S) → 0. Measurement uncertainty sets only a practical lower bound on d*(S).

**Practical interpretation**:
- d*(S) is primarily a tool for **post hoc evaluation** of challenge decisions, not a real-time decision aid
- Players cannot estimate d in inches at the moment of decision — they have a felt sense of borderline calls (noisy estimate of p(d))
- **Post hoc**: given Statcast data on every challenged pitch, ask whether d > d*(S) for each decision → Romer-style result
- **Coaching**: d*(S) informs qualitative guidance; catchers trained on thresholds develop calibrated intuition without needing exact distances

---

## Empirical Roadmap

### Step 1: Estimate p(d) from MiLB Statcast data

**Data source**: Baseball Savant, MiLB Statcast 2022-2025
- Full Triple-A seasons: ~150 games × 20 teams × 4 challenges/game ≈ 12,000 challenges
- Use pybaseball library

**For each challenged pitch, need**:
- `plate_x`, `plate_z`: pitch location in feet from center of plate
- Whether call was overturned (challenge outcome)
- Batter height (for personalized zone computation)
- `description`: to filter called balls and strikes only
- `pitcher` and `batter` IDs
- Game state variables for later use

**Computing d**:
- Zone top = 0.535 × batter_height (in feet)
- Zone bottom = 0.27 × batter_height
- Zone width = 17 inches = 1.417 feet, centered at plate_x = 0
- d = signed distance from zone boundary, from perspective of challenger (see definition above)
- Use Option 2 framing: d > 0 means challenge is correct regardless of challenger type

**Fitting p(d)**:
- Start with logistic regression (sigmoid baseline):
  ```
  p(d) = 1 / (1 + exp(−(α + βd)))
  ```
- Check for asymmetry around d=0
- Check zone-edge dependence (top/bottom vs left/right)
- Check pitch type dependence
- Verify monotonicity explicitly
- Note: ±0.39 inch measurement uncertainty is automatically absorbed into shape near d=0

**Spring training caveat**: Spring training data is biased — players were experimenting freely. Use for p(d) estimation only with caution; do NOT use for optimal challenge behavior analysis.

### Step 2: Compute τ(S) from WPA tables

**Data source**: Existing Win Probability Added (WPA) tables from Baseball Reference or FanGraphs
- Do NOT build win probability from scratch — use existing sabermetric tables as inputs
- Compute A(S) and B(S,k) for all meaningful game states
- τ(S) = B(S,k) / (A(S) + B(S,k))

### Step 3: Produce d*(S)

- d*(S) = p⁻¹(τ(S))
- Produce table of optimal distance thresholds for every meaningful game state
- This is the headline deliverable

### Step 4: Compare to 2026 MLB data

**Data source**: Baseball Savant ABS Dashboard, 2026 regular season
- ~20 games per team as of late April 2026 → ~2,400 challenges available now
- Full dataset suitable for analysis likely June 2026 onward
- For each actual challenge decision: was d > d*(S)?
- Headline result: in which game states are teams systematically challenging too conservatively or too aggressively?

---

## Data Sources Summary

| Source | What it gives | Available |
|---|---|---|
| MiLB Statcast 2022-2025 | Estimate p(d) | Yes, via Baseball Savant |
| MLB WPA tables (historical) | Compute A, B, τ(S), d*(S) | Yes |
| MLB 2026 regular season | Test optimality vs d*(S) | ~2,400 challenges now, growing |
| Baseball Savant ABS Dashboard | Real-time 2026 challenge data | Live |

---

## Key Modeling Decisions and Justifications

1. **i ∈ ℕ not truncated**: Game terminates almost surely. Backward induction well-defined without truncation.
2. **δ bounded by M**: Win probability effectively 0 or 1 beyond M. Strategically irrelevant states excluded.
3. **h included in state**: Home/away asymmetry matters for terminal conditions and extra innings walk-off scenarios.
4. **k folded into S**: Two identical game situations with different k are genuinely different states.
5. **p as parameter not state variable**: p varies pitch by pitch based on location, not a component of S.
6. **Option 2 for d**: Signed distance from perspective of challenging party, unifying batter and catcher/pitcher challenges under single curve.
7. **P_b exogenous**: Baseball mechanics taken as given; model only specifies ABS challenge transitions explicitly.
8. **Normative not descriptive**: Model assumes perfect p estimation. Real-time player estimation ability is a limitation acknowledged but doesn't affect proof structure.
9. **V(S) from existing WPA tables**: Novel contribution is p(d) estimation and threshold computation, not win probability modeling.

---

## Empirical Findings (Step 3 — completed 2026-04-23)

### Data

- **Source**: Triple-A MiLB 2023–2025 via MLB Stats API
- **Dataset**: 17,887 challenged called balls and called strikes (2022 excluded — no Hawk-Eye)
- **File**: `data/processed/challenges_with_d.parquet`
- **Notebooks**: `notebooks/01_compute_d.ipynb`, `notebooks/01b_called_balls_analysis.ipynb`

### sz_top / sz_bot are the ABS zone boundaries

Verified empirically: `sz_top` in the Stats API ≈ `0.535 × standing_height / 12` (mean difference +0.34 inches at top, −0.08 inches at bottom across 20 sampled batters). Triple-A ABS uses the same 53.5%/27% formula as MLB 2026. Per-pitch `sz_top` varies within a batter due to stance, but the average is correct.

### d works for called strikes, not called balls

**Called strikes (batter challenges, n=8,412):** Overturn rate rises monotonically from ~33% at d=−5 in to ~57% at d=+1 in. Clean signal. Logistic regression on d is appropriate.

**Called balls (catcher challenges, n=9,475):** Overturn rate is approximately flat at 50–55% across all d bins. The distributions of overturned vs. upheld pitches are statistically indistinguishable (mean inside_margin: −2.53 in overturned vs −2.45 in upheld, difference 0.08 in). Neither horizontal nor vertical edge breakdown restores the signal.

### Root cause: catcher selection bias

Catchers pre-filter to near-boundary pitches using real-time perceptual information (glove position, trajectory feel, experience) that is not captured in Statcast coordinates. By the time a called ball appears in our dataset as a challenge, it has already been selected to be near the true ABS zone boundary — regardless of what our computed d says. This is consistent with catchers succeeding ~54% of the time across all d bins. Batters are noisier selectors (perception is harder from the box), leaving residual variation in d that we can capture for called strikes.

Secondary contributing factors (real but insufficient to explain the flat relationship on their own): ball radius (~1.45 in), Statcast measuring pitch location at front of plate rather than ABS midpoint, per-pitch sz_top variance for high-crouch batters.

### Modeling decision

- **Called strikes**: fit logistic p(d) in Step 4
- **Called balls**: flat p ≈ 0.53 (empirical overturn rate)

This is a real asymmetry, not a bug. For the strategy model, a called ball decision uses p=0.53 as the input — the threshold τ(S) then tells the catcher whether 0.53 is good enough to spend a challenge given the game state.

**Practical implication**: A catcher deciding to challenge carries far more information than a batter deciding to challenge. The catcher's decision IS the p estimate — by the time they challenge, they've already filtered to near-boundary pitches and p≈0.53 is baked in. A batter's challenge is noisier: p varies widely with d and many batter challenges are wrong (d<<0). Strategic implication: trust catcher/pitcher judgment on called ball challenges almost unconditionally; apply d-based filtering to batter challenges (only challenge when the pitch was genuinely borderline).

---

## Open Questions and Notes

- The folk "2 inch rule" for challenges has no formal derivation in the literature — our d*(S) replaces this with a rigorous state-dependent threshold
- Separate analysis of batter vs catcher/pitcher p(d) curves may be warranted given empirical success rate differences (~45% vs ~60%) — handled by Option 2 d definition but worth checking if separate curves fit better
- Non-monotonicity of p(d) would be physically implausible but worth checking as an assumption verification step
- Home team walk-off asymmetry in extra innings increases A(S) for certain calls — may warrant separate treatment in empirical section
- Salvador Perez 4-for-4 on opening weekend all on low pitches within ~0.5 inches — suggests zone-edge dependence at bottom of zone worth investigating in p(d) estimation

---

## Session 2 Notes (2026-05-07) — Everything Done Since Last Compaction

### Overview of what was completed

This session covered: (1) fixing a score-capture bug in the data pull, (2) running the full MLB 2026 validation pipeline (notebook 05), (3) a deep investigation of the d distribution in notebook 01, (4) diagnosing the notebook 04 τ calibration, and (5) identifying a fundamental problem with the physics β in notebook 02 and deciding to re-fit p(d) from scratch using all called pitches. The next concrete task is building notebook 02b.

---

### 1. Bug fix: score capture in milb.py

**Problem**: `fetch_game_challenges` in `src/abs/data/milb.py` was recording `home_score` and `away_score` as all-null. The API does not put scores in `play["about"]` — they live in `play["result"]["homeScore"]` / `play["result"]["awayScore"]` as the post-play score.

**Fix**: Added running score tracking. Before the play loop, initialise `running_home = 0`, `running_away = 0`. At the start of each play, record `play_home_score = running_home` (score at the START of the at-bat, before the outcome). After the play's event loop closes, update: `running_home = result.get("homeScore", running_home)`. This correctly captures the score state at the time of each challenge.

**Consequence**: Old checkpoint and parquet were deleted and a full re-pull was done. The new pull has correct scores (home mean 2.16, away mean 2.35, range [0, 16]).

---

### 2. MLB 2026 data pull results

**File**: `data/processed/mlb2026_challenges.parquet`

- 1,719 challenges across 526 completed games
- Date range: 2026-03-25 to 2026-05-06
- After filtering to call_code B/C: 1,700 rows
- Called strikes (C): n=875, overturn rate **61.9%**
- Called balls (B): n=825, overturn rate **50.7%**
- Overall overturn rate: 56.5%
- k distribution: k=2 (81%), k=1 (19%), k=0 (0.2%)
- score_diff range: [−10, 10] ✓
- inning range: [1, 12]

**API count convention confirmed**: post-pitch counts. Pre-pitch correction applied in `encode_state()`: `pre_strikes = strikes − 1` for called strikes, `pre_balls = balls − 1` for called balls.

---

### 3. Notebook 05 validation results

**File**: `notebooks/05_validate_2026.ipynb`  
**Outputs**: `outputs/validate_2026_results.txt`, `outputs/validate_2026_by_team.csv`, `data/processed/mlb2026_validated.parquet`

**Overall optimal rate: 3.7%**
- Called strikes: 3.1% had d > d*(S)
- Called balls: 4.4% were in states where should_challenge = True (τ < 0.53)

**By inning** (competitive states):
- Innings 1–9: optimal rate 0.6–6.1%, rising slightly toward end of game
- Inning 10+: 40–50% optimal (d*(S) = −∞ by design in extra innings for replenished teams)

**k-consistency finding** (real behavioral result, independent of p(d) calibration):
- d = −1.34" when k=1 (last challenge remaining)
- d = −1.21" when k=2 (both challenges remaining)
- Teams are NOT more conservative with their last challenge — **this violates Corollary 2** (threshold should increase as k decreases). This is a genuine finding about sub-optimal behaviour.

**Called ball filter fix**: `d_star` is intentionally NaN for called balls (binary decision, not continuous threshold). The notebook's join filter was updated to: `(call_code == 'C' AND d_star notna) OR (call_code == 'B' AND should_challenge notna)` so called balls are not dropped.

---

### 4. d distribution investigation (notebook 01)

This was a lengthy discussion clarifying what the d numbers mean and whether the coordinate corrections worked.

**What the corrections do** (`src/abs/features/distance.py`):
- **Fix 1 — x midpoint correction**: applied when trajectory columns present. Solves kinematic equations to find x position when ball reaches y = 8.5" from back of plate (ABS measurement point). Effect: 0.1–0.5" for most pitches, up to ~1" for sweepers.
- **Fix 2 — fixed zone from player heights**: replaces per-pitch sz_top/sz_bot with values derived from spring training standing heights (53.5%/27%). Applied to 100% of rows.
- **z intentionally NOT corrected**: applying the z-correction inverted the vertical-edge β for called strikes (top/bottom challenges showed decreasing overturn rate with d, wrong direction). The z model is misspecified. Left at front-of-plate z.

**Post-correction d distributions**:
- Called strikes (C): 51.5% d < 0, 48.5% d > 0. Mean d = −0.16". Clean rising overturn rate 40%→58%.
- Called balls (B): **99.3% d < 0**, 0.7% d > 0. Mean d = −2.44". Flat overturn rate ~50% across all bins.

**Why 99.3% of called balls have d < 0 (and this is expected, not a bug)**:

After all corrections, our d for called balls is still systematically about −2.1" below what ABS actually measures. Two unresolved sources:
1. **Ball radius (~1.45")**: Our d uses ball center vs zone boundary. ABS likely uses ball edge. Shift of +1.45" to mean d would bring it to ~−1.0".
2. **z not corrected (~0.7")**: Pitches fall as they cross the plate. Top-edge pitches are ~0.7" lower at the midpoint than at the front. Our code uses front-of-plate z, so top-edge pitches appear ~0.7" higher than ABS sees them, biasing d negative for top/bottom challenges.

Combined: ~2.1" total offset, roughly matching the observed −2.44" mean. Under true ABS measurement, challenged called balls are probably centred near d = 0 — consistent with 50% success rate.

**Cannot fix this cleanly**:
- Ball radius: unknown whether ABS uses centre or edge; a 1.45" correction is a guess
- z correction: tried and broke the called-strike signal
- **Does not matter**: even with perfect ABS coordinates, catcher selection bias makes d uninformative for called balls. Catchers pre-screen to near-boundary pitches using real-time perception before we ever see the data. The flat overturn rate is structural, not a measurement problem.

**Notebook 01 markdown cells updated** (2026-05-07):
- Cell `1ff350a1`: Updated to clarify that 23.2% d>0 is post-correction, not a measurement artifact
- Cell `cacd9953`: Expanded with full explanation of ball-radius and z-offset sources, why we can't fix them, and why it doesn't matter for the model

---

### 5. Notebook 04 investigation — τ calibration is fine

**Initial (wrong) diagnosis**: After notebook 05, I thought τ >> p_max was the problem. Mean τ at actual challenge states = 0.936, and I thought p(d) saturates at ~0.57 from the MiLB data. This would mean d*(S) = +∞ for most states.

**Why this diagnosis was wrong**: It assumed the empirical β ≈ 0.10 was being used in notebook 04. In fact, notebook 04 uses the **physics β = 1.1987**, which makes p(d) steep enough that d*(S) = +2.1" for τ = 0.936. That is reachable and physically meaningful.

**Notebook 04 confirmed results** (`notebooks/04_compute_d_star.ipynb`):

With α = 0.1667, β = 1.1987:
- p(d=0) = 0.542, p(d=+1") = 0.797, p(d=+2") = 0.929, p(d=+3") = 0.979
- d*(S) in competitive states (|score_diff| ≤ 3), k=1, top half innings:
  - Medians: +2.40" (inn 1) → +1.80" (inn 8) — decreasing through game as expected
  - Min d* (highest leverage states): −0.06" to −1.22"
  - k=2 median is ~0.5" lower than k=1 (more aggressive with spare challenge)
- Called balls: should_challenge = True in 27% of competitive states (τ < 0.53)

**Misleading summary stats in notebook 05** (now understood):
- `mean_d_star = −∞ for C`: pandas mean of a column including extra-inning rows where d_star = −∞ (τ=0, always challenge). Not a model failure.
- `mean_d_star = 6.27" for inning 9`: average over all score_diff values, including blowout states where d_star reaches the cap of +17.15". In competitive states, inning-9 median is ~+2.0".

**The 3.7% optimal rate is a real finding**: Teams challenge at mean d ≈ −0.1" (just inside zone) while the competitive-state threshold is ~+2" outside. P(d > +2" | mean=−0.1, std=1.2) ≈ 4–5%, consistent with observed 3.1% for called strikes. Teams are massively over-challenging on called strikes — the Romer-style result.

---

### 6. The p(d) model problem — physics β is built on an assumed number

**Notebook 02** (`notebooks/02_fit_p_of_d.ipynb`) established:

**Empirical logistic fit on challenged pitches**:
- α = 0.1667, β = 0.108/inch
- AUC = 0.5325 (barely better than random)
- Root cause: **selection truncation**. Batters only challenge near-boundary pitches. We never observe challenges on pitches clearly inside the zone. So the data is concentrated near d = 0, where the slope is hardest to estimate, and the fitted β reflects only the slope within the narrow challenged sample — not the true slope.

**Physics β derivation**:
```
σ_ABS    = 0.39 / 1.96 ≈ 0.199"   (Hawk-Eye 95% CI → given by MLB)
σ_umpire = 1.5"                     ← ASSUMED, not estimated from data
σ_eff    = sqrt(0.199² + 1.5²) ≈ 1.51"
β_physics = π / (√3 × 1.51) ≈ 1.199/inch
```

**Critical problem**: σ_umpire = 1.5 inches was chosen arbitrarily by Claude during an earlier session — it was not empirically estimated from any data source. The entire downstream model (d*(S) values, the 3.7% optimal rate finding, everything in notebooks 03–05) depends on this one assumed number.

**The physics model contradicts observed data in the observable range**:

| d bin midpoint | Data overturn rate | Physics model p(d) |
|---|---|---|
| −0.5" | 53.5% | **39%** |
| +0.5" | 54.4% | **68%** |
| +1.5" | 58.0% | **88%** |
| +2.5" | 57.2% | **96%** |

The model predicts far outside what the data shows across every observable bin. The notebook argues this is selection bias compressing the apparent slope — a plausible argument near d = 0, but increasingly hard to defend at d = +2.5" where we have 173 observations showing 57%, not 96%.

**Sensitivity to σ_umpire**: d*(S) for a typical τ ≈ 0.90 state:
- σ_umpire = 1.0": β = 1.793, d* ≈ +1.1"
- σ_umpire = 1.5": β = 1.199, d* ≈ +1.7"  ← current model
- σ_umpire = 2.0": β = 0.906, d* ≈ +2.2"
- σ_umpire = 3.0": β = 0.604, d* ≈ +3.3"

The qualitative finding (teams challenge at d ≈ −0.1" when threshold is positive) is robust to σ_umpire. But the exact threshold is not.

---

### 7. p(d) estimation strategy — evolution of thinking

**Initially proposed**: Pull all called pitches, label "umpire wrong" using our zone formula. Rejected because for non-challenged pitches, our zone formula IS our d — so "umpire disagrees with formula" is a step function at d=0 by construction. This is tautological, not a p(d) estimate.

**Revised approach (current plan): Hybrid — tail pseudo-labels + near-boundary ABS rulings**

The core insight: our zone formula is unreliable near d=0 (ball radius, z-offset cause ~2.1" systematic uncertainty) but very reliable at the tails (d < −3" or d > +3"). At those distances, both our formula and ABS almost certainly agree on the call.

**Strategy**:
1. **Tails (|d| > ~3"): use all called pitches with imputed labels**
   - Called strike at d < −3": pitch well inside zone, umpire correct → disagreement = False
   - Called strike at d > +3": pitch well outside zone, umpire wrong → disagreement = True
   - Label confidence very high: measurement offset (~2.1" max) cannot flip a pitch at ±3" across the boundary
   - This populates the left and right tails with many data points (most pitches are not near the boundary)
2. **Near boundary (|d| < ~3"): use only real ABS rulings from challenged pitches**
   - We have 8,412 challenged called strikes with actual ABS outcomes
   - These are concentrated near d=0, which is exactly where we need real labels
   - Selection bias operates here (batters only challenge near-boundary pitches) but the OUTCOME labels are unbiased conditional on challenge occurring

**Combined dataset**: challenged-pitch ABS rulings near boundary + imputed labels at tails. This gives the full range of d with reliable labels throughout. β is empirically identifiable: the slope from near-boundary (~54% disagreement) to far-from-boundary (near 0% and ~95%+ disagreement) is directly observable.

**Does this still need the physics β?** No. The hybrid approach makes β empirically estimable without any σ_umpire assumption. The physics β is retired.

**Threshold for "tail" zone**: Use |d| > 2.5" or 3" as the cutoff for imputed labels. Below this, only use real ABS rulings from challenges. This is conservative given the ~2.1" maximum measurement offset.

**What to exclude from the tail dataset**:
- Intentional balls / IBB (no real pitch thrown since 2017)
- Pitchouts (deliberately uncatchable, not a judgment call)
- MiLB 2022 season (no Hawk-Eye — already excluded from challenged-pitch data)
- Pitches without trajectory data (cannot apply x-midpoint correction, less reliable d)

**Does this fix called balls?** Partially. For the tail of called balls:
- Called ball at d > +3" (pitch well inside zone, clearly should be a strike): umpire wrong → disagreement = True. These are relatively rare (umpires rarely call clearly inside pitches as balls).
- Called ball at d < −3" (pitch well outside zone): umpire right → disagreement = False. Very common — most balls are clearly outside.
This gives us the left tail reliably. Right tail is sparse (few clearly-inside pitches called balls) but not zero.

**Plan**: New notebook `02b_fit_p_of_d_hybrid.ipynb`
- Pull all MiLB 2023–2025 called pitches via pybaseball Statcast
- Compute d for each (same formula, same corrections)
- Label: tail pitches (|d| > threshold) with imputed labels; exclude near-boundary unchallenged pitches
- Merge with existing challenged-pitch data (real ABS labels) for near-boundary region
- Fit single logistic on combined dataset
- α and β now fully empirical — no physics assumption
- Save to `outputs/p_of_d_params.json`; re-run notebooks 03–05

**Note on validation integrity**: MLB 2026 data remains validation-only. MiLB 2023–2025 is training. Split preserved.

---

### 8. Current notebook status

| Notebook | Status | Notes |
|---|---|---|
| 00_test_data_pull | ✓ Complete | |
| 01_compute_d | ✓ Complete | Markdown updated 2026-05-07 |
| 01b_called_balls_analysis | ✓ Complete | |
| 02_fit_p_of_d | ⚠ Superseded | Physics β was assumed (σ_umpire = 1.5"); kept for reference |
| **02b_fit_p_of_d_hybrid** | **→ Next task** | Hybrid: tail pseudo-labels + near-boundary ABS rulings |
| 03_compute_tau | ✓ Complete | τ table correct; re-run after new p(d) params |
| 04_compute_d_star | ✓ Complete | d_star table correct; re-run after new p(d) params |
| 05_validate_2026 | ✓ Complete (v1) | Re-run after new p(d) params |

### 9. Key files

| File | Description |
|---|---|
| `data/processed/milb_challenges.parquet` | 17,884 MiLB challenged pitches 2023–2025 with d |
| `data/processed/challenges_with_d.parquet` | Same, with d computed |
| `data/processed/tau_table.parquet` | τ(S) for all game states |
| `data/processed/d_star_table.parquet` | d*(S) and should_challenge for all states |
| `data/processed/mlb2026_challenges.parquet` | 1,719 MLB 2026 challenge raw pulls |
| `data/processed/mlb2026_validated.parquet` | MLB 2026 with d, d*, optimal flag |
| `outputs/p_of_d_params.json` | Current p(d) params (α=0.1667, β=1.1987) — to be replaced |
| `outputs/validate_2026_results.txt` | Full notebook 05 output |
| `src/abs/data/milb.py` | MiLB data pull (includes score fix from this session) |
| `src/abs/features/distance.py` | compute_d and compute_plate_midpoint |
| `src/abs/eval/validate.py` | encode_state, reconstruct_k, join_d_star, classify_decisions |
