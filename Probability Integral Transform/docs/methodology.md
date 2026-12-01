# Methodology — `modelo1.ipynb` (v3.10)

This document describes **what the notebook does in v3.10** (2026-12-01; next run RUN-007), step by step.
v3.10 leaves the notebook as it is and adds shadow production: a scheduled live forecast every session and its
scoring at the end of the day (D-041, § 15).
v3.9 re-opens the aligned gate DGP together with a 10-seed rule for the gate's 1-step checks (D-039, § 10)
and adds a production forecast tool outside the notebook (D-040, § 14). v3.8 moves the library to `src/` without changing it (G-01, D-038; layout in § 11), tests an
aligned gate DGP that was not adopted (D-035, § 10) and reports confirmed market events in G-07
as INFO (D-037, § 3). v3.7 drops the overnight gap from the production opening layer (production = `t-sinGap`, D-033),
adds an overnight-gap check and an extreme-volume check to G-07 (D-032), and adds the two control
variants of D-034 (`t-R0`, `t-REG-sinGap`, § 5c). v3.6 (RUN-006) kept the v3.4 production model unchanged. It runs on the full sample (D-029) and adds a
Realized EGARCH with a measurement equation for the range, which forecasts several steps ahead
(M-04 full, § 5c), together with an exact multi-step log score (§ 10). v3.5 added the
data-quality check (G-07, § 3), the 1-step Parkinson variant (M-04 base, § 5b) and the blocking
synthetic gate (§ 10).
The reviewed v3.1 is archived as `notebooks/archive/modelo1_v3.1.ipynb`, and its defects are
catalogued in [`model_review.md`](model_review.md). Why each choice was made is in
[`decisions.md`](decisions.md) (D-xxx); what it produced is in [`results.md`](results.md) (F-xxx).

## 1. Research question

Can a conditional-volatility model fitted on recent 1-minute bars produce **calibrated density
forecasts** of intraday returns, in particular of the first 30 minutes of the regular session
(close, high and low of each bar)? Calibration is checked with the Probability Integral
Transform: if the forecast distribution F̂ is right, `u = F̂(y_realized)` is i.i.d.
Uniform(0,1) (Diebold, Gunther & Tay, 1998).

The model forecasts **volatility, not direction**. The conditional mean is zero by design
(D-014). See F-012 for what this implies over a trending month.

## 2. Pipeline at a glance

```mermaid
flowchart LR
    DB[(PostgreSQL<br/>stock_bars_1m)] --> L[Load regular session<br/>NY time]
    L --> Q{Data-quality check<br/>G-07}
    Q -- ERROR --> X[Stop]
    Q -- OK / WARN --> C[Repair isolated prints<br/>D-017]
    C --> R[1-min log-returns %<br/>overnight dropped]
    C --> G[Overnight gap per day<br/>x = ln 1+abs gap]
    R --> F[EGARCH 1,1 -t, zero mean<br/>2 previous days]
    F --> Z[Filter all past days<br/>standardized residuals]
    Z --> O[Opening layer A, B, C<br/>expanding window]
    G --> O
    F --> S[Simulate paths<br/>f inside the recursion]
    O --> S
    S --> B[Brownian bridge<br/>high / low]
    B --> P[PIT + tests]
    F --> P1[Exact 1-step PIT<br/>+ log score] --> P
    R --> K[EGARCH-X with Parkinson range<br/>M-04, 1-step only]
    K --> P1
```

The synthetic gate (§ 10) runs the same code on simulated bars before any real-data walk-forward
and stops the notebook if it fails.

## 3. Data

| Item | Value |
|------|-------|
| Source | PostgreSQL table `public.stock_bars_1m`. Credentials in `.env` (git-ignored), loaded with `python-dotenv` (D-001) |
| Filter | `symbol = 'NVDA'`, `market_session = 'REGULAR'`, dates up to `FECHA_FIN`, then `between_time("09:30", "15:59")` |
| Time zone | UTC → `America/New_York` |
| Sample (RUN-004 and RUN-005) | 9,360 bars, 2026-10-21 09:30 → 2026-11-25 15:59, 24 sessions × 390 bars. 2026-10-28 and 10-29 are missing from the database (L-008, F-014). RUN-005 fixes `FECHA_FIN = 2026-11-25` so that it can be compared with RUN-004 (D-025); `None` means the last completed session |

**Data-quality check (G-07, D-022).** Right after loading, before any filter, `chequear_calidad`
(`src/data_quality.py`) compares the bars with the NYSE calendar. The calendar for 2026–2027 is a
table in the module (holidays and the 13:00 early closes of 2026-11-27, 2026-12-24 and
2027-11-26), checked against `exchange_calendars` XNYS in the unit tests. For each session it
expects one bar per minute from 09:30 to the minute before the close: 390 bars, or 210 on an
early-close day.

