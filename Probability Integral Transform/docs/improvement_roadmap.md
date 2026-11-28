# Improvement roadmap

Proposed changes to `modelo1.ipynb`, in priority order. IDs `R-xx` refer to
[`model_review.md`](model_review.md).

**Status (2026-11-27, v3.4 / RUN-004).** Done: Phase 0 (I-01…I-05), E-01, E-05a, E-07 (Holm), the
rolling origins, G-03 (partial: `tests/`), G-04, M-02 (t and FHS, D-011), M-03 (overnight gap only,
D-015) and an expanding-window parametric opening layer (a step toward M-01, D-016). Everything else
below is still *(planned)*. Results: [`results.md`](results.md) F-005…F-013.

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
| G-01 | Move the functions to `src/` (`data.py`, `seasonality.py`, `models.py`, `simulate.py`, `evaluate.py`). The notebook only orchestrates and plots |
| G-02 | Put the config in a YAML or dataclass. Record config, git SHA and data range with every result |
| G-03 | Unit tests: bridge endpoints, exact extreme sampler vs a fine-grid path, Kupiec/Christoffersen against known values, PIT of a correctly specified simulated model ≈ Uniform |
| G-04 | Synthetic-data check: simulate from a known seasonal GARCH, run the full pipeline, and verify that the PITs are uniform. This proves the evaluation code works before real data are used |
| G-05 | Seeds with `np.random.default_rng(...).spawn()`. Remove the global warning suppression |
| G-06 | `requirements.txt` with pinned `arch`, `pandas`, `scipy`, `statsmodels`, `sqlalchemy`, `psycopg2`, `python-dotenv` |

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
- Kupiec, P. (1995). Techniques for verifying the accuracy of risk measurement models. *J. Derivatives*.
- Rossi, B. & Sekhposyan, T. (2019). Alternative tests for correct specification of conditional predictive densities. *J. Econometrics*.
