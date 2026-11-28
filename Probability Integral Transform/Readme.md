# Probability Integral Transform — Intraday Density Forecast Evaluation

Can a conditional-volatility model fitted on 1-minute bars produce **calibrated density forecasts**
of the opening minutes of the US regular session, for the close, high and low of each bar? This
project builds Monte Carlo OHLC forecasts with an EGARCH model, an intraday opening factor and a
Brownian bridge. It then evaluates them with the **Probability Integral Transform (PIT)**: if a
forecast density is correct, `u = F̂(realized)` is i.i.d. Uniform(0,1).

## Status (2026-11-28, v3.6 / RUN-006)

| Component | State |
|-----------|-------|
| Data loading (PostgreSQL, regular session, NY time) + isolated bad-tick repair | ✅ (D-017) |
| **Automatic data-quality check**: NYSE calendar, 390 bars per session (210 on early closes), duplicates, OHLC, zero-range bars; stops the notebook on errors; CLI for all tickers | ✅ (G-07, D-022); since v3.6 no "known missing" exceptions (D-029) |
| EGARCH/GARCH fit, zero mean, Student-t / FHS / Normal innovations | ✅ (D-011, D-014) |
| Opening layer: parametric decay, expanding window, overnight gap (M-03) | ✅ (D-015, D-016); the gap's benefit is not established (F-017) |
| Monte Carlo OHLC via Brownian bridge, own path simulator | ✅ (D-013); bridge bias at h = 1 remains (R-06) |
| Walk-forward: full sample, 25 test days, cumulative (17,640 obs per variant) and 1-step rolling origins (9,545 obs) | ✅ |
| Tests: Kupiec, Christoffersen, KS with Holm correction; 1-step and **multi-step** log score + Diebold-Mariano | ✅ |
| **Synthetic gate (G-04), blocking**: the notebook stops before real data if it fails | ✅ (D-024, D-030) |
| **Realized volatility (M-04)**: EGARCH-X with the Parkinson range (1-step) and **Realized EGARCH** with a measurement equation for the range (1-step and multi-step) | ✅ exploratory (D-023, D-028; F-015, F-017, F-018) |
| Unit tests (`tests/`, 38, including reduced synthetic gates) | ✅ |
| CRPS, pinball, benchmarks beyond constant σ, Berkowitz | *(planned)* |

**Bottom line.**
- **Production is stable on the full sample (F-017).** The zero-mean EGARCH-t covers at the 95 %
  level: 4.58 % 1-step hits, 5.33 % at the opening, Kupiec-Holm 0/30 on the cumulative close.
  The test days before the back-filled sessions reproduce RUN-005 exactly. The KS rejections of
  the PIT body are the month's drift, which zero mean deliberately ignores (F-012, D-019).
- **The bar's range sharpens the 1-step forecast.** The Realized EGARCH beats production on 23 of
  25 days (DM p = 10⁻⁶) and also beats the simpler EGARCH-X (p = 0.002), with the same
  calibration (F-018).
- **That gain does not carry to the 30-minute forecast yet.** The pre-registered rule (D-028)
  compares the multi-step log score from 10:00 to 15:15. The difference is positive but not
  significant (+0.0065, p = 0.37), so the rule does not pass. With 25 days the test detects an
  effect of the expected size only about half the time, so this verdict is provisional.
- **Production stays the zero-mean EGARCH-t (v3.4).** The binding verdicts of D-023, D-028 and
  the overnight-gap test come at 60 test days, expected around 2027-01-20, with the rules
  unchanged (D-031).

## Method in one paragraph

For each test day, fit a zero-mean EGARCH(1,1) with Student-t innovations on the 2 previous regular
sessions (1-minute log-returns in %, overnight gaps removed). Scale the opening minutes by
`f(m) = 1 + (A + C·x)·exp(−B(m−1))`, where `x = ln(1 + |overnight gap %|)` is known at 09:30 and
A, B, C are fitted on the standardized residuals of all previous days. Simulate 10,000 paths with
the factor inside the variance recursion, fill each minute with a 20-step Brownian bridge for
high/low, and score the realized bars by their PIT and log score. The model forecasts volatility,
not direction (D-019).

The candidate `t-REG` adds a measurement equation for each bar's Parkinson range. The range's
surprise then feeds the next variance, and future ranges can be simulated. Before any of this, the
bars pass a data-quality check, and the whole pipeline must pass a synthetic gate. Full detail:
[docs/methodology.md](docs/methodology.md).

