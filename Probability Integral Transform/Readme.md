# Probability Integral Transform — Intraday Density Forecast Evaluation

Can a conditional-volatility model fitted on 1-minute bars produce **calibrated density forecasts**
of the opening minutes of the US regular session, for the close, high and low of each bar? This
project builds Monte Carlo OHLC forecasts with an EGARCH model, an intraday opening factor and a
Brownian bridge. It then evaluates them with the **Probability Integral Transform (PIT)**: if a
forecast density is correct, `u = F̂(realized)` is i.i.d. Uniform(0,1).

## Status (2026-12-04, v3.11.2; last run RUN-006)

| Component | State |
|-----------|-------|
| Data loading (PostgreSQL, regular session, NY time) + isolated bad-tick repair | ✅ (D-017) |
| **Automatic data-quality check**: NYSE calendar, 390 bars per session (210 on early closes), duplicates, OHLC, zero-range bars; stops the notebook on errors; CLI for all tickers | ✅ (G-07, D-022); since v3.7 also overnight gaps > 15 % and extreme volumes, which the vendor fills with the day's cumulative volume (D-032, F-019); since v3.8 known market events are reported as INFO and never corrected (D-037) |
| EGARCH/GARCH fit, zero mean, Student-t / FHS / Normal innovations | ✅ (D-011, D-014) |
| Opening layer: parametric decay (A, B), expanding window | ✅ (D-016). The overnight gap (M-03) never helped and was **dropped from production** in v3.7 (D-033) |
| Monte Carlo OHLC via Brownian bridge, own path simulator | ✅ (D-013); bridge bias at h = 1 remains (R-06) |
| Walk-forward: full sample, 25 test days, cumulative (17,640 obs per variant) and 1-step rolling origins (9,545 obs) | ✅ |
| Tests: Kupiec, Christoffersen, KS with Holm correction; 1-step and **multi-step** log score + Diebold-Mariano | ✅ |
| **Synthetic gate (G-04), blocking**: the notebook stops before real data if it fails | ✅ (D-024, D-030). Since v3.9 the generator is aligned with the pipeline (D-035), and its 1-step checks count rejections over 10 fixed seeds (GATE-MS: the gate stops at 3 or more of 10; D-039, F-021 a). The old single-seed opening check was oversized (F-020 f) |
| **Realized volatility (M-04)**: EGARCH-X with the Parkinson range (1-step) and **Realized EGARCH** with a measurement equation for the range (1-step and multi-step), with engine, size and oracle controls | ✅ exploratory (D-023, D-028, D-034, D-036; F-015, F-017, F-018, F-020) |
| **Library in `src/` (G-01)**: the notebook only configures, orchestrates and plots; reproduces RUN-006 byte for byte | ✅ (D-038, F-020 a) |
| **Production forecast tool**: `scripts/run_production.py`, the validated `t-sinGap` for the next 30 minutes from the terminal; equals the walk-forward on the 25 RUN-006 days to 6e-13 | ✅ (D-040, F-021 b). Only the 95 % close / high / low intervals are validated (L-020) |
| **Shadow production (nightly batch)**: every NYSE session from 2026-12-01 is forecast from the 09:35 bar and scored at h = 5, 15, 30 into `results/PROD/shadow_log.csv`, by hand after the night's ingestion; a monitor lists the sessions without their row | ✅ built and rehearsed on real data (D-042, F-023). Live scheduling (D-041) is a future phase that needs a real-time data provider |
| Unit tests (`tests/`, 60, including reduced synthetic gates, the production tool and shadow production) | ✅ |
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
- **The range wins even where it should not (F-018 addendum).** On synthetic data with no range
  term in the variance, the Realized EGARCH still beats a returns-only filter in 6 of 8 seeds.
  The cause is the measurement equation, not the engine. The gains are out of sample, so this is
  not cheating: with parameters estimated on 2 days, the bar's range still measures the current
  volatility. But a pass at 60 days would show a better forecast, not a range channel.
- **The range's gain is estimation-error correction, at least on synthetic data (F-020 d).**
  Against the model with the true parameters, the Realized EGARCH wins in 0 of 8 seeds; it
  recovers about two thirds of what estimating on 2 days costs. D-028 is read as an adoption rule
  only (D-036, L-018).