| Severity | Problem |
|----------|---------|
| ERROR | Missing session; missing minutes; duplicated timestamps; OHLC inconsistency (`low > min(open, close)` or `high < max(open, close)`); missing or non-positive price; bars on a non-session day |
| INFO | Overnight gap above ±15 % on a date in `EVENTOS_MERCADO_CONOCIDOS`, a real market event confirmed against the source (`GAP_EVENTO_CONOCIDO`, v3.8, D-037; 2026-11-23). Reported, never cleaned |
| WARN | Missing session listed in `DQ_SESIONES_CONOCIDAS` (empty since v3.6); bars outside the session hours; zero-range bars (high = low) with volume; isolated prints of the D-017 type (repaired in the next step); **overnight gap** above ±15 % (`GAP_OVERNIGHT`, simple return from the previous NYSE session's last close to the 09:30 open, v3.7); **extreme volume**, a bar above 50 × its session's median volume except 09:30 (`VOLUMEN_EXTREMO`, v3.7) |

Any ERROR stops the notebook unless `DQ_PERMITIR_ERRORES = True`. The per-day table and the list
of problems are saved as `calidad_datos.csv` and `calidad_incidencias.csv`. The same check runs
from the command line for every ticker in the table (`python scripts/check_data_quality.py`). It
checks up to the last *completed* session, because the database is filled during the day, writes
`logs/data_quality.log` and `logs/data_quality_<TICKER>.csv`, and exits with code 1 on any ERROR so
that a scheduled run can raise an alert.

**No check modifies prices (D-037).** Real extreme events stay in the data. The only price repair is
D-017 below, which acts within the day and never touches an overnight gap (unit test).

**Extreme volumes (D-032).** The vendor writes the day's cumulative volume into some bars (F-019).
After G-07 those volumes (`volumen_extremo`: > 50 × the session median, 09:30 exempt) are set to
NaN. The model does not use volume; only G-07's zero-range check and the opening table do.

**Bad-tick repair (D-017).** `limpiar_ticks` scans each day's close-to-close log returns. A bar
with |r_t| > 5 % that reverts within 1–2 minutes (`|ln(C_{t+k}/C_{t−1})| < 0.25·|r_t|`) is an
isolated print. Its O/H/L/C values that sit more than 2.5 % from the previous close are replaced
by that close (forward fill), and H/L are recomputed. Persistent jumps are left alone. The repair
is idempotent; the report is saved as `ticks_reparados.csv`. RUN-004 repaired one bar.

**Returns.** `r_t = 100 · ln(C_t / C_{t−1})`. Returns across a time gap of more than 5 minutes
are dropped (`retornos_sin_gaps`). This removes the overnight return from the series, while the
variance recursion still runs continuously from one day's 15:59 to the next day's 09:31.

**Overnight gap (M-03).** `gap_d = 100 · ln(O_{09:30, d} / C_{15:59, d−1})` in %, known at the
forecast origin. It is NaN on the first day and when the previous session in the database is not
the previous NYSE business day (`np.busday_count` with the 2026–2027 NYSE holidays). In RUN-004 that
happens on 10-21 and 10-30. The covariate is `x_d = ln(1 + |gap_d|)`, which compresses a
+28 % gap to 3.4 and a 1 % gap to 0.7.

## 4. Forecast design

**Walk-forward.** For each test day *d* (the 3rd day onward: 22 days in RUN-004):

1. Fit the volatility model on the returns of the **2 previous sessions** (about 780 returns;
   `N_TRAIN_DIAS_STATS = 2`). One fit per test day.
2. Filter σ_t forward through the test day with the parameters fixed (`arch_model(...).fix()`),
   so the test day is never used for estimation.
3. Fit the opening layer on the standardized residuals of **all** days before *d* (§ 6).
4. Produce two kinds of forecast (D-008):
   - **D-008b, 1-step.** One forecast per minute of the test day (389 origins: every 1-minute return from 09:31 to 15:59). The PIT is exact
     (§ 8). 8,558 observations over 22 days.
   - **D-008a, cumulative.** Origins every 15 minutes (`ORIGIN_FREQ`, 24 per day, the first at
     09:30). For h = 1…30, the target is `ln(P_{o+h} / P_o)`, plus the high and low of each
     minute. Monte Carlo with 10,000 paths. 528 origins × 30 horizons = 15,840 observations.

**Single-day visual backtest.** The same model on the 1,170 bars before the last 09:30 of the
sample, forecasting 09:31–09:35. It is a picture, not evidence: 5 overlapping observations.

## 5. Volatility model

`ajustar` fits, with `arch`:

| Part | Specification |
|------|---------------|
| Mean | **Zero** (`mean="Zero"`, D-014) |
| Variance | **EGARCH(1,1) with asymmetry**: `ln σ²_t = ω + α(\|e_{t−1}\| − E\|e\|) + γ e_{t−1} + β ln σ²_{t−1}` |
| Innovations | **Student-t** with ν estimated (main). Alternatives: Normal; FHS (§ 7) |
| Estimation | Maximum likelihood, robust (sandwich) standard errors |
| Fallback | GARCH(1,1) when EGARCH gives α ≤ 0 or γ ≥ 0, the leverage sign rule of D-004 (RUN-004: GARCH on 8 of 22 days for t) |

The returns fed to the fit still contain the opening rise in volatility. The EGARCH absorbs part
of it through its recursion. The opening layer models only what is left, on the standardized
residuals (D-012).

RUN-004 medians over 22 windows: ν = 8.98 (range 5.62–11.47). The last window (train ending
2026-11-24): ω = −0.035, α = 0.157, γ = −0.021, β = 0.988, ν = 7.05.

## 5b. M-04 base: EGARCH-X with the Parkinson range (D-023, 1-step only)

The close-to-close return uses one number per bar. The bar's high and low carry more information
about the variance. The Parkinson measure of bar t, in the same units as r²,

```
P_t = (100 · ln(H_t / L_t))² / (4 ln 2)
```

has, for a driftless Brownian motion, the same mean as r² and about one fifth of its variance.
The variant `t-PK` adds the previous bar's range to the EGARCH recursion:

```
ln σ²_t = ω + α(|e_{t−1}| − √(2/π)) + γ e_{t−1} + β ln σ²_{t−1} + δ · x_{t−1}
e_t = r_t / σ_t,      x_t = ln(P_t / σ²_t)
```

`x_t` is the bar's range relative to the variance the filter expected. It is stationary even
though σ²_t is not, so β stays the persistence. A zero-range bar (high = low; 10 NVDA bars) has no
log and gets `x = 0`, i.e. "as expected".

| Part | Specification |
|------|---------------|
| Mean, innovations | Zero, Student-t (as `t`) |
| Estimation | Own maximum likelihood (`ajustar_egarch_x`, SLSQP), because `arch` has no variance regressors (D-015). Started from the `arch` EGARCH fit. Robust (sandwich) standard errors from numerical derivatives |
| Filter | `filtro_egarch_x`. With δ = 0 it is `arch`'s EGARCH recursion: a unit test pins σ_t and the log-likelihood to 1e-9 |
| Constraints | `α ≥ \|γ\|`, `δ ∈ [0, 1.5]`, `\|β − δ\| < 1`, β ∈ (−1, 1), ν > 2.05 |
| Fallback | None: always EGARCH. The constraints take the role of the sign rule of D-004 |
| Opening layer | The same expanding layer with the gap (§ 6), fitted on this filter's residuals |
| Forecasts | **1-step only** (D-008b). No cumulative or high/low forecasts |
| Control | `t-E0`: same engine and constraints with δ = 0. It separates the effect of the range from the change of engine (no GARCH fallback, `α ≥ \|γ\|`) |

**Why the constraints.** Both came out of the synthetic gate, before any real-data run. With the
range in the equation the MLE prefers α < 0. The news impact `α|e| + γe` is then unbounded below:
a shock that σ underestimates lowers σ, which makes the next |e| larger, and the filter collapses
(σ → 10⁻¹⁰) once it runs outside the estimation window. `α ≥ |γ|` keeps the news impact
non-negative in both directions. The filter can also be written as
`ln σ²_{t+1} = … + (β − δ) ln σ²_t + δ ln P_t`, so with δ < 0 the effective coefficient β − δ
exceeds 1 and σ diverges. δ ≥ 0 is also the economic sign: a larger range cannot lower the
variance, like C ≥ 0 for the gap.

**Why 1-step only.** A multi-step forecast needs the future ranges. The bridge can simulate them
(§ 9), but its ranges come from a noise-free diffusion with 20 sub-steps, while δ is estimated on
observed ranges, which include bid-ask bounce and zero-range bars (L-006, M-06). Feeding one into a
recursion fitted on the other would mix two different variables. The next step is a measurement
equation for the range (Realized EGARCH; Hansen & Huang, 2016), which also gives a model for
simulating it.

**Diagnostic.** Before the model, `diagnostico_parkinson` asks whether the previous bar's range
predicts the production model's out-of-sample |z_t|: OLS of `|z_t|` on
`ln(P_{t−1} / (σ_{t−1} f_{t−1})²)` and `|z_{t−1}|` within each day, with standard errors clustered
by day. If the model already used the previous bar well, both slopes would be zero.

## 5c. M-04 full: Realized EGARCH (D-028, multi-step)

The EGARCH-X of § 5b uses the range only as a regressor, so it cannot forecast beyond one step.
The Realized EGARCH (Hansen & Huang, 2016; the Realized GARCH of Hansen, Huang & Shek, 2012, with
an EGARCH variance equation) adds a **measurement equation** that models the range itself:

```
r_t     = √h_t · e_t
ln h_t  = ω + β ln h_{t−1} + α(|e_{t−1}| − √(2/π)) + γ e_{t−1} + κ u_{t−1}        (variance)
ln P*_t = ξ + φ ln h_t + δ ln(1 + e_t²) + λ g(m_t) + u_t,   u_t ~ N(0, σ_u²)     (measurement)
```

`u_t` is the range surprise: how much larger the bar's range was than the variance and the
return's own size predict. κ is how much of that surprise feeds the next variance. With κ = 0 the
variance part is exactly `arch`'s EGARCH (a unit test pins σ_t to 1e-9) and the two equations
separate. The variant is `t-REG`.

| Part | Specification |
|------|---------------|
| Range measure | `P*_t = (100 ln(H*_t / L*_t))² / (4 ln 2)` with `H* = max(H_t, C_{t−1})`, `L* = min(L_t, C_{t−1})` within the day (`parkinson_cc`). The range then covers the same interval as the close-to-close return, so `range* ≥ \|r_t\|` always. With the plain high/low range, 0.7 % of NVDA bars have \|r\| above the range (jumps between the previous close and the open), and those bars gave measurement residuals with skewness −4; with `P*` the skewness is +0.2 (training windows, F-018). The first bar of the day uses H/L only |
| Measurement function | `δ ln(1 + e²)` instead of Hansen & Huang's `δ₁ e + δ₂(e² − 1)`: the range is symmetric in the sign of the return (no δ₁), and with Student-t returns a quadratic term grows too fast. As h → 0 the measurement residual is `u ≈ ln P* − (φ − δ) ln h`, so with φ ≥ δ the range pushes the variance back up and the filter cannot collapse (the failure mode of § 5b) |
| Opening term | `g(m) = exp(−0.3 (m − 1))` for m = 1..30, 0 after. The opening bars have wider ranges than the filter's h predicts (the filter sees the raw shock, the opening layer comes later). λ absorbs that, so u has mean zero at the open. B = 0.3 is fixed (the median opening-layer B of RUN-005), so λ is the only extra parameter |
| Zero-range bars | `u_t = 0` and no measurement likelihood for that bar |
| Estimation | Joint maximum likelihood of both equations (`ajustar_regarch`, SLSQP), 11 parameters on the 2-day window. Starts: the `arch` EGARCH-t fit with κ = 0 and the measurement equation by OLS (the exact MLE at κ = 0), and the same with κ = 0.15. Robust (sandwich) standard errors |
| Constraints | `α ≥ \|γ\|` (the return's news impact in simulated paths is non-negative, as in § 5b); `κ ∈ [0, 1.5]` (a larger range surprise cannot lower the variance); `0 ≤ δ ≤ φ` (no collapse, above); `β − κφ > −1` (persistence of the filter with the range observed); `σ_u ∈ [0.01, 5]`; ν > 2.05 |
| Opening layer | The same expanding layer with the gap (§ 6), fitted on this filter's residuals |
| Forecasts | 1-step and multi-step (D-008a). The simulator (`simular_regarch`) draws `e ~ t(ν̂)` and `u = max(σ̂_u ε, floor)`, ε ~ N(0, 1), where the floor is the physical lower bound `ln P* ≥ ln h + ln e² − ln(4 ln 2)` given the simulated return. High/low come from the same bridge as production |

**Controls (v3.7, D-034).** `t-R0` uses the same engine, filter, opening layer and simulator
with κ = 0 and the variance estimated from the returns likelihood alone (`sin_rango=True`). Fixing
κ = 0 is not enough, because the measurement equation still informs ω, α and β through φ ln h and
e = r/√h. `t-REG` − `t-R0` is the gain from the range given the engine; `t-R0` − `t` is the
engine (own MLE with α ≥ |γ|, no GARCH fallback). `t-REG-sinGap` is `t-REG` on the production
layer. All three comparisons are secondary.

**Why it can replace the shock with the range.** In reduced form, with the range observed, the
next log variance responds to the return through `α(|e| − c) − κδ ln(1 + e²) + γe`. That can be
negative for moderate |e| although α ≥ |γ|, which is what the EGARCH-X wanted when its α sat on
the bound in 19/22 windows (F-015). In the simulated paths the response is `α(|e| − c) + γe + κu`
with u drawn independently, so it stays bounded.

**Synthetic DGP.** `generar_sintetico_reg` draws the bars one by one from the same equations, in
code independent of the filter and the simulator: `u` is floored as in the simulator, the bar's
range is `√(4 ln 2 · P)`, `O_t = C_{t−1}`, and the excess of the range over |r| is split at random
above and below. The parameters are the medians of the real training fits (9 windows, before any
out-of-sample result): (ω, α, γ, β, κ, ξ, φ, δ, λ, σ_u) = (−0.070, 0.128, −0.006, 0.987, 0.16,
−0.81, 1.00, 0.99, 0.56, 0.49), ν = 8.4.

## 6. Opening layer (D-012, D-015, D-016)

The opening minutes are scaled by a **volatility** factor:

```
σ_open(d, m) = σ_EGARCH(d, m) · f_d(m)
f_d(m) = 1 + (A + C · x_d) · exp(−B · (m − 1)),   m = 1…30 (09:31–10:00)
f_d(m) = 1                                        for m = 0 and m > 30
```

- **A** is the excess opening volatility on a day with no gap, **B** the decay per minute and
  **C** the extra amplitude per unit of `x_d = ln(1 + |gap_d|)`.

**Estimation.** `ajustar_apertura` runs least squares of `|z_{d,m}| / mean|z|` on f_d(m) over
all day × minute observations of the pool, where `z = ε / σ` are the residuals standardized by
the current window's EGARCH.

- **Expanding pool (D-016).** The pool is every day before the test day, not just the 2 training
  days. All past days are re-filtered with the current window's parameters. The EGARCH itself
  stays on the rolling 2-day window: the long sample is used only for the opening shape.
- **Bounds.** A, C ∈ [0, 10], B ∈ [0.01, 3]. C ≥ 0 because a bigger gap cannot lower the
  variance. The v3.3 bound A ≤ 3 was binding (D-016).
- **C is fitted only when the pool holds at least 5 days with a gap.** Otherwise C = 0, and A
  and B use all days. With the gap on, only days with a finite gap enter the fit.
- **Missing gap on a test day.** The test day's x is replaced by the pool median.
- **Fallback.** If the pool is too small, the fixed default factor (2 → 1 over 10 minutes) is
  used. This never happened in RUN-004.

**Why not `arch_model(..., x=gap)`.** In `arch` 8.0 the exogenous `x` enters only the **mean**
(ARX / LS models), not the variance, and there is no EGARCH-X. A variance regressor would need a
custom likelihood. The multiplicative opening factor gives the same economic content: the
overnight gap raises the opening variance. Because the simulator feeds the factor into the
recursion (§ 9), the gap also raises the variance after 10:00 (D-015).

**Production (v3.7, D-033).** The gap is dropped from production: the production variant is
`t-sinGap` (C = 0, A and B fitted as above), and the single-day forecast uses it. `t` (with the
gap) keeps running because the comparisons registered in D-023 and D-028 are defined against it,
and because it gives the M-03 test (F-017).

**Identification (F-013 e).** Without the gap, the expanding fit is stable: A 2.4–4.1, B
0.23–0.39 after the first 3 windows. With the gap, x_d varies little on most days (0.4–1.5), so
A and C trade off. The data identify the total amplitude `A + C·x_d`, not the split.

## 7. Innovations

| Name | Fit | Simulation draws | 1-step PIT |
|------|-----|------------------|------------|
| **t** (main) | Student-t ML, ν estimated | `t_ν · √((ν−2)/ν)` (unit variance) | t CDF |
| Normal | Gaussian ML | N(0, 1) | Φ |
| FHS | Gaussian QML | Bootstrap of the training residuals `z = ε / (σ·f)`, first 10 dropped (burn-in) | Mid-rank ECDF of the same pool |

The FHS pool is **not centred**. Over a trending window its mean is not zero, so FHS draws carry
the training drift (F-012).

## 8. PIT

- **1-step (exact).** `u = F((r_t − μ_t) / (σ_t · f_t))` with μ_t = 0, F = the innovation CDF.
  No simulation is involved.
- **Cumulative, high, low (empirical).** `u = (#{sims < y} + #{sims ≤ y}) / (2n)`, the mid-rank
  percentile of the realized value among the 10,000 simulated values.
- **Hit.** The realized value is outside the central 95 % interval: `u < 0.025` or `u > 0.975`.
  The lower and upper tails are reported separately (`hit_lo`, `hit_hi`).
- **Log score (v3.5).** Each 1-step forecast also stores `ls = ln p(r_t | F_{t−1})`, the
  predictive log-density of the realized return (Student-t or Normal with scale σ_t·f_t). It is a
  strictly proper scoring rule (Gneiting & Raftery, 2007): it ranks models, which the PIT tests
  cannot do. FHS has no closed-form density, so its `ls` is missing.

## 9. Path simulation (D-013)

`simular_trayectorias` reproduces the `arch` recursion itself instead of calling
`res.forecast(method="simulation")`, so that the opening factor enters correctly:

```
ε_t = σ_t · f_t · e_t,       r_t = ε_t                   (zero mean)
ln σ²_{t+1} = ω + α(|ε_t/σ_t| − √(2/π)) + γ ε_t/σ_t + β ln σ²_t
```

The shock that feeds the recursion is `ε_t / σ_t = f_t · e_t`, the same thing the `arch` filter
sees on real returns, which also carry the opening rise. A unit test checks that `arch`
re-filtering a simulated path returns σ_t and the residuals to 1e-9.

**High and low.** Within each minute, a Brownian bridge with 20 sub-steps is pinned to the
simulated open→close log return, with diffusion `σ_t · f_t` (I-03). Minutes are chained (open =
previous close). Known bias: a discrete 20-step bridge understates the true extremes of a
continuous path, which shows up at h = 1 (R-06, M-05).

## 10. Tests

| Test | What it checks | Notes |
|------|----------------|-------|
| **Kupiec POF** | Hit rate = 5 % | Computed in logs (I-04a) |
| **Christoffersen IND** | Hits independent (first-order Markov) | Overlapping cumulative origins violate its assumption (R-09) |
| **KS** vs Uniform(0,1) | The whole PIT distribution | The main test for the shape |
| **Holm** | 30 horizons tested at once | Applied to the Kupiec and KS p-values of D-008a (E-07) |
| Per-day Kupiec | Stability | "⚠️ inestable" when more than 20 % of days reject at 5 % |

They are reported for D-008b by segment (all; opening m ≤ 30; rest) and by opening block (m =
1, 2–3, 4–10, 11–30), and for D-008a per horizon for close, high and low.

**Benchmark.** Constant σ (standard deviation of the training returns, √h scaling), E-05a.

**Model comparison (v3.5, E-06).** Two models are compared on the same minutes with the
Diebold-Mariano test on the **daily mean log-score difference** (one number per test day, 22 in
RUN-005). The variance is Newey-West with lag ⌊n^{1/3}⌋ (2 for 22 days), with the Harvey,
Leybourne & Newbold small-sample correction and a t_{n−1} reference; the test is two-sided. A
unit test checks its size (about 5 % with n = 22). This is the decision rule for M-04 (D-023)
and, at 60+ days, for M-03.

**Multi-step log score (v3.6, D-028).** For each cumulative origin and horizon, `ls_cum` is the
log of the predictive density of the realized cumulative return. Given simulated path i up to
step h − 1, the cumulative return at h is `loc_{h,i} + s_{h,i}·e` with e from the innovation
distribution, so the predictive density is the mixture
`p(y) = (1/n) Σ_i f((y − loc_{h,i}) / s_{h,i}) / s_{h,i}` over the 10,000 paths
(`log_score_mezcla`). It is exact up to Monte Carlo error, with no kernel or bandwidth; at h = 1 it
equals the 1-step log score (unit test). FHS has no density, so it is NaN there. M-04 full is
compared with the daily mean of `ls_cum` over a set of origins and h = 1..30, with the same DM
test. **D-028:** primary = the origins from 10:00 to 15:15; the 09:30 origin may not be
significantly worse; 1-step Kupiec and cumulative-close guards; runtime at most 2× `t`;
provisional below 60 test days. The segment was chosen with a synthetic power study before the
real-data run (`scripts/m04_potencia_regarch.py`, 8 seeds × 60 days): power 4/8 at 25 days and
7/8 at 60 for 10:00–15:15, 2/8 and 4/8 for 12:00–13:00 alone, 0/8 for the 09:30 origin.
D-028 is read as an adoption rule only (D-036): it decides whether `t-REG` forecasts better, not
why, because on a DGP with no range term in the variance it also "wins" (F-018 addendum). The
oracle diagnostic of D-036 (`scripts/d035_d036_alineado.py`) compares it with the true parameters.

**Synthetic gate (G-04, blocking since v3.5, D-024).** Before any real-data walk-forward, the
same code runs on synthetic bars with the real calendar:

| Run | Data-generating process | Fit | Passes if |
|-----|-------------------------|-----|-----------|
| GATE-t, GATE-FHS | Zero-mean EGARCH-t (ν = 6), opening layer A = 1.5, B = 0.25, C = 1, gaps 2 %·t(3), seed 342. From v3.9 drawn bar by bar with the opening factor inside the variance recursion, as the filter and the simulator see it (`generar_sintetico_produccion`, `GATE_DGP_ALINEADO = True`, D-035, D-039). Until v3.8 it was drawn by `arch`'s simulator with the factor applied outside the recursion; that DGP's opening KS rejects in 19–29 % of seeds at 25 days (F-020 f) | `t`, `FHS` | cumulative close/high/low KS p > 0.05 (Holm). Their 1-step KS values are reported but decide in GATE-MS |
| GATE-MS (v3.9, D-039) | the same DGP with 10 fixed seeds, 2001–2010 | `t`, `FHS`, 1-step walk-forward only (`src/gate.py`, parallel processes) | for each variant, the 1-step KS of the opening and of all minutes rejects (p < 0.05) in at most 2 of the 10 seeds. At nominal size the gate stops by chance with probability 1.2 % per check |
| DIAG-sinGap | same | `t` without the gap | diagnostic only |
| GATE-PK | EGARCH-X-t with the Parkinson range (`generar_sintetico_x`, bar by bar through the bridge), (ω, α, γ, β, δ) = (−0.028, 0.02, −0.01, 0.983, 0.13), ν = 10: the medians of the real training fits | `t-PK` | 1-step KS p > 0.05 (all, opening) and median δ̂ within 0.5–1.5 × 0.13 |
| NULL-PK | the GATE-t data (no range effect) | `t-PK` | 1-step KS p > 0.05 and \|t_δ\| > 1.96 in ≤ 20 % of the windows |
| POWER-PK | the GATE-PK data | `t-PK` vs `t` | DM on the log score favours `t-PK` with p < 0.05 |
| DIAG-PK | the GATE-PK data | `t` | diagnostic: do the PIT tests notice that δ is missing? |
| GATE-REG | Realized EGARCH-t (`generar_sintetico_reg`, § 5c), the training medians, same opening and gaps | `t-REG` | 1-step KS p > 0.05 (all, opening), cumulative-close KS p > 0.05 (Holm), median κ̂ within 0.5–1.5 × 0.16 |
| NULL-REG | the GATE-t data | `t-REG` | 1-step and cumulative-close KS p > 0.05 |
| DIAG-REG, POWER-REG, SIZE-REG | the GATE-REG / GATE-t data | `t`; `t-REG` vs `t` | informative (D-030): the D-028 DM on 25 synthetic days, `t-REG` high/low PITs, share of NULL-REG windows with t_κ > 1.96 |

If any check fails, cell 4b raises and the notebook stops (`PERMITIR_GATE_FALLIDO` overrides it,
and the real results are then marked as not conclusive). The table is saved as
`gate_sintetico.csv`. `tests/test_gate_sintetico.py` runs a reduced gate without the database (10
synthetic sessions, 1,000 paths, origins every 60 minutes, thresholds at 1 %) in about a minute.

**Sensitivity.** The 1-step opening is recomputed under six opening layers: rolling vs
expanding, A ≤ 3 vs 10, with and without the gap, and the 09:30 bar range as the covariate
instead of the gap.

**Variants in one run.** `t` (reference of the registered rules), `FHS`, `Normal`, `t-sinGap`
(C = 0; production since v3.7), `t-rolling` (the v3.3 layer), `t-REG` (§ 5c) and, since v3.7,
`t-R0` and `t-REG-sinGap` (D-034), all with 1-step and cumulative forecasts; `t-PK` and `t-E0` (§ 5b) with 1-step
forecasts only. Everything else is identical, so differences are attributable.

## 11. Outputs and reproducibility

Each run writes to `results/RUN-xxx/`:

- per-variant tables: `{variant}_close/high/low.csv`, `_1step.csv`, `_wf_log.csv`;
- comparison tables: `comparacion_F013.csv`, `apertura_por_tramo.csv`,
  `apertura_0931_por_dia.csv`, `parametros_capa.csv`, `sensibilidad_capa_apertura.csv`;
- synthetic-run tables and figures, and `gate_sintetico.csv` (every gate check, § 10);
- G-07: `calidad_datos.csv` (one row per session) and `calidad_incidencias.csv`;
- M-04: `m04_diagnostico.csv`, `m04_1step.csv`, `m04_dm.csv`, `m04_parametros.csv`,
  `t-PK_wf_log.csv`, `t-E0_wf_log.csv`, `m04_parkinson.png`;
- M-04 full (v3.6): `m04full_dm_multipaso.csv`, `m04full_dm_por_h.csv`, `m04full_ls_por_dia.csv`,
  `m04full_dm_1step.csv`, `m04full_calibracion.csv`, `m04full_parametros.csv`,
  `m04full_regla_D028.csv`, `m04full_potencia*.csv` (power study), `t-REG_*.csv`,
  `gate_informativo.csv`, `m04full_realized_egarch.png`;
- full-sample baseline (v3.6): `m03_dm_apertura.csv`, `m03_m1.csv`, `linea_base_vs_run005.csv`
  (v3.7: `linea_base_vs_run-006.csv`);
- D-034 (v3.7): `m04full_dm_d034.csv`; the size and power study of `scripts/d034_controles.py`
  writes `d034_tamano*.csv`, `d034_potencia_r0*.csv` and `d034_real*.csv`;
- `run_info.txt`: SHA-256 of the code cells and `src/data_quality.py` (from v3.8: all of `src/*.py`), data range, variants,
  walk-forward times and the pass/fail criteria. RUN-005 checked that its production tables equal
  RUN-004's (D-025); RUN-006 checks that its test days before the back-fill reproduce RUN-005's
  per-day fits (D-029). From v3.7 the test days whose data equal RUN-006's (dates before
  `REPRO_HASTA`) must reproduce RUN-006's per-day fits exactly.

**Code layout (G-01, v3.8, D-038).** The library lives in `src/`; the notebook keeps the configuration,
the orchestration, the tables and the figures.

| Module | Contents |
|--------|----------|
| `src/data.py` | `cargar_barras` (PostgreSQL, `.env`), `preparar_barras` (session hours, extreme volumes, D-017 repair), returns without gaps, overnight gap, opening covariate, Parkinson ranges |
| `src/data_quality.py` | G-07 (§ 3) and the NYSE calendar |
| `src/models.py` | arch EGARCH/GARCH wrappers, the opening layer, the EGARCH-X, the Realized EGARCH |
| `src/simulate.py` | innovations, the path simulators (D-013, D-028) and the Brownian bridge |
| `src/evaluate.py` | PIT, Kupiec, Christoffersen, KS with Holm, 1-step and multi-step log scores, Diebold-Mariano, per-day differences |
| `src/synthetic.py` | the gate's generators |
| `src/walkforward.py` | `walk_forward` |
| `src/gate.py` | GATE-MS: the 10-seed 1-step checks and their stop rule (v3.9, D-039) |
| `src/production.py` | the production forecast tool (v3.9, D-040, § 14) |
| `src/shadow.py` | shadow production: live forecast, end-of-day scoring, health (v3.10, D-041, § 15; imported directly, not through `src.lib`) |
| `src/lib.py` | re-exports everything: `from src.lib import *` in the notebook, `vars(src.lib)` in tests and scripts |

The functions were moved, not rewritten: their bytecode, constants and defaults equal those of the
former lib cell, and `scripts/reproducir_run006.py` recomputes every library output of RUN-006 and
compares the files byte for byte. `tests/` checks the library without a database:
`python -m pytest tests -q`.

## 12. Configuration reference (v3.9)

| Constant | Value | Meaning |
|----------|-------|---------|
| `TICKER` | `"NVDA"` | Symbol |
| `FECHA_FIN` | `None` | Last completed session (D-029); a date caps the sample (RUN-005: 2026-11-25) |
| `RUN_ID` | `"RUN-007"` | Output folder |
| `PRODUCCION` | `"t-sinGap"` | Production variant (D-033); used by the single-day forecast |
| `SEED` | 42 | RNG seed |
| `N_TRAIN_DIAS_STATS` | 2 | EGARCH training days per walk-forward step |
| `HORIZONTE_STATS` | 30 | Horizons of the cumulative forecast |
| `ORIGIN_FREQ` | `"15min"` | Spacing of cumulative origins |
| `N_SIM_WF` / `N_SIMULACIONES` | 10,000 | Monte Carlo paths |
| `N_SUB` | 20 | Bridge sub-steps per minute |
| `N_OPEN` | 30 | Minutes covered by the opening layer |
| `U_VENTANA` | `"expanding"` | Opening-layer pool |
| `X_OPEN` | `"gap"` | Opening covariate of `t`, `t-REG` and the other gap variants (`None`, `"gap"`, `"rango"`); production uses `None` |
| `A_MAX`, `C_MAX` | 10, 10 | Numerical bounds of the opening layer |
| `MIN_DIAS_X` | 5 | Days with a gap needed to fit C |
| `TICK_UMBRAL_PCT`, `TICK_VENTANA` | 5.0, 2 | Isolated-print threshold (%) and reversion window (min) |
| `DQ_SESIONES_CONOCIDAS` | empty | Missing sessions reported as WARN instead of ERROR (G-07; RUN-005: 2026-10-28, 10-29) |
| `DQ_PERMITIR_ERRORES` | `False` | Continue despite data-quality errors |
| `DQ_UMBRAL_GAP_PCT`, `DQ_FACTOR_VOLUMEN` | 15.0, 50.0 | G-07 overnight-gap threshold (%) and extreme-volume factor (D-032) |
| `PERMITIR_GATE_FALLIDO` | `False` | Continue despite a failed synthetic gate |
| `GATE_DGP_ALINEADO` | `True` | `True` = the aligned gate DGP of D-035 with GATE-MS (D-039); `False` = the RUN-006 gate, without GATE-MS |
| `GATE_SEMILLAS`, `GATE_MAX_RECHAZOS` | 2001–2010, 2 | GATE-MS seeds and stop rule (D-039; the notebook asserts these values) |
| `GATE_N_JOBS` | min(7, cores − 1) | Processes for GATE-MS |
| `VARIANTES_1STEP` | `t-PK`, `t-E0` | M-04 base variants (1-step only) |
| `ORIGENES_APERTURA`, `ORIGENES_INTRADIA` | [0]; 30, 45, …, 345 | Origin sets of the D-028 rule |
| `COSTO_MAX_D028` | 2.0 | Maximum runtime of `t-REG` relative to `t` |
| `COMP_D034` | (`t-REG`, `t-R0`), (`t-R0`, `t`), (`t-REG-sinGap`, `t-sinGap`) | Secondary comparisons (D-034) |
| `REF_RUN`, `REPRO_HASTA` | `"RUN-006"`, `"2026-11-28"` | Reference run and first date whose data may differ from it |
| `ALPHA_CI` | 0.95 | Interval coverage |
| `FAIL_THRESHOLD` | 0.20 | Share of rejecting days that flags "⚠️ inestable" |
| `VENTANA_TRAIN`, `HORIZONTE_TEST` | 1,170, 5 | Single-day visual backtest |

## 13. What this method does not do

- It does not forecast direction. With zero mean, the cumulative PIT is rejected over a strongly
  trending month while coverage stays correct (F-012).
- 25 test days are too few to establish the gap effect (L-009) or to give a binding verdict on
  the Realized EGARCH (power about one half, § 10). The binding check is the first run with 60+
  test days.
- The bars are vendor aggregates (L-006, L-008); no event calendar is used (L-007).
- The Parkinson EGARCH-X has no multi-step forecast (§ 5b, L-010). The Realized EGARCH has one
  (§ 5c), but its high/low paths still come from the production bridge, not from its own range
  model.

## 14. Production forecast tool (v3.9, D-040)

`scripts/run_production.py` forecasts the next 30 minutes of one ticker with the production model
`t-sinGap`, outside the notebook. All its logic is in `src/production.py`.

```
python scripts/run_production.py --ticker NVDA --date latest
python scripts/run_production.py --ticker NVDA --date 2026-11-23 --hora 09:30
```

**The model is the walk-forward's, for one day and one origin.**
- Fit: zero-mean EGARCH(1,1)-t (GARCH fallback, D-004) on the 2 complete sessions before the
  forecast session.
- Opening layer: A, B on the standardized residuals of all earlier sessions (expanding, no gap
  covariate).
- Filter: through the forecast session's bars up to the origin.
- Simulation: 10,000 paths with the opening factor inside the recursion and the 20-step bridge.

A unit test checks, for EGARCH and GARCH days and three origins, that the tool gives the simulator
the same inputs as `walk_forward`: parameters, A, B, first-step σ and factor. On real data, the
tool at 09:30 reproduces the RUN-006 `t-sinGap` log on all 25 test days
(`scripts/d040_aceptacion_real.py`, F-021).

**Origin.**
- `--hora auto` (default) uses the last bar while the session is in progress; the horizon is cut
  at the close.
- For a session with all its bars, `auto` takes the last origin with the full 30 minutes. This is
  a historical forecast, shown next to the realized bars with their PIT.
- If the session has closed but the database lacks its last bars, `auto` uses the last bar and
  says so.
- `--hora HH:MM` sets the origin bar.
- The model does not forecast across the close or the overnight gap, so a session has no forecast
  before its 09:30 bar exists.
- With `--date latest`, the tool warns when the database ends before the session that should
  already have bars (ingestion lag).

**No look-ahead.** Bars after the origin are dropped before the D-017 repair. G-07 checks the
sessions used for estimation, and an ERROR stops the tool unless `--permitir-errores` is given.

**Output.**
- Console: S0; then the median and the 90 % and 95 % intervals at h = 5, 15 and 30 for the close,
  the bar's high and low, and the running max and min since the origin; the run time.
- `results/PROD/reports/` and `results/PROD/figures/` (git-ignored, since v3.10): a CSV of
  per-minute percentiles (2.5 … 97.5) for the five series and a PNG fan chart.

**What is validated.** At the 95 % level, the close and the bar's high and low cover (F-017,
Kupiec-Holm 0/30). The 90 % intervals and the running max and min are not tested (L-020). The
model has zero mean: it forecasts volatility, not direction. Its median close can still differ
slightly from S0, through the EGARCH asymmetry (γ) and simulation noise.