## Latest run (RUN-006, NVDA, 2026-10-21 → 2026-11-27, 27 sessions, 25 test days)

| Model | 1-step: hit / Kupiec p (all) | Opening: hit / KS p | 1-step DM vs `t` | Multi-step DM vs `t` (10:00–15:15) |
|-------|------------------------------|---------------------|------------------|------------------------------------|
| `t` (production) | 4.58 % / 0.055 | 5.33 % / 0.18 | — | — |
| `t-PK` (EGARCH-X, range) | 4.57 % / 0.049 | 5.20 % / 0.35 | +0.0072 / min, p = 0.0013 | (1-step only) |
| **`t-REG` (Realized EGARCH)** | 4.67 % / 0.14 | 4.40 % / 0.15 | **+0.0112 / min, p = 10⁻⁶** | +0.0065, p = 0.37 |
| `t-sinGap` (no overnight gap) | 4.60 % / 0.069 | 5.60 % / 0.15 | opening: `t` − `t-sinGap` = −0.021, p = 0.069 | — |

Details: [docs/results.md](docs/results.md) (F-017, F-018) and `results/RUN-006/`. The sample
month contains extreme sessions, including a +33 % overnight gap on 2026-11-23 that could not be
checked against an independent source (L-015).

## Documentation

| File | Contents |
|------|----------|
| [docs/methodology.md](docs/methodology.md) | What the notebook does (v3.6), step by step |
| [docs/model_review.md](docs/model_review.md) | Defects R-01…R-15 of the original notebook, with evidence and fixes |
| [docs/improvement_roadmap.md](docs/improvement_roadmap.md) | Prioritized improvements, what is done, references |
| [docs/results.md](docs/results.md) | Run log and findings F-001…F-018 |
| [docs/decisions.md](docs/decisions.md) | Design decisions D-001…D-031 (append-only) |
| [docs/limitations.md](docs/limitations.md) | What the study cannot claim, L-001…L-015 |

## Repository layout

```
Probability Integral Transform/
├── Readme.md
├── .gitignore                  # blocks .env, keys, raw data, logs/; re-includes results/ tables and figures
├── .env                        # DB credentials (git-ignored, never commit)
├── notebooks/
│   ├── modelo1.ipynb           # v3.6: config, library cell (tag "lib"), gate, runs, tables, figures
│   └── archive/                # v3.1 … v3.5 as they were run
├── src/
│   └── data_quality.py         # G-07: NYSE calendar and per-session checks (pure functions)
├── scripts/
│   ├── check_data_quality.py   # G-07 CLI: all tickers, log + per-day CSV, exit code 1 on errors
│   ├── m04_potencia_regarch.py # synthetic power study of the D-028 rule (multi-seed)
│   ├── m04_sensibilidad_run005.py  # post-hoc robustness of F-015
│   └── ablation_run003.py      # zero-mean ablation of RUN-003
├── results/
│   └── RUN-002/ … RUN-006/     # CSV tables and PNG figures cited by docs/results.md
├── tests/                      # pytest: bridge, simulators, opening layer, data quality, M-04, Realized EGARCH, synthetic gates
└── docs/
```

## Running

Requirements: Python 3.11+, `numpy pandas scipy matplotlib statsmodels arch sqlalchemy
psycopg2-binary python-dotenv nbformat pytest` (`exchange_calendars` optional, used only by a test).
Create `.env` with `DB_USER, DB_PASS, DB_HOST, DB_PORT, DB_NAME`, pointing to a PostgreSQL database
with a `public.stock_bars_1m` table (`symbol, bar_time_utc, market_session, open, high, low, close,
volume`).

```
python scripts/check_data_quality.py          # data-quality check, every ticker, up to the last completed session
python -m pytest tests -q                     # 38 unit tests incl. reduced synthetic gates, no database
```

Then run `notebooks/modelo1.ipynb` (about 2 hours on one core: the synthetic gate and six full
walk-forward variants). Change `TICKER`, `RUN_ID`, `FECHA_FIN` and the other constants in the
configuration cell. The notebook stops if the data-quality check finds an error or the synthetic
gate fails.

**Security.** The PostgreSQL credentials were rotated on 2026-11-27 (D-021). `.env` is never
versioned (D-018).