- **Production is the zero-mean EGARCH-t with the expanding opening layer, without the gap**
  (D-033). Model search is paused until 60 test days (about 2027-01-20). That run uses the
  multi-seed gate, which passed its 25-day acceptance (D-039, F-021 a).
- **Production can be run from the terminal** (D-040). The tool is the validated walk-forward
  model, input for input (F-021 b). It forecasts volatility, not direction, and is only as live
  as the database (L-020).
- **Shadow production runs as a nightly batch (D-042).** Each session from 2026-12-01 is
  forecast from 09:35, with only the bars up to 09:35, and scored against the rest of the session,
  by hand after the night's ingestion (F-023). It reaches 60 rows on 2027-02-26 if no session is
  left out; RUN-007 (62 sessions) is due 2027-01-20.

## Method in one paragraph

For each test day, fit a zero-mean EGARCH(1,1) with Student-t innovations on the 2 previous regular
sessions (1-minute log-returns in %, overnight gaps removed). Scale the opening minutes by
`f(m) = 1 + A·exp(−B(m−1))`, with A and B fitted on the standardized residuals of all previous
days (the research variants add `C·ln(1 + |overnight gap %|)` to the amplitude). Simulate 10,000 paths with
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
| `t` (production until v3.6) | 4.58 % / 0.055 | 5.33 % / 0.18 | — | — |
| `t-PK` (EGARCH-X, range) | 4.57 % / 0.049 | 5.20 % / 0.35 | +0.0072 / min, p = 0.0013 | (1-step only) |
| **`t-REG` (Realized EGARCH)** | 4.67 % / 0.14 | 4.40 % / 0.15 | **+0.0112 / min, p = 10⁻⁶** | +0.0065, p = 0.37 |
| `t-sinGap` (production since v3.7) | 4.60 % / 0.069 | 5.60 % / 0.15 | opening: `t` − `t-sinGap` = −0.021, p = 0.069 | — |

Details: [docs/results.md](docs/results.md) (F-017, F-018 and its addendum) and `results/RUN-006/`.
The sample month contains extreme sessions. On 2026-11-23, after a two-day fall, every ticker in
the database gapped up (SPY +4.8 %, NVDA +32.8 %, F-019). It is real: Jensen Huang's return as CEO; the data stay as
they are and G-07 reports it as a known event (D-037).

## Documentation

| File | Contents |
|------|----------|
| [docs/methodology.md](docs/methodology.md) | What the notebook, the production tool and shadow production do (v3.11), step by step |
| [docs/model_review.md](docs/model_review.md) | Defects R-01…R-15 of the original notebook, with evidence and fixes |
| [docs/improvement_roadmap.md](docs/improvement_roadmap.md) | Prioritized improvements, what is done, references |
| [docs/results.md](docs/results.md) | Run log and findings F-001…F-023 |
| [docs/decisions.md](docs/decisions.md) | Design decisions D-001…D-042 (append-only) |
| [docs/limitations.md](docs/limitations.md) | What the study cannot claim, L-001…L-021 |

## Repository layout

