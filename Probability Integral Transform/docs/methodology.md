# Methodology — `modelo1.ipynb` (v3.5)

This document describes **what the notebook does in v3.5** (RUN-005, 2026-11-27), step by step.
v3.5 keeps the v3.4 production model unchanged and adds three things: an automatic data-quality
check (G-07, § 3), a first realized-volatility variant with the Parkinson range (M-04, § 5b) and a
synthetic gate that stops the pipeline when it fails (§ 10).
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
| WARN | Missing session listed in `DQ_SESIONES_CONOCIDAS` (NVDA: 2026-10-28, 10-29); bars outside the session hours; zero-range bars (high = low) with volume; isolated prints of the D-017 type (repaired in the next step) |

Any ERROR stops the notebook unless `DQ_PERMITIR_ERRORES = True`. The per-day table and the list
of problems are saved as `calidad_datos.csv` and `calidad_incidencias.csv`. The same check runs
from the command line for every ticker in the table (`python scripts/check_data_quality.py`). It
checks up to the last *completed* session, because the database is filled during the day, writes
`logs/data_quality.log` and `logs/data_quality_<TICKER>.csv`, and exits with code 1 on any ERROR so
that a scheduled run can raise an alert.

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

**Synthetic gate (G-04, blocking since v3.5, D-024).** Before any real-data walk-forward, the
same code runs on synthetic bars with the real calendar:

| Run | Data-generating process | Fit | Passes if |
|-----|-------------------------|-----|-----------|
| GATE-t, GATE-FHS | Zero-mean EGARCH-t (ν = 6) from `arch`'s simulator, opening layer A = 1.5, B = 0.25, C = 1, gaps 2 %·t(3) | `t`, `FHS` | 1-step and cumulative close/high/low KS p > 0.05 (Holm) |
| DIAG-sinGap | same | `t` without the gap | diagnostic only |
| GATE-PK | EGARCH-X-t with the Parkinson range (`generar_sintetico_x`, bar by bar through the bridge), (ω, α, γ, β, δ) = (−0.028, 0.02, −0.01, 0.983, 0.13), ν = 10: the medians of the real training fits | `t-PK` | 1-step KS p > 0.05 (all, opening) and median δ̂ within 0.5–1.5 × 0.13 |
| NULL-PK | the GATE-t data (no range effect) | `t-PK` | 1-step KS p > 0.05 and \|t_δ\| > 1.96 in ≤ 20 % of the windows |
| POWER-PK | the GATE-PK data | `t-PK` vs `t` | DM on the log score favours `t-PK` with p < 0.05 |
| DIAG-PK | the GATE-PK data | `t` | diagnostic: do the PIT tests notice that δ is missing? |

If any check fails, cell 4b raises and the notebook stops (`PERMITIR_GATE_FALLIDO` overrides it,
and the real results are then marked as not conclusive). The table is saved as
`gate_sintetico.csv`. `tests/test_gate_sintetico.py` runs a reduced gate without the database (10
synthetic sessions, 1,000 paths, origins every 60 minutes, thresholds at 1 %) in about a minute.

**Sensitivity.** The 1-step opening is recomputed under six opening layers: rolling vs
expanding, A ≤ 3 vs 10, with and without the gap, and the 09:30 bar range as the covariate
instead of the gap.

**Variants in one run.** `t` (main), `FHS`, `Normal`, `t-sinGap` (C = 0) and `t-rolling` (the
v3.3 layer), all with 1-step and cumulative forecasts; `t-PK` and `t-E0` (§ 5b) with 1-step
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
- `run_info.txt`: SHA-256 of the code cells and `src/data_quality.py`, data range, variants and
  the pass/fail criteria. RUN-005 also checks that its production tables equal RUN-004's (D-025).

The pure functions live in one notebook cell tagged `lib`; the data-quality check lives in
`src/data_quality.py` (the first module of G-01). `tests/` checks both without a database:
`python -m pytest tests -q`.

## 12. Configuration reference (v3.5)

| Constant | Value | Meaning |
|----------|-------|---------|
| `TICKER` | `"NVDA"` | Symbol |
| `FECHA_FIN` | `"2026-11-25"` | Last date used (D-025); `None` = last completed session |
| `RUN_ID` | `"RUN-005"` | Output folder |
| `SEED` | 42 | RNG seed |
| `N_TRAIN_DIAS_STATS` | 2 | EGARCH training days per walk-forward step |
| `HORIZONTE_STATS` | 30 | Horizons of the cumulative forecast |
| `ORIGIN_FREQ` | `"15min"` | Spacing of cumulative origins |
| `N_SIM_WF` / `N_SIMULACIONES` | 10,000 | Monte Carlo paths |
| `N_SUB` | 20 | Bridge sub-steps per minute |
| `N_OPEN` | 30 | Minutes covered by the opening layer |
| `U_VENTANA` | `"expanding"` | Opening-layer pool |
| `X_OPEN` | `"gap"` | Opening covariate (`None`, `"gap"`, `"rango"`) |
| `A_MAX`, `C_MAX` | 10, 10 | Numerical bounds of the opening layer |
| `MIN_DIAS_X` | 5 | Days with a gap needed to fit C |
| `TICK_UMBRAL_PCT`, `TICK_VENTANA` | 5.0, 2 | Isolated-print threshold (%) and reversion window (min) |
| `DQ_SESIONES_CONOCIDAS` | 2026-10-28, 2026-10-29 | Missing sessions reported as WARN (G-07) |
| `DQ_PERMITIR_ERRORES` | `False` | Continue despite data-quality errors |
| `PERMITIR_GATE_FALLIDO` | `False` | Continue despite a failed synthetic gate |
| `VARIANTES_1STEP` | `t-PK`, `t-E0` | M-04 variants (1-step only) |
| `ALPHA_CI` | 0.95 | Interval coverage |
| `FAIL_THRESHOLD` | 0.20 | Share of rejecting days that flags "⚠️ inestable" |
| `VENTANA_TRAIN`, `HORIZONTE_TEST` | 1,170, 5 | Single-day visual backtest |

## 13. What this method does not do

- It does not forecast direction. With zero mean, the cumulative PIT is rejected over a strongly
  trending month while coverage stays correct (F-012).
- 24 days are too few to establish the gap effect (L-009). Re-running at 60+ days is the next
  check.
- The bars are vendor aggregates (L-006, L-008); no event calendar is used (L-007).
- The Parkinson variant has no multi-step forecast yet (§ 5b, L-010), so it cannot replace the
  production model, whatever its 1-step result.
