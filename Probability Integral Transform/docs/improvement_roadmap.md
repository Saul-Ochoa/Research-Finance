# Improvement roadmap

Proposed changes to `modelo1.ipynb`, in priority order. IDs `R-xx` refer to
[`model_review.md`](model_review.md).

**Status (2026-11-30, v3.7).** Done: Phase 0 (I-01…I-05), E-01, E-05a, E-07 (Holm), the
rolling origins, G-03 (partial: `tests/`), G-04 (blocking since v3.5, D-024), M-02 (t and FHS,
D-011), an expanding-window parametric opening layer (a step toward M-01, D-016), **G-07**
(D-022; overnight-gap and extreme-volume checks since v3.7, D-032), the 1-step and multi-step log
score with Diebold-Mariano (part of E-04 and E-06) and **M-04** up to the Realized EGARCH with its
D-034 controls (D-023, D-028, D-031, D-034). **M-03 was dropped from production** (D-033). Model
search is paused until the 60-day run (user decision, 2026-11-30). G-01 has started with
`src/data_quality.py`. Everything else below is still *(planned)*. Results:
[`results.md`](results.md) F-005…F-019. Current priorities: see
[Priorities after v3.7](#priorities-after-v37-set-2026-11-30).

The order matters. Phase 0 makes the backtest produce valid numbers. Without it, no later model
change can be evaluated.

---

## Phase 0 — Make the evaluation valid (blocking)

| ID | Change | Fixes | Effort |
|----|--------|-------|--------|
| I-01 | Fix the U-shape window (minute-of-day integers) and the fallback length | R-01 | XS |
| I-02 | Use cumulative simulated returns (`cumsum`) when the target is `ln(P_h/S0)` | R-02 | XS |
| I-03 | Apply the factor as `σ × f` to the endpoint draws **and** the bridge, in both code paths, through one shared function | R-03, R-04 | S |
| I-04a | Kupiec in logs; per-horizon tests across days; stop when too many days fail | R-09, R-12, R-13 | S |

**Expected outcome:** the walk-forward returns about 22 days × 30 minutes of PITs. This is the
first real calibration result of the project.

## Phase 1 — Evaluation framework (the "PIT" in the project name)

| ID | Change | Notes |
|----|--------|-------|
| E-01 | **PIT histogram + uniformity tests:** Kolmogorov-Smirnov, Anderson-Darling or Cramér-von Mises on `u` | Per horizon and per variable (close/high/low) |
| E-02 | **Berkowitz (2001) LR test:** `z = Φ⁻¹(u)`, test whether the AR(1) has mean 0, variance 1 and ρ = 0 | Tests calibration and independence together and has more power than interval hits |
| E-03 | **Ljung-Box on (u − ½), (u − ½)², …** | Finds dependence in PITs, which signals a misspecified volatility |
| E-04 | **Proper scoring rules:** CRPS (from the samples), log score (KDE), pinball loss at 1/5/25/50/75/95/99 % | Lets models be ranked, not just accepted or rejected |
| E-05 | **Benchmarks:** (a) constant σ from the last N days; (b) EWMA λ=0.94 per minute; (c) GARCH without U-shape; (d) historical simulation of same-minute returns | A model has to beat these to be worth anything |
| E-06 | **Diebold-Mariano / Giacomini-White tests** on CRPS differences across days | Statistical significance of improvements |
| E-07 | **Multi-horizon calibration:** Rossi & Sekhposyan (2019) or per-h tests with Bonferroni or Holm corrections | Overlapping horizons (R-09) |
| E-08 | **Coverage curves:** empirical vs nominal coverage at 50/80/90/95/99 % | A quick visual of tail shape |

**More observations.** Today's design gives one origin per day. Add rolling origins (for example
every 15 minutes, or every minute for 1-step forecasts). This takes the sample from about 22 to
several thousand PITs and allows calibration tests by time of day. Add more tickers (SPY, other
large caps) to separate model behavior from NVDA-specific effects.

## Phase 2 — Model improvements

Listed from highest to lowest expected value for the effort.

### M-01 — Multiplicative intraday-seasonality GARCH (Engle & Sokalska, 2012)

`r_{t,i} = σ_t · s_i · g_{t,i} · ε_{t,i}`. Here `s_i` is the diurnal profile, estimated on **all
past days** available (not 3) and smoothed with a Fourier flexible form (Andersen & Bollerslev,
1997) or a kernel. The GARCH `g` is fitted on the **deseasonalized** returns `r/s_i`. This
replaces the ad-hoc U-shape and fixes R-03, R-04 and R-08 by construction.

