# Methodology — `modelo1.ipynb` (v3.1)

This document describes **what the notebook currently does**, step by step, as of 2026-11-27.
It describes the code as it is, including the parts that do not work yet. Known defects are
catalogued in [`model_review.md`](model_review.md), and proposed changes are in
[`improvement_roadmap.md`](improvement_roadmap.md).

> **Update 2026-11-27 (v3.4).** This file still describes v3.1, the version that was reviewed
> (archived as `notebooks/archive/modelo1_v3.1.ipynb`). The current notebook differs as follows:
> walk-forward fixed (Phase 0, R-01…R-04) and run on both targets of D-008 (cumulative return
> and 1-step rolling origins); Student-t and FHS
> innovations (D-011); zero mean (D-014); a parametric opening factor
> `f(m) = 1 + (A + C·x)·exp(−B(m−1))` fitted on standardized residuals of all past days, with
> `x = ln(1 + |overnight gap %|)` (D-012, D-015, D-016); the factor fed into the variance
> recursion of an own path simulator (D-013); bad-tick repair at load (D-017). The setup tables
> of [`results.md`](results.md) (RUN-002…RUN-004) give the exact configuration of each run.

## 1. Research question

Can a conditional-volatility model fitted on recent 1-minute bars produce **calibrated density
forecasts** of the first minutes of the regular session (close, high and low of each bar)? And can
that calibration be checked with the Probability Integral Transform (PIT)?

A density forecast is calibrated if the realized value behaves like a draw from the forecast
distribution. Then the PIT `u = F̂(y_realized)` is i.i.d. Uniform(0,1) (Diebold, Gunther & Tay,
1998). The notebook computes PITs as `percentileofscore(simulations, realized)` and tests
interval coverage with Kupiec and Christoffersen.

## 2. Data

| Item | Value |
|------|-------|
| Source | PostgreSQL table `public.stock_bars_1m` (credentials in `.env`, loaded with `python-dotenv`) |
| Filter | `symbol = 'NVDA'`, `market_session = 'REGULAR'`, then `between_time("09:30", "15:59")` as a safety net |
| Fields | `bar_time_utc, open, high, low, close, volume` (volume is not used) |
| Time zone | UTC → `America/New_York` |
| Sample in the last run | 9,360 bars, 2026-10-21 09:30 → 2026-11-25 15:59, 24 trading days (24 × 390) |

**Returns.** `r_t = 100 · ln(C_t / C_{t-1})`. Any return whose time gap from the previous bar is
larger than 5 minutes is dropped (`retornos_sin_gaps`). This removes the overnight return but
keeps a continuous variance recursion across days (see R-07 in the review).

## 3. Train / test split (single-day "visual" backtest)

- **Forecast origin:** the last 09:30 bar in the sample (2026-11-25 in the last run).
  `S0 = close` of the 09:30 bar.
- **Train:** the `VENTANA_TRAIN = 1170` bars *before* the 09:30 bar (about 3 regular sessions).
  1,167 returns remain after the gap filter.
- **Test:** the 5 bars 09:31–09:35 (`HORIZONTE_TEST = 5`).

## 4. Intraday seasonality ("U-shape") factor

`calibrar_u_shape` estimates an opening-volatility multiplier for each of the first `H` minutes:

```
factor_m = mean(|r| at minute m of the day) / mean(|r| over all minutes),   clipped to [1, 4]
```

This uses training data only. If the data are too few, it falls back to the default
`[2.0, 1.7, 1.5, 1.3, 1.2]`. In the last run: `[3.75, 2.74, 2.03, 2.46, 1.33]`.

The factor multiplies the **variance** forecast (see R-03 for why this is inconsistent with a
ratio of mean absolute returns).

## 5. Volatility model

`ajustar` fits a zero-mean **EGARCH(1,1)** with an asymmetry term (`p=1, o=1, q=1`) and Gaussian
innovations, using robust standard errors. EGARCH is kept only if `alpha > 0` and `gamma < 0`
(the leverage sign). Otherwise it falls back to GARCH(1,1).

Last run (NVDA, train ending 2026-11-24 15:59):

| Parameter | Estimate |
|-----------|----------|
| ω | −0.037894 |
| α₁ | +0.184917 |
| γ₁ | −0.029763 |
| β₁ | +0.986033 |
| LogL / AIC / BIC | 140.53 / −273.07 / −252.82 |
| Ljung-Box on z², lag 10 | p = 0.093 |
| Annualized σ (√(390·252) scaling) | ≈ 80.7 % |
| Share of zero returns | 0.51 % |

## 6. Simulation of OHLC paths

1. `res.forecast(horizon=5, method="simulation", simulations=10_000)` gives per-minute simulated
   returns (`retornos_min`, shape `(H, n_sim)`). These fix the **open → close** log-return of
   each simulated minute.
2. Within each minute, a **Brownian bridge** with `N_SUB = 20` sub-steps is pinned to that
   endpoint. Its diffusion uses `σ_min = sqrt(GARCH variance × U-shape factor)`.
3. Minutes are chained: the open of minute *t* is the close of minute *t−1*. This gives
   `open_sim, high_sim, low_sim, close_sim`. Assertions check that the bridge reproduces the
   endpoints exactly and that `low ≤ min(open, close) ≤ max(open, close) ≤ high`.

## 7. Evaluation

### 7.1 Single-day visual backtest

For each of the 5 test minutes it reports the percentile (PIT × 100) of the realized close,
high and low within the simulated distributions. The figure shows the simulated close fan, the
high/low histograms, the high−low range, and the mean Parkinson volatility of the simulated bars
against the model's σ.

### 7.2 Walk-forward backtest (intended)

For each day *i ≥ 3*: train on the previous 2 days, forecast 30 minutes from the 09:30 bar, and
record per minute the PIT, a 95 % interval hit (`real < P2.5` or `real > P97.5`), the realized
return and the interval bounds. Then it runs:

- **Kupiec POF:** is the unconditional hit rate equal to 5 %?
- **Christoffersen IND:** are hits independent (first-order Markov)?

**Status: the walk-forward produced zero observations in the last run** (R-01, R-02). The
message `necesitas ≥ 3 días` is misleading: there were 24 days.

## 8. Configuration reference

| Constant | Value | Meaning |
|----------|-------|---------|
| `TICKER` | `"NVDA"` | Symbol |
| `VENTANA_TRAIN` | 1170 | Training bars for the visual backtest (~3 days) |
| `HORIZONTE_TEST` | 5 | Minutes forecast in the visual backtest |
| `N_SIMULACIONES` | 10,000 | Monte Carlo paths |
| `N_SUB` | 20 | Brownian-bridge sub-steps per minute |
| `ALPHA_CI` | 0.95 | Interval coverage |
| `HORIZONTE_STATS` | 30 | Minutes per walk-forward day |
| `N_TRAIN_DIAS_STATS` | 2 | Training days per walk-forward step |
| `FORZAR_EGARCH` | False | Keep EGARCH even if the sign checks fail |
| `UMBRAL_CEROS` | 0.20 | Warning threshold for the share of zero returns |