```
Probability Integral Transform/
├── Readme.md
├── Ejecutar_Shadow.bat         # nightly one-click launcher: eod_shadow.py + check_shadow_health.py (v3.11.1)
├── Ejecutar_Shadow.ps1         # the same in PowerShell, with errors shown in red
├── requirements.txt            # pinned Python 3.13 dependencies for .venv (v3.11.2)
├── .venv/                      # project virtual environment, Python 3.13 (git-ignored)
├── .gitignore                  # blocks .env, keys, raw data, logs/; re-includes results/ tables and figures
├── .env                        # DB credentials (git-ignored, never commit)
├── notebooks/
│   ├── modelo1.ipynb           # v3.9: config, orchestration, gate, runs, tables, figures (code in src/)
│   └── archive/                # v3.1 … v3.6 as they were run
├── src/
│   ├── lib.py                  # re-exports the modules below (what the notebook, tests and scripts import)
│   ├── data.py                 # loading, session filter, extreme volumes, D-017 repair, gaps, ranges
│   ├── models.py               # EGARCH/GARCH fits, opening layer, EGARCH-X, Realized EGARCH
│   ├── simulate.py             # path simulators and the Brownian bridge
│   ├── evaluate.py             # PIT, Kupiec, Christoffersen, KS-Holm, log scores, Diebold-Mariano
│   ├── synthetic.py            # gate data generators
│   ├── walkforward.py          # walk-forward driver
│   ├── gate.py                 # GATE-MS: 10-seed 1-step checks and their stop rule (D-039)
│   ├── production.py           # production forecast: origin, fit, simulation, tables, fan chart (D-040)
│   ├── shadow.py               # shadow production: nightly forecast from 09:35, scoring, monitor (D-042)
│   └── data_quality.py         # G-07: NYSE calendar and per-session checks (pure functions)
├── scripts/
│   ├── run_production.py       # production forecast CLI (D-040)
│   ├── eod_shadow.py           # nightly shadow run: forecast from 09:35 and score one session (D-042)
│   ├── check_shadow_health.py  # lists the sessions without their shadow row
│   ├── d040_aceptacion_real.py # D-040 acceptance: the tool vs RUN-006's t-sinGap log, 25 days
│   ├── check_data_quality.py   # G-07 CLI: all tickers, log + per-day CSV, exit code 1 on errors
│   ├── m04_potencia_regarch.py # synthetic power study of the D-028 rule (multi-seed)
│   ├── d034_controles.py       # D-034: size study, t-R0 control, real-data controls (parallel jobs)
│   ├── reproducir_run006.py    # G-01 acceptance: recompute RUN-006 and compare byte for byte
│   ├── d035_d036_alineado.py   # D-035 aligned gate DGP and D-036 oracle diagnostic
│   ├── d035_investigacion.py   # post-hoc: opening-KS size of both gate DGPs over 21 seeds
│   ├── m04_sensibilidad_run005.py  # post-hoc robustness of F-015
│   └── ablation_run003.py      # zero-mean ablation of RUN-003
├── results/
│   ├── RUN-002/ … RUN-006/     # CSV tables and PNG figures cited by docs/results.md
│   ├── DQ-2026-11-30/          # G-07 gap and volume summary, 11 tickers (F-019)
│   ├── G01-reproduccion/       # 72-file byte comparison with RUN-006 (F-020 a)
│   ├── D035-D036/              # aligned gate DGP, oracle diagnostic, investigation (F-020 c–f)
│   ├── D040-produccion/        # the tool's real-data acceptance (F-021 b)
│   └── PROD/
│       ├── shadow_log.csv      # one scored shadow forecast per session (versioned)
│       ├── logs/               # eod_shadow.log: every event of every run (versioned)
│       ├── reports/            # daily percentiles, simulations, inputs (git-ignored)
│       └── figures/            # daily fan charts (git-ignored)
├── tests/                      # pytest: bridge, simulators, opening layer, data quality, M-04, Realized EGARCH, synthetic gates
└── docs/
```

## Running

Requirements: Python 3.13 in a project virtual environment `.venv`, with the pinned versions of
`requirements.txt` (`numpy pandas scipy statsmodels arch sqlalchemy psycopg2-binary python-dotenv
matplotlib nbformat ipykernel pytest`; `exchange_calendars` optional, used only by a test):

```
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\activate.bat                    # or .venv\Scripts\Activate.ps1 in PowerShell
```

Create `.env` with `DB_USER, DB_PASS, DB_HOST, DB_PORT, DB_NAME`, pointing to a PostgreSQL database
with a `public.stock_bars_1m` table (`symbol, bar_time_utc, market_session, open, high, low, close,
volume`).

```
python scripts/check_data_quality.py          # data-quality check, every ticker, up to the last completed session
python -m pytest tests -q                     # 60 unit tests incl. reduced synthetic gates, no database
```

### Production forecast (D-040)

```
python scripts/run_production.py --ticker NVDA --date latest
python scripts/run_production.py --ticker NVDA --date 2026-11-23 --hora 09:30   # a past day and origin
```