## 15. Shadow production (v3.10, D-041)

Every NYSE session, the production tool forecasts NVDA live, and the forecast is scored once the
realized bars are in the database. The model, its configuration and the seed are those of § 14
and do not change during the shadow phase. The logic is in `src/shadow.py`; the scripts only parse
arguments and print.

**Forecast, 09:35 New York time:**
`python scripts/run_production.py --ticker NVDA --date latest --shadow --esperar-ny 09:35`.
- **Closed market.** If the day has no NYSE session (G-07 calendar), the run prints
  `[INFO] Mercado cerrado` and exits 0.
- **Data.** The data come from PostgreSQL only. A bar stamped t is used only after t + 1 minute,
  so a bar that is still forming is never used, even if the ingestion stored it.
- **Missing bars.** If today has no closed bar yet, the run retries every 60 s for 10 minutes. It
  then writes `[ERROR]` to `results/PROD/logs/shadow_errors.log` and exits 1.
- **Origin.** The origin is today's last closed bar, so the forecast is live. Only one shadow
  forecast is made per ticker and day; a later run says it exists and leaves it.
- **Files.** `reports/{T}_{fecha}_shadow_percentiles.csv` holds the per-minute percentiles.
  `_shadow_sims.npz` holds the 10,000 simulated close, high and low at h = 5, 15, 30, for the
  exact PIT. `_shadow_meta.json` holds the inputs (parameters, A, B, first-step σ, training days),
  the run time, the origin's delay and the code commit. The fan chart is
  `figures/{T}_{fecha}_shadow_abanico.png`.

