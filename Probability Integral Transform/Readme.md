# Probability Integral Transform — Intraday Density Forecast Evaluation

Can a conditional-volatility model fitted on 1-minute bars produce **calibrated density forecasts**
of the opening minutes of the US regular session, for the close, high and low of each bar? This
project builds Monte Carlo OHLC forecasts with an EGARCH model, an intraday opening factor and a
Brownian bridge. It then evaluates them with the **Probability Integral Transform (PIT)**: if a
forecast density is correct, `u = F̂(realized)` is i.i.d. Uniform(0,1).

## Status (2026-11-27, v3.4 / RUN-004)

| Component | State |
|-----------|-------|
| Data loading (PostgreSQL, regular session, NY time) + isolated bad-tick repair | ✅ (D-017) |
| EGARCH/GARCH fit, zero mean, Student-t / FHS / Normal innovations | ✅ (D-011, D-014) |
| Opening layer: parametric decay, expanding window, overnight gap (M-03) | ✅ (D-015, D-016) |
| Monte Carlo OHLC via Brownian bridge, own path simulator | ✅ (D-013); bridge bias at h = 1 remains (R-06) |
| Walk-forward: 22 days, cumulative (15,840 obs) and 1-step rolling origins (8,558 obs) | ✅ |
| Tests: Kupiec, Christoffersen, KS with Holm correction, synthetic gate (G-04) | ✅ |
| Unit tests (`tests/`, 10) | ✅ |
| Scoring rules (CRPS, pinball), benchmarks beyond constant σ, Berkowitz | *(planned)* |

**Bottom line (F-013).** With the Student-t model the first 30 minutes are calibrated at the 95 %
level: 5.15 % hits (Kupiec p = 0.86, KS p = 0.13), against 8.5 % in v3.3. Most of the gain comes
from estimating the opening profile on all past days instead of 2. The overnight-gap term is kept,
but its effect is not statistically established on 22 days. Coverage is right at every horizon.
The PIT body is still rejected beyond about 15 minutes because zero mean ignores the month's
−33 % drift. That is a deliberate choice: a fitted constant mean removed those rejections in v3.3,
but it captures the regime and does not predict it (F-012).

## Method in one paragraph

For each test day, fit a zero-mean EGARCH(1,1) with Student-t innovations on the 2 previous
regular sessions (1-minute log-returns in %, overnight gaps removed). Scale the opening minutes by
`f(m) = 1 + (A + C·x)·exp(−B(m−1))`, where `x = ln(1 + |overnight gap %|)` is known at 09:30 and
A, B, C are fitted on the standardized residuals of all previous days. Simulate 10,000 paths with
the factor inside the variance recursion, fill each minute with a 20-step Brownian bridge for
high/low, and score the realized bars by their PIT. The step-by-step description in
[docs/methodology.md](docs/methodology.md) is of v3.1; its header lists what changed since, and
the setup tables in [docs/results.md](docs/results.md) give each run's exact configuration.

## Latest run (RUN-004, NVDA, 2026-10-21 → 2026-11-25)

| Model | 1-step opening hit (95 % interval) | 09:31 hits | Close: Kupiec-Holm / KS-Holm rejections |
|-------|------------------------------------|------------|-----------------------------------------|
| t (main) | 5.15 % | 1 / 22 | 0 / 16 of 30 |
| FHS | 6.21 % | 1 / 22 | 0 / 0 of 30 |
| t, v3.3 opening layer | 7.42 % | 5 / 22 | 0 / 16 of 30 |

Details, per-day 09:31 table and figures: [docs/results.md](docs/results.md) (F-012, F-013) and
`results/RUN-004/`.

## Documentation

| File | Contents |
|------|----------|
| [docs/methodology.md](docs/methodology.md) | What the notebook does, step by step |
| [docs/model_review.md](docs/model_review.md) | Defects R-01…R-15 of the original notebook, with evidence and fixes |
| [docs/improvement_roadmap.md](docs/improvement_roadmap.md) | Prioritized improvements, what is done, references |
| [docs/results.md](docs/results.md) | Run log and findings F-001…F-013 |
| [docs/decisions.md](docs/decisions.md) | Design decisions D-001…D-018 (append-only) |
| [docs/limitations.md](docs/limitations.md) | What the study cannot claim, L-001…L-009 |

## Repository layout

```
Probability Integral Transform/
├── Readme.md
├── .gitignore              # blocks .env, keys, raw data; re-includes results/ tables and figures
├── .env                    # DB credentials (git-ignored, never commit)
├── notebooks/
│   ├── modelo1.ipynb       # v3.4: config, library cell (tag "lib"), runs, tables, figures
│   └── archive/            # v3.1, v3.2, v3.3 as they were run
├── results/
│   ├── RUN-002/ … RUN-004/ # CSV tables and PNG figures cited by docs/results.md
├── scripts/
│   └── ablation_run003.py  # zero-mean ablation of RUN-003
├── tests/                  # pytest: bridge, simulator, tick cleaning, gap, opening layer
└── docs/
```

## Running

Requirements: Python 3.11+, `numpy pandas scipy matplotlib statsmodels arch sqlalchemy
psycopg2-binary python-dotenv nbformat pytest`. Create `.env` with
`DB_USER, DB_PASS, DB_HOST, DB_PORT, DB_NAME`, pointing to a PostgreSQL database with a
`public.stock_bars_1m` table (`symbol, bar_time_utc, market_session, open, high, low, close,
volume`). Then run `notebooks/modelo1.ipynb` (about 45 minutes for the full walk-forward). Change
`TICKER`, `RUN_ID` and the other constants in the configuration cell.

Unit tests (they load the notebook's `lib` cell, no database needed):

```
python -m pytest tests -q
```

**Security.** The PostgreSQL credentials in `.env` may have been in git history before the
`.gitignore` existed. Treat them as compromised and rotate them (D-010).