### M-02 — Fat-tailed innovations / filtered historical simulation

- Quick: `dist="t"` or `"skewt"` in `arch_model`.
- Better: **FHS** (Barone-Adesi et al., 1999). Bootstrap standardized residuals `z` from the
  training window to build the paths. The tails are then empirical, with no parametric assumption.
  Fixes R-05.

### M-03 — Use the opening information

Condition the opening variance on information known at 09:30:

- the overnight return `|ln(O_{09:30}/C_{15:59, t−1})|` as an exogenous variance regressor (or a
  separate overnight variance component);
- the 09:30 bar's Parkinson or Garman-Klass range;
- optionally the pre-market realized volatility, if extended-hours bars are stored.

Fixes R-07. This probably adds the most predictive power for the first 5–30 minutes.

*Status (v3.7).* Only the overnight gap was tried (D-015). It never improved the opening forecast
(F-013, F-017: opening DM −0.021, p = 0.069) and was **dropped from production** (D-033). The
09:30-bar range remains a 1-step sensitivity only. Pre-market data are not stored.

### M-04 — Range-based / realized-measure models

1-minute bars carry OHLC, and the close-to-close return throws most of it away. Options:

- **Realized GARCH** (Hansen, Huang & Shek, 2012), with the bar's Parkinson or Garman-Klass
  variance as the realized measure.
- **CARR** (Chou, 2005) to model the range directly. It is natural for high/low forecasting.
- **HAR** on 5-minute realized variance for the level, combined with the diurnal profile.

### M-05 — Exact high/low sampling

Replace the 20-step bridge with exact sampling of the bridge extremes (R-06). It is faster and
has no bias. Keep a path simulation only for the joint (H, L) range distribution.

### M-06 — Microstructure noise

The observed range includes the bid-ask bounce. Add a noise term, for example `H_obs = H + c/2`
with `c` estimated from Roll's measure or from first-order autocovariance of returns. Otherwise
realized ranges will look systematically "too wide" for low-volatility minutes.

### M-07 — Jumps / news

Opening minutes after earnings or macro releases are a different regime. Use a jump component
(for example a Merton mixture), or flag event days (earnings calendar, CPI, FOMC) and report them
separately.

### M-08 — Model selection and stability

Choose between GARCH, EGARCH and GJR by out-of-sample CRPS, not by the sign rule (R-11). Track the
parameters and the persistence (α+β, or β for EGARCH) across walk-forward windows. Test longer
training windows (5, 10, 20 days), because 2–3 days of 1-minute data is a short sample for a
4-parameter model with β ≈ 0.99.

## Phase 3 — Engineering