**Scoring, 16:05 New York time:** `python scripts/update_logs.py --esperar-ny 16:05`.
- **Checks first.** If the day has no session: `[INFO] Mercado cerrado`, exit 0. If today's shadow
  forecast does not exist: `[ERROR]`.
- **Scoring.** Every shadow forecast without a row in `results/PROD/shadow_log.csv` is scored. It
  uses the PostgreSQL bars after the D-017 repair, as in the walk-forward. One row per ticker and
  day records the forecast's inputs, and S0 re-read from the database. A change in S0 is flagged
  `revision_S0` and logged as `[WARN]`, since it would mean a forming bar was stored.
- **Per cell.** For h ∈ {5, 15, 30} × {close, bar high, bar low}, the row also records P2.5, P5,
  P50, P95, P97.5, the realized value, the PIT (share of simulated values ≤ realized) and the 95 %
  miss.
- **Pending forecasts.** A forecast whose bars are not yet in the database stays pending (`[INFO]`).
  After 3 NYSE sessions it becomes `[ERROR]`.
- Exit 1 if an `[ERROR]` was written.

**Scheduling.** `scripts/instalar_tareas_shadow.ps1` registers two Windows tasks, Monday to Friday.
Both run `scripts/shadow_tarea.bat pronostico | evaluacion`, which appends stdout and stderr to
`results/PROD/logs/cron_YYYY-MM-DD.log`.
- The machine's clock has no daylight saving, and New York's does. Each task therefore starts at
  the earlier of the two local times that match the New York time (08:35 and 15:05 on this
  machine).
- `--esperar-ny` then waits until 09:35 or 16:05 New York time. Nothing has to change when New
  York changes its clock (2027-03-14).

**Health.** `python scripts/check_shadow_health.py` reads the files only. It reports:
- the last successful forecast, and the days and sessions since then;
- the pending forecasts;
- the errors and warnings in `shadow_errors.log`;
- the rows in `shadow_log.csv` and the estimated date of the 60th;
- the sessions accumulated for RUN-007.

**Reading at 60 rows (pre-registered in D-041).** For each of the 9 cells, the 95 % miss rate is
tested with Kupiec, with Holm over the 9 cells; the PIT KS is reported as information. The shadow
log is not RUN-007: RUN-007 is the notebook's walk-forward at 62 sessions (2027-01-20). The shadow
log reaches 60 rows on 2027-02-26 if no session is lost.

**Git.** The daily reports and figures are git-ignored. `shadow_log.csv` and `logs/` are
versioned, so the record can be audited.
