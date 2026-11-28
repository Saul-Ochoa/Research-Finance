# Model review — `modelo1.ipynb` v3.1

Review date: 2026-11-27. Each finding has an ID (`R-xx`), a severity, the evidence for it, and the
fix. Severity levels:

- **Critical:** results are invalid or missing.
- **High:** biases the forecast density.
- **Medium:** weakens the inference.
- **Low:** hygiene.

## Summary

| ID | Severity | Finding |
|----|----------|---------|
| R-01 | Critical | Walk-forward U-shape builds the time string `"09:60"` → every day falls back to a 5-element default → broadcast error → 0 observations |
| R-02 | Critical | Walk-forward compares **per-minute** simulated returns with **cumulative** realized returns |
| R-03 | High | The U-shape factor is a ratio of volatilities but is applied to the variance |
| R-04 | High | In the visual backtest, the U-shape only affects the bridge (high/low), not the close distribution |
| R-05 | High | Gaussian innovations for 1-minute returns |
| R-06 | High | High/low from a 20-step discrete bridge are biased toward the endpoints |
| R-07 | Medium | GARCH recursion runs straight across the overnight gap; the 09:30 bar is not used |
| R-08 | Medium | The U-shape profile is estimated from 2–3 observations per minute |
| R-09 | Medium | Hits are overlapping cumulative-horizon events; Christoffersen IND is misapplied |
| R-10 | Medium | Interval hits are the only evaluation; no PIT uniformity tests, scoring rules or benchmarks |
| R-11 | Medium | EGARCH/GARCH chosen by a parameter-sign rule, not by fit |
| R-12 | Low | Kupiec LR underflows for large *n*, and returns p = 1 when there are 0 hits |
| R-13 | Low | Blanket `warnings.filterwarnings("ignore")` and `except Exception` hide failures |
| R-14 | Low | The same `random_state=42` is used every walk-forward day |
| R-15 | Low | Monolithic single cell; no tests; `.env` sits in an untracked folder with no `.gitignore` |

---

## Critical

### R-01 — Walk-forward U-shape fails for horizons over 29 minutes

`calibrar_u_shape` builds the end of the opening window with `f"09:{30+horizonte:02d}"`. For
`horizonte = 30` this is `"09:60"`, which pandas rejects. The `except` branch returns
`np.array([2.0, 1.7, 1.5, 1.3, 1.2])[:30]`, which still has 5 elements. Then
`fc_wf.variance.values[-1] * f_wf` fails (shapes `(30,)` and `(5,)`). The error is caught and the
day is skipped, so all 22 eligible days are skipped.

*Evidence:* the notebook output shows `Cannot convert arg ['09:60'] to a time` and
`operands could not be broadcast together with shapes (30,) (5,)` for every day.

*Fix:* compute the window from minute-of-day integers (`hour*60 + minute` between 571 and
570 + H). Make the fallback length match `horizonte` (for example, repeat the last value).

### R-02 — Per-step vs cumulative mismatch in the walk-forward

`fc.simulations.values[-1]` contains the **one-minute return of each step**. We checked this with
`arch` 8.0: the standard deviation is the same at h = 1 and h = 30, and only the `cumsum` matches
`sqrt(Σ variance)`. The realized value is `real_r = ln(P_{h} / S0)`, a **cumulative** return. At
h = 30, the simulated interval is therefore about √30 ≈ 5.5 times too narrow. Even after R-01 is
fixed, the hit rate would be far above 5 %, and Kupiec would reject for the wrong reason.

*Fix:* `sim_cum = sim_wf.cumsum(axis=0)` (shape `(H, n_sim)`) before taking percentiles. Or
compare per-minute realized returns `ln(P_h / P_{h-1})` with per-minute simulations. Pick one
target and document it (see D-008 in `decisions.md`).

## High

### R-03 — Volatility ratio applied to variance

The factor is `mean|r|_m / mean|r|`. For any scale family, E|r| ∝ σ, so this is a ratio of
**standard deviations**. The code multiplies the **variance** by it. A factor of 3.75 should
scale the variance by about 14, not 3.75. The opening σ is therefore understated by about √3.75,
which is roughly 1.9×.

*Fix:* `variance × factor²`, or `σ × factor`.

### R-04 — U-shape not applied to the simulated closes (visual backtest)

`retornos_min` comes straight from the GARCH simulation. Only `vol_minuto`, the bridge diffusion,
includes the U-shape. So the **close** distribution has no opening seasonality, while the
**high/low** do. The endpoint return and the diffusion inside the bar then have inconsistent
variances. The walk-forward rescales by `ratio`, so the two code paths also disagree with each
other.