`--date latest` uses the last session in the database. With `--hora auto`, the default, the
origin depends on the session:
- **In progress:** the forecast starts at the last bar, and the horizon stops at the close.
- **Complete:** the origin is the last one with the full 30 minutes. The forecast is historical
  and is printed next to the realized bars.

The model is fitted on the 2 complete sessions before the forecast session; on a Monday these
are Thursday and Friday. The opening layer is fitted on all earlier sessions.

The console shows:
- S0;
- the median and the 90 % and 95 % intervals at +5, +15 and +30 minutes for the close, the bar's
  high and low, and the running max / min;
- the run time.

`results/PROD/reports/` receives a CSV of per-minute percentiles, and `results/PROD/figures/` a PNG fan chart. Other options are
`--sims` (10,000), `--seed` (42) and `--permitir-errores` (continue despite G-07 errors). The tool
warns when the database lags the market.

Only the 95 % close and bar high / low intervals are validated (F-017, L-020). The median is not a
direction forecast (D-019).

Then run `notebooks/modelo1.ipynb` (about 2.5 hours on one core: the synthetic gate and eight full
walk-forward variants). Change `TICKER`, `RUN_ID`, `FECHA_FIN` and the other constants in the
configuration cell. The notebook stops if the data-quality check finds an error or the synthetic
gate fails.

### Shadow production, nightly batch (D-042)

```bash
# After the Yahoo Finance ingestion into PostgreSQL finishes at night:
python scripts/eod_shadow.py --ticker NVDA --date latest
python scripts/eod_shadow.py --ticker NVDA --date 2026-12-02     # a session that was missed
python scripts/check_shadow_health.py                           # sessions still without their row
```

`eod_shadow.py` checks the session: NYSE calendar, closed, on or after 2026-12-01, bars from 09:30 to
10:05 in PostgreSQL. With `--date latest`, it also checks that the night's ingestion has finished.
It then forecasts the session from the 09:35 bar, with the production model and only the bars up
to 09:35, and scores h = 5, 15, 30 for the close and the bar's high and low: percentiles, realized
value, PIT and the 95 % miss.

- **Output.** One row goes to `results/PROD/shadow_log.csv`. A session already there is not scored
  again.
- **Log.** Every event is written to `results/PROD/logs/eod_shadow.log`.
- **Holidays.** On a holiday the script prints `[INFO] Mercado cerrado`.
- **Monitor.** `check_shadow_health.py` warns "⚠️ Falta la evaluación del día X" with the command
  for each session that has none.

### Ejecución Diaria (Rutina Nocturna)

When the night's Yahoo Finance ingestion into PostgreSQL has finished, **double-click
`Ejecutar_Shadow.bat`** in the project root. That is the whole routine. It:
- moves to the project folder;
- runs `python scripts\eod_shadow.py --ticker NVDA --date latest`;
- runs `python scripts\check_shadow_health.py`;
- keeps the window open (`pause`) so you can read the PIT table and the health report.

`Ejecutar_Shadow.ps1` does the same in PowerShell, and prints an error in red if a script exits
with a non-zero code, for example when the night's bars are not in the database yet. Run it with
right-click → *Run with PowerShell*, or with
`powershell -ExecutionPolicy Bypass -File .\Ejecutar_Shadow.ps1`; a double-click on a `.ps1`
file opens it in an editor.

- **Virtual environment.** Since v3.11.2 both launchers activate `.venv` (see *Running*). If it
  is missing, they print the commands that create it and stop. They also set `PYTHONUTF8=1`, so
  the scripts' accents and symbols (⚠️, 📈) never raise `UnicodeEncodeError` on a cp1252 console
  or when the output is redirected.
- **Project path.** The path `D:\Proyectos Quants\Research-Finance\Probability Integral Transform`
  is written into both scripts. If the folder moves, edit it there.
- **A missed night.** The launchers always use `--date latest`. Run a missed session by hand
  with `--date YYYY-MM-DD`; the health check prints the exact command.

*Future phase:* scheduled live runs at 09:35 and 16:05 New York time need a real-time data
provider. The v3.10 version is under tag `v3.10-shadow-production`.

**Security.** The PostgreSQL credentials were rotated on 2026-11-27 (D-021). `.env` is never
versioned (D-018).