| ID | Change |
|----|--------|
| G-01 | Move the functions to `src/` (`data.py`, `seasonality.py`, `models.py`, `simulate.py`, `evaluate.py`). The notebook only orchestrates and plots. **Done in v3.8** (D-038): `src/data.py`, `models.py`, `simulate.py`, `evaluate.py`, `synthetic.py`, `walkforward.py`, re-exported by `src/lib.py`; reproduces RUN-006 byte for byte (72 of 72 files, F-020 a) |
| G-02 | Put the config in a YAML or dataclass. Record config, git SHA and data range with every result |
| G-03 | Unit tests: bridge endpoints, exact extreme sampler vs a fine-grid path, Kupiec/Christoffersen against known values, PIT of a correctly specified simulated model ≈ Uniform |
| G-04 | Synthetic-data check: simulate from a known seasonal GARCH, run the full pipeline, and verify that the PITs are uniform. This proves the evaluation code works before real data are used |
| G-05 | Seeds with `np.random.default_rng(...).spawn()`. Remove the global warning suppression |
| G-06 | `requirements.txt` with pinned `arch`, `pandas`, `scipy`, `statsmodels`, `sqlalchemy`, `psycopg2`, `python-dotenv` |
| G-07 | **Automatic data-quality check** at load time, before any fit. For every NYSE business day in the requested range: alert if the day is missing or has fewer bars than expected (390, or 210 on early-close days such as 2026-11-27 and 2026-12-24). Also flag duplicated timestamps, OHLC inconsistencies (`low ≤ open, close ≤ high`), zero-range bars at 09:30 and the isolated prints repaired by D-017. Output: a per-day table saved with each run and a hard stop (or an explicit override) when a session is missing. Motivated by the missing 2026-10-28 / 10-29 sessions (L-008), an ingestion problem on the data server. **Done in v3.5** (D-022): `src/data_quality.py`, CLI `scripts/check_data_quality.py`, notebook section 2. First run: F-014. **v3.7** (D-032): overnight gaps above 15 % and extreme volumes (the vendor's cumulative volume) as WARN; F-019 |

## Priorities after v3.4 (set 2026-11-27)

v3.4 is tagged `v3.4-calibrated`: the 1-step forecast and the opening are calibrated at the 95 %
level (F-013). The priorities change accordingly.

**1. Accumulate data to 60+ sessions and re-run the walk-forward (with G-07 first).** The main
open question is M-03: on 22 days the gap effect cannot be told apart from noise (F-013, L-009).
To avoid choosing the test after seeing the data, the check is fixed now:
- run `t` against `t-sinGap` on the same days;
- compare the out-of-sample log score of the opening 1-step forecasts (m ≤ 30) with a
  Diebold-Mariano test across days (E-04, E-06);
- report the m = 1 hit counts and the Spearman correlation between |gap| and the 09:31 move
  alongside, not as the decision rule.

Hit counts alone have little power at m = 1 (about 1 expected hit per 22 days). Keep the
variants and the code unchanged between re-runs so the comparison stays clean.

**2. Realized measures from high/low (M-04).** Use the bar's range, not only the close. The arch
limitation of D-015 applies here too: an exogenous variable enters only the mean. Steps, from
cheapest to most costly:
- *Diagnostic.* On the standardized residuals, regress |z_t| on
  `ln(Parkinson_{t−1} / σ²_{t−1})`, where `Parkinson = (ln H/L)² / (4 ln 2)`. If the previous
  bar's range adds nothing beyond σ_t, stop here.
- *EGARCH-X.* Add `δ · ln(Parkinson_{t−1})` to the log-variance recursion. This needs our own
  likelihood (or a custom arch volatility process). The simulator already reproduces the
  recursion (D-013), but it would then need simulated ranges, which the bridge provides.
- *Realized GARCH* (Hansen, Huang & Shek, 2012) with the Parkinson or Garman-Klass variance as
  the measurement equation.

Caveats: bid-ask bounce inflates 1-minute ranges (M-06), and zero-range bars occur (the
2026-11-12 09:30 bar), so the log needs a floor.

*Status (v3.5, D-023).* Steps 1 and 2 are built for 1-step forecasts: the diagnostic
(`diagnostico_parkinson`) and an EGARCH-X with `δ · ln(P_{t−1}/σ²_{t−1})`, own likelihood and
filter, constraints α ≥ |γ| and δ ≥ 0 (both found necessary by the synthetic gate). Zero-range
bars get `x = 0` rather than a floor. The evaluation rule was fixed before the run (DM on the
daily 1-step log score against production). **Result (F-015): the rule passes** (DM p = 0.022
on 22 days, robust to dropping any day; calibration unchanged; α on its lower bound in 19/22
windows). Next (D-027): step 3, a Realized EGARCH with a measurement equation for the range, which
gives the multi-step forecast. Until then `t-PK` cannot replace production. The same 1-step rule
is re-run at 60+ days.

*Status (v3.6, D-028).* Step 3 is built: a Realized EGARCH (`t-REG`) with a measurement
equation for the range extended to the previous close, joint MLE, and a path simulator that
draws future ranges, so it gives 1-step and multi-step forecasts. **Result (F-018, 25 days):**
the 1-step gain is large (DM p = 10⁻⁶ against `t`, 0.002 against `t-PK`) and κ is significant
in 25/25 windows, with α off its bound. The pre-registered multi-step rule does **not** pass
(+0.0065, p = 0.37; power about 50 % at 25 days). Provisional (D-031); production stays `t`.

*Status (v3.7, D-034).* The controls show that `t-REG` also beats a returns-only filter on a DGP
with no range channel (6/8 seeds at 60 days, the measurement equation and not the engine). A D-028
pass at 60 days would show a better forecast, not a range channel in the variance (F-018
addendum).

**3. Full-day seasonality (M-01) vs the 2-parameter opening layer.** Today f = 1 after 10:00, so
the afternoon and closing rise is left to the EGARCH. Options:
- 390 free factors: with 22–60 days, each minute's factor comes from 22–60 observations.
  That is a standard error of about 15 % to 10 % per factor, which is noisy.
- A Fourier flexible form (Andersen & Bollerslev, 1997): 6–10 parameters over the whole day,
  estimated on the same expanding pool of standardized residuals. This is the middle ground.

Decision rule: the 1-step PIT by time-of-day block (including 15:30–16:00) and the log score
must improve on the current layer out of sample. Also report how much of the rest-of-day KS
rejection (now attributed to the drift, F-012) remains.

## Priorities after v3.6 (set 2026-11-28)

**1. Accumulate to 60 test days (62 sessions, about 2027-01-20) and re-run with every rule
unchanged.** That run gives the binding verdicts of D-023 (`t-PK`), D-028 (`t-REG`) and the M-03
test. At 25 days M-03 leans negative (opening DM −0.021, p = 0.069, F-017).

**2. Before that run, pre-register two secondary checks for D-028** (D-031, L-013), so that a
pass can be read as range information:
- a multi-seed size study: the D-028 DM on the production DGP (as `scripts/m04_potencia_regarch.py`,
  8 seeds), to measure how often `t-REG` beats `t` when the range adds nothing;
- `t-R0`: the same engine and opening term with κ = 0, run multi-step, to separate the engine
  (no GARCH fallback, λ g(m)) from the range.

Neither changes the D-028 rule; both are reported next to it.

**3. Check overnight gaps in G-07.** A +33 % gap (2026-11-23) passed the data check (L-015). A
WARN for |gap| above a threshold, cross-checked against a second source, would have flagged it.

**4. If D-028 passes at 60 days:** make `t-REG` the production model for the cumulative close
and keep the bridge for high/low only after a high/low check (L-014). If it fails: keep `t-REG`
as a 1-step forecaster only, as with `t-PK`.

## Priorities after v3.7 (set 2026-11-30)

Model search is paused until the 60-day run; infrastructure and data quality come first.

**1. Decide two things before the 60-day run, and pre-register them.**
- *The gate's opening KS (L-017).* On 60-day synthetic samples it rejects for every variant,
  because the generator applies its opening seasonality outside the variance recursion. Either
  align the generator with D-013, or make that check informative.
- *How D-028 is read.* The attribution clause of D-034 cannot be met (F-018 addendum), so the
  binding verdict answers "does `t-REG` forecast better?", not "why?". An optional oracle check
  (`t` with the DGP's true parameters) would test whether the range only corrects estimation
  error.

**2. G-01 refactor (next block).** Move the lib cell into `src/` (`models.py`, `simulate.py`,
`evaluate.py`, `data.py`); the notebook only orchestrates and plots. Acceptance: the refactored
code reproduces RUN-006 exactly (per-day fits and the DM statistics), as `scripts/d034_controles.py`
already does, and the tests import from `src/`.

**3. Accumulate to 60 test days** (62 sessions, about 2027-01-20), then run v3.7+ unchanged
(RUN-007 or later). If the source correction of 2026-11-20 / 11-23 changes the database, set
`REPRO_HASTA` to that date.

**4. Volume.** Not used by the model; extreme volumes are set to NaN (D-032). A clean source is
needed before any use (L-016).


## Priorities after v3.8 (set 2026-11-30)

G-01 is done (F-020 a). Model search stays paused; the binding run is the 60-day one.

**1. Decide the gate before the 60-day run (L-017).** The current gate's opening check rejects
in 19–29 % of synthetic seeds already at 25 days (F-020 f), so the blocking run may stop for a
reason unrelated to the code. The aligned DGP (D-035) has nominal size but failed its pre-registered
acceptance on the notebook's single seed and was not adopted. Options, all to be pre-registered as
a new decision before they are run:
- *Recommended:* re-open D-035 with a multi-seed opening check, for example the aligned DGP on
  several fixed seeds with the stop rule stated on the share of rejections. A single seed has
  about a 5 % false-stop rate per check even at nominal size.
- Keep the RUN-006 gate and accept its oversize, documenting each stop.
- Make the gate's opening check non-blocking (report only).

Picking another single seed is not an option.

**2. Watch the opening coverage at 60 days (L-019).** On synthetic data the estimated opening
layer misses about 6–6.5 % of the time at 95 %. On real data it covers (5.33 %, F-017).

**3. Accumulate to 60 test days** (62 sessions, about 2027-01-20), then run the notebook unchanged
apart from the gate decision (RUN-007). D-023 and D-028 are read as adoption rules only (D-036,
L-018).

**4. Remaining engineering:** G-02 (config with the result), G-06 (pinned requirements).

## Priorities after v3.9 (set 2026-11-30)

The gate's design (L-017) is settled: D-039 is adopted (F-021 a). Production has a terminal tool
(D-040, F-021 b). Model search stays paused.

**1. Keep the ingestion current.** The 60-day run and the live tool both need it. On 2026-11-30
the database had no bars for that day (F-021 d, L-020).

**2. Accumulate to 60 test days** (62 sessions, about 2027-01-20). Then run the v3.9 notebook
unchanged as RUN-007, with the D-039 gate. D-023 and D-028 are read as adoption rules only
(D-036, L-018).

**3. Watch the opening coverage at 60 days (L-019).** On synthetic data it misses about 6 % at
95 %, and GATE-MS shows the same (F-021 a). On real data it covers (5.33 %, F-017).

**4. Validate the tool's extra outputs before relying on them.** These are the 90 % intervals and
the running max / min (L-020). Any test has to be pre-registered and scored on the same
walk-forward days.

**5. Remaining engineering:** G-02 (config with the result), G-06 (pinned requirements).

## Priorities after v3.10 (set 2026-12-01)

The development pause starts. Model search stays paused, and the code is frozen at
`v3.10-shadow-production` during the shadow phase (D-041).

**1. Make the PostgreSQL ingestion intraday (user).** Today's closed bars have to be in the
database by about 09:45 New York time, and the session's bars after the close. Until then each
shadow day logs an `[ERROR]` (F-022 b, L-021).

**2. Install the two tasks:**
`powershell -ExecutionPolicy Bypass -File scripts\instalar_tareas_shadow.ps1`.
Then run `python scripts/check_shadow_health.py` now and then.

**3. RUN-007 at 62 sessions (2027-01-20).** Run the v3.10 notebook unchanged, with the D-039 gate.

**4. Shadow reading at 60 rows (about 2027-02-26),** as pre-registered in D-041.

**5. Remaining engineering:** G-02 (config with the result), G-06 (pinned requirements).

## Priorities after v3.11 (set 2026-12-01)

The development pause starts. The code is frozen at `v3.11-shadow-eod` during the shadow phase
(D-042); the "after v3.10" list is replaced by this one.

**1. Run the shadow every night (user),** after the Yahoo Finance ingestion:
`python scripts/eod_shadow.py --ticker NVDA --date latest`. The first session is 2026-12-01.
`python scripts/check_shadow_health.py` lists any session without its row.

**2. RUN-007 at 62 sessions (2027-01-20).** Run the notebook unchanged, with the D-039 gate.

**3. Shadow reading at 60 rows (2027-02-26 if no session is left out),** as pre-registered in
D-041.

**4. Future phase: live scheduling,** only with a real-time data provider (D-042). The v3.10 code
is under tag `v3.10-shadow-production`.

**5. Remaining engineering:** G-02 (config with the result), G-06 (pinned requirements).

## Suggested sequence

1. Phase 0 + G-04 (synthetic check), then the first valid calibration report.
2. E-01…E-05 with benchmarks, which give the baseline scoreboard.
3. M-01 + M-02, then re-score.
4. M-03, then re-score. This is the likely largest gain at the open.
5. M-04…M-07 if the scoreboard still shows miscalibration in the tails or the ranges.

## References

- Andersen, T. & Bollerslev, T. (1997). Intraday periodicity and volatility persistence in financial markets. *J. Empirical Finance*.
- Barone-Adesi, G., Giannopoulos, K. & Vosper, L. (1999). VaR without correlations for portfolios of derivative securities. *J. Futures Markets*.
- Berkowitz, J. (2001). Testing density forecasts, with applications to risk management. *JBES*.
- Broadie, M., Glasserman, P. & Kou, S. (1997). A continuity correction for discrete barrier options. *Math. Finance*.
- Chou, R. (2005). Forecasting financial volatilities with extreme values: the CARR model. *JMCB*.
- Christoffersen, P. (1998). Evaluating interval forecasts. *Int. Economic Review*.
- Diebold, F., Gunther, T. & Tay, A. (1998). Evaluating density forecasts. *Int. Economic Review*.
- Engle, R. & Sokalska, M. (2012). Forecasting intraday volatility in the US equity market. *J. Financial Econometrics*.
- Gneiting, T. & Raftery, A. (2007). Strictly proper scoring rules, prediction, and estimation. *JASA*.
- Hansen, P., Huang, Z. & Shek, H. (2012). Realized GARCH. *J. Applied Econometrics*.
- Hansen, P. & Huang, Z. (2016). Exponential GARCH modeling with realized measures of volatility. *JBES*.
- Harvey, D., Leybourne, S. & Newbold, P. (1997). Testing the equality of prediction mean squared errors. *Int. J. Forecasting*.
- Parkinson, M. (1980). The extreme value method for estimating the variance of the rate of return. *J. Business*.
- Kupiec, P. (1995). Techniques for verifying the accuracy of risk measurement models. *J. Derivatives*.
- Rossi, B. & Sekhposyan, T. (2019). Alternative tests for correct specification of conditional predictive densities. *J. Econometrics*.
