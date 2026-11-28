# Probability Integral Transform — Intraday Density Forecast Evaluation

Can a conditional-volatility model fitted on 1-minute bars produce **calibrated density forecasts**
of the opening minutes of the US regular session, for the close, high and low of each bar? This
project builds Monte Carlo OHLC forecasts with an EGARCH model, an intraday opening factor and a
Brownian bridge. It then evaluates them with the **Probability Integral Transform (PIT)**: if a
forecast density is correct, `u = F̂(realized)` is i.i.d. Uniform(0,1).

## Status (2026-11-28, v3.5 / RUN-005)

| Component | State |
|-----------|-------|
| Data loading (PostgreSQL, regular session, NY time) + isolated bad-tick repair | ✅ (D-017) |
| **Automatic data-quality check**: NYSE calendar, 390 bars per session (210 on early closes), duplicates, OHLC, zero-range bars; stops the notebook on errors; CLI for all tickers | ✅ (G-07, D-022) |
| EGARCH/GARCH fit, zero mean, Student-t / FHS / Normal innovations | ✅ (D-011, D-014) |
| Opening layer: parametric decay, expanding window, overnight gap (M-03) | ✅ (D-015, D-016) |
| Monte Carlo OHLC via Brownian bridge, own path simulator | ✅ (D-013); bridge bias at h = 1 remains (R-06) |
| Walk-forward: 22 days, cumulative (15,840 obs) and 1-step rolling origins (8,558 obs) | ✅ |
| Tests: Kupiec, Christoffersen, KS with Holm correction; 1-step log score + Diebold-Mariano | ✅ |
| **Synthetic gate (G-04), blocking**: the notebook stops before real data if it fails | ✅ (D-024) |
| **Realized volatility (M-04)**: EGARCH-X with the Parkinson range, 1-step only | ✅ exploratory (D-023, F-015); multi-step needs a Realized EGARCH |
| Unit tests (`tests/`, 30, including a reduced synthetic gate) | ✅ |
| CRPS, pinball, benchmarks beyond constant σ, Berkowitz | *(planned)* |

**Bottom line.**
- **The opening is calibrated (F-013).** With the Student-t model, the first 30 minutes are
  calibrated at the 95 % level: 5.15 % hits (Kupiec p = 0.86, KS p = 0.13). Coverage is right at
  every horizon.
- **The PIT body is still rejected beyond about 15 minutes.** Zero mean deliberately ignores the
  month's −33 % drift (F-012, D-019).
- **The bar's high/low adds information (F-015).** Adding the previous bar's Parkinson range to the
  variance improves the 1-step log score out of sample. The pre-registered rule passes
  (Diebold-Mariano p = 0.022, still significant after dropping any one day). Calibration stays the
  same and the cost is about 30 s.
- **Production stays the zero-mean EGARCH-t (v3.4).** The range model has no multi-step forecast
  yet. Both results come from 22 days and are re-tested at 60+ days with rules fixed in advance.

## Method in one paragraph

For each test day, fit a zero-mean EGARCH(1,1) with Student-t innovations on the 2 previous regular
sessions (1-minute log-returns in %, overnight gaps removed). Scale the opening minutes by
`f(m) = 1 + (A + C·x)·exp(−B(m−1))`, where `x = ln(1 + |overnight gap %|)` is known at 09:30 and
A, B, C are fitted on the standardized residuals of all previous days. Simulate 10,000 paths with
the factor inside the variance recursion, fill each minute with a 20-step Brownian bridge for
high/low, and score the realized bars by their PIT. The model forecasts volatility, not
direction (D-019). Before any of this, the bars pass a data-quality check, and the whole pipeline
must pass a synthetic gate. Full detail: [docs/methodology.md](docs/methodology.md).

## Latest run (RUN-005, NVDA, 2026-10-21 → 2026-11-25, same data as RUN-004)

| Model | 1-step: hit / Kupiec p (all) | 1-step opening: hit / KS p | Mean 1-step log score | DM vs `t` |
|-------|------------------------------|----------------------------|-----------------------|-----------|
| `t` (production) | 4.62 % / 0.10 | 5.15 % / 0.13 | 0.708 | — |
| `t-PK` (Parkinson range) | 4.65 % / 0.13 | 4.85 % / 0.25 | 0.714 | **+0.0059 / min, p = 0.022** |
| `t-E0` (same engine, no range) | 4.52 % / 0.04 | 5.91 % / 0.07 | 0.708 | −0.0004, p = 0.32 |

The production tables of RUN-005 are identical to RUN-004 (checked by the notebook, D-025).
Details: [docs/results.md](docs/results.md) (F-012…F-016) and `results/RUN-005/`.

## Documentation

| File | Contents |
|------|----------|
| [docs/methodology.md](docs/methodology.md) | What the notebook does (v3.5), step by step |
| [docs/model_review.md](docs/model_review.md) | Defects R-01…R-15 of the original notebook, with evidence and fixes |
| [docs/improvement_roadmap.md](docs/improvement_roadmap.md) | Prioritized improvements, what is done, references |
| [docs/results.md](docs/results.md) | Run log and findings F-001…F-016 |
| [docs/decisions.md](docs/decisions.md) | Design decisions D-001…D-027 (append-only) |
| [docs/limitations.md](docs/limitations.md) | What the study cannot claim, L-001…L-011 |

## Repository layout

```
Probability Integral Transform/
├── Readme.md
├── .gitignore                  # blocks .env, keys, raw data, logs/; re-includes results/ tables and figures
├── .env                        # DB credentials (git-ignored, never commit)
├── notebooks/
│   ├── modelo1.ipynb           # v3.5: config, library cell (tag "lib"), gate, runs, tables, figures
│   └── archive/                # v3.1 … v3.4 as they were run
├── src/
│   └── data_quality.py         # G-07: NYSE calendar and per-session checks (pure functions)
├── scripts/
│   ├── check_data_quality.py   # G-07 CLI: all tickers, log + per-day CSV, exit code 1 on errors
│   ├── m04_sensibilidad_run005.py  # post-hoc robustness of F-015
│   └── ablation_run003.py      # zero-mean ablation of RUN-003
├── results/
│   └── RUN-002/ … RUN-005/     # CSV tables and PNG figures cited by docs/results.md
├── tests/                      # pytest: bridge, simulator, opening layer, data quality, M-04, synthetic gate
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
python -m pytest tests -q                     # 30 unit tests incl. a reduced synthetic gate, no database (~1 min)
```

Then run `notebooks/modelo1.ipynb` (about 1.5 hours: the synthetic gate and five full walk-forward
variants). Change `TICKER`, `RUN_ID`, `FECHA_FIN` and the other constants in the configuration
cell. The notebook stops if the data-quality check finds an error or the synthetic gate fails.

**Security.** The PostgreSQL credentials were rotated on 2026-11-27 (D-021). `.env` is never
versioned (D-018).