*Fix:* rescale the endpoint draws by `sqrt(factor²)` = `factor` per minute before building the
bridge. Use one shared function for both the visual and the walk-forward paths.

### R-05 — Gaussian innovations

NVDA 1-minute returns are strongly leptokurtic, especially at the open. With `dist="normal"`, the
95 % interval may look acceptable while the 99 % interval and the PIT tails are badly calibrated.
The single-day output fits this picture: the realized low at 09:31 sits at the **0.93rd
percentile** of simulated lows. That is one observation, so it is only suggestive.

*Fix:* `dist="t"` or `"skewt"`. Better still, use filtered historical simulation, which bootstraps
the standardized residuals `z` (see I-04 in the roadmap).

### R-06 — Discrete-monitoring bias in high/low

The maximum of 20 discrete bridge points is smaller than the maximum of a continuous path. The
expected shortfall of the discrete maximum is about `0.5826 · σ · sqrt(Δt)` (Broadie, Glasserman &
Kou, 1997). With Δt = 1/20 of a minute, that is about 0.13σ_min per bar. It narrows the simulated
ranges and pushes realized highs up and realized lows down in the PIT histogram.

*Fix:* sample the extremes of a Brownian bridge **exactly**. Given log endpoint `x` and variance
`v = σ²` over the bar: `max = (x + sqrt(x² − 2v·ln U₁)) / 2` and
`min = (x − sqrt(x² − 2v·ln U₂)) / 2`. This needs no sub-steps and has no bias. (The joint law
of max and min is not two independent draws. Independent draws are a good approximation for
marginal PITs. Simulate the path when the joint range matters.)

## Medium

### R-07 — Overnight handling and the 09:30 bar

The gap filter removes overnight returns, but the GARCH recursion treats 15:59 → 09:31 as one
minute. The 1-step forecast is the variance of the minute right after yesterday's close. This
ignores (a) the overnight gap, which predicts opening volatility well, and (b) the 09:30 bar
itself, which is already observed when `S0` is set. Its high−low range is the best real-time
signal of today's opening volatility.

### R-08 — Noisy seasonality profile

With 3 training days, each minute's factor averages 3 absolute returns. The sequence
`[3.75, 2.74, 2.03, 2.46, 1.33]` is not monotonic, and the clip to [1, 4] is binding. In the
walk-forward (2 days) it averages 2 values. The 24 days in the database are not used for this.

### R-09 — Overlapping hits and the independence test

Within a day, `real_r` at h and h+1 share h minutes of path, so hits are strongly
autocorrelated **by construction**. Feeding the sequence `[day1 h1..h30, day2 h1..h30, …]` into
Christoffersen IND tests the overlap, not the model. Kupiec's χ²(1) also assumes independence and
is oversized when observations overlap.

*Fix:* test each horizon *h* across days (independent origins), or use 1-step-ahead PITs from
rolling origins. Use HAC or block-bootstrap critical values when pooling horizons.

### R-10 — Thin evaluation

A single 95 % interval throws away most of the information in the density. The notebook already
computes PITs but never tests them. It has no benchmark either, so an OK result would not show
the model adds value over a naive volatility estimate.

### R-11 — Model selection by sign rule

Rejecting EGARCH when `γ ≥ 0` is a prior, not a test. At 1 minute, the leverage effect is weak and
γ is often insignificant (−0.030 here). Choose by out-of-sample score, or at least by BIC. β = 0.986
per minute means a half-life of about 49 minutes. Check stability across windows.

## Low

### R-12 — Kupiec numerics

`(1-p)**(n-x) * p**x` underflows to 0 for n ≳ 20,000 (tested), which makes the LR infinite. When
`x == 0` the function returns p = 1.0. The LR `−2n·ln(1−p)` is well defined and can reject.

*Fix:* compute in logs: `ll0 = (n-x)·log1p(-p) + x·log(p)`, and use the `xlogy` convention for
the `x = 0` and `x = n` cases.

### R-13 — Swallowed errors

`warnings.filterwarnings("ignore")` and the broad `except Exception` in `ajustar`,
`calibrar_u_shape` and `walk_forward` are why R-01 went unnoticed. The final line still prints
`✅ v3.1 completo`.

*Fix:* count failures and stop when the fraction of skipped days is above a threshold.

### R-14 — Seeds

The same `random_state` every day reuses the same standardized shocks. That correlates Monte
Carlo error across days. Use `np.random.default_rng(seed).spawn(n_days)`. The bridge also uses the
legacy global `np.random`.

### R-15 — Engineering

All logic is in one cell. Nothing is unit-tested. The `Probability Integral Transform/` folder,
including `.env` with database credentials, is untracked, and there was no `.gitignore`. A
`.gitignore` that excludes `.env` was added on 2026-11-27.
