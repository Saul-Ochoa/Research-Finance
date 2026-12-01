# Results and findings

Findings are append-only (`F-xxx`). Each one states the run it comes from. A later run that
changes a conclusion adds a new entry that supersedes the old one. Old entries are not edited.

## Run log

| Run | Date | Notebook version | Ticker | Data range | Notes |
|-----|------|------------------|--------|------------|-------|
| RUN-001 | 2026-11-25 data (documented 2026-11-27) | v3.1 | NVDA | 2026-10-21 → 2026-11-25, 24 days, 9,360 bars | Walk-forward broken (R-01, R-02) |
| RUN-002 | 2026-11-27 12:59 | v3.2 (Phase 0), code SHA-256 `1eb5a70ef04a1424…` | NVDA | same 24 days, `market_session='REGULAR'`, 390 bars/day | First valid calibration report. Tables in `results/RUN-002/` |
| RUN-003 | 2026-11-27 16:29 | v3.3 (M-02), code SHA-256 `7a10a54d18559bf8…` | NVDA | same 24 days | Normal vs t vs FHS, AR(1) mean, parametric U-shape (D-011…D-013). Tables in `results/RUN-003/`. Ablation: `scripts/ablation_run003.py` |
| RUN-004 | 2026-11-27 20:45 | v3.4 (M-02 + M-03), code SHA-256 `141a37d1038a51cc…` | NVDA | same 24 days, one isolated print repaired (D-017) | Zero mean (D-014), overnight gap in the opening layer (D-015), expanding-window layer (D-016). Tables in `results/RUN-004/`. F-012, F-013 |
| RUN-005 | 2026-11-28 01:09 | v3.5 (G-07 + M-04 base), code SHA-256 `81529f0a1c1c797d…` (code cells + `src/data_quality.py`) | NVDA | same 24 days as RUN-004 (`FECHA_FIN = 2026-11-25`, loaded before the 10-28/29 back-fill, D-026) | Data-quality check (D-022), Parkinson EGARCH-X 1-step (D-023), blocking gate (D-024). Production tables identical to RUN-004 (D-025). Tables in `results/RUN-005/`. F-014, F-015, F-016 |
| RUN-006 | 2026-11-28 13:21 | v3.6 (full sample + M-04 full), code SHA-256 `9c88a7d75886b62d…` (code cells + `src/data_quality.py`) | NVDA | 2026-10-21 → 2026-11-27, 27 sessions (back-fill included, 210-bar early close), 25 test days | New baseline (D-029). Realized EGARCH `t-REG`, multi-step log score (D-028), gate D-030. Reproduces RUN-005 on the three pre-back-fill test days. Tables in `results/RUN-006/`. F-017, F-018 |

## RUN-001 — single-day visual backtest, 2026-11-25 open

Origin: 09:30 bar, `S0 = $142.75`. Model: EGARCH(1,1), Gaussian. U-shape `[3.75, 2.74, 2.03,
2.46, 1.33]`.

| Min | Time | Close real | PIT close | High real | PIT high | Low real | PIT low |
|-----|------|-----------|-----------|-----------|----------|----------|---------|
| +1 | 09:31 | 142.45 | 16.01 % | 142.98 | 37.78 % | 141.77 | **0.93 %** |
| +2 | 09:32 | 143.56 | 97.10 % | 143.62 | 93.65 % | 142.34 | 36.42 % |
| +3 | 09:33 | 142.48 | 28.58 % | 143.56 | 87.83 % | 142.36 | 37.81 % |
| +4 | 09:34 | 142.13 | 14.84 % | 142.60 | 20.98 % | 141.80 | 11.43 % |
| +5 | 09:35 | 141.81 | 7.97 % | 142.23 | 11.31 % | 141.64 | 8.42 % |

## Findings

**F-001 (RUN-001): No calibration statement can be made yet.** The walk-forward produced 0
observations (R-01, R-02), so Kupiec and Christoffersen were never run. The final message ("need
≥ 3 days") is wrong: 24 days were available. The table above is 5 overlapping PITs from one day.
It has no statistical power.

**F-002 (RUN-001): The single-day PITs suggest the opening range is too narrow.** At 09:31 the
realized bar range was $1.21 (0.85 % of price), and the realized low fell at the 0.93rd percentile
of simulated lows. This matches the expected effect of R-03 (opening σ understated by about 1.9×),
R-04 (no seasonality in the closes) and R-06 (discrete-monitoring bias). It is one observation.
Treat it as a hypothesis to test after Phase 0, not as a result.

**F-003 (RUN-001): The EGARCH fit is highly persistent, with weak leverage.** β = 0.986 per
minute gives a half-life of about 49 minutes. γ = −0.030 is small. The Ljung-Box test on z² at lag
10 does not reject (p = 0.093), so the volatility filter removes most first-order ARCH effects
inside the 3-day window. The annualized σ ≈ 80.7 % is high for NVDA. That number is in line with
an elevated-volatility period, but we have not checked it against other estimates.

**F-004 (RUN-001): The data are clean at the microstructure level.** Only 0.51 % of the
training returns are zero, far below the 20 % warning threshold. Two returns were removed by the
overnight-gap filter (3 days → 2 overnight gaps), as expected.

---

## RUN-002 — Phase 0 (first valid calibration report)

**Setup common to F-005 … F-009**

| Item | Value |
|------|-------|
| Notebook | `notebooks/modelo1.ipynb` v3.2 (Phase 0). Code SHA-256 `1eb5a70ef04a14243781ba7be69040d057d6d6a67125ce5e6274aacb6ef59494` (hash of code cells, printed by the last cell). The repo HEAD `e916107` does not track this folder |
| Baseline notebook | `notebooks/archive/modelo1_v3.1.ipynb`, file SHA-256 `ee2547a3…5e1f72` |
| Data | NVDA, `public.stock_bars_1m`, `market_session='REGULAR'`, 2026-10-21 09:30 → 2026-11-25 15:59, 24 days × 390 bars = 9,360 |
| Walk-forward | Test days 3…24 (22 days). Train on the previous 2 days, one fit per test day, then σ_t filtered forward with fixed parameters (`arch .fix()`) |
| Model | EGARCH(1,1) Gaussian with GARCH(1,1) fallback (sign rule, D-004). On real data: 14 days EGARCH, 8 days GARCH. 26 fit warnings were captured and counted, none raised |
| U-shape | Volatility factor f_m for m = 1…30 (09:31–10:00), f = 1 after 10:00. Variance × f², returns × f (I-03). Clip [1, 4] kept (D-005). The clip binds often: 4.0 in 39 of the 110 day×minute cells for m = 1…5 and 1.0 in 8 |
| D-008a | Cumulative `ln(P_{o+h}/P_o)`, h = 1…30. Origins every 15 min, 09:30…15:15 (24/day) → 528 origins × 30 = **15,840 obs**. 10,000 simulations, `cumsum` of per-minute draws. High/low PITs come from the 20-step bridge |
| D-008b | 1-step `ln(P_{t+1}/P_t)`, origin every minute 09:30…15:58 → **8,558 obs**. Exact PIT `Φ(r_t / (σ_t·f_m))` |
| Benchmark (E-05a) | σ constant = std of each test day's 2-day training returns. Close only: `Φ(r_cum / (σ√h))` and `Φ(r/σ)`. No U-shape |
| Interval | Central 95 %: hit ⇔ PIT < 0.025 or > 0.975 |
| Tests | Kupiec POF in logs (`x = 0` or `x = n` → LR 0, p 1). Christoffersen IND on the time-ordered sequence. KS against U(0,1). Holm across the 30 horizons. "⚠️ inestable" if > 20 % of days reject Kupiec at 5 % |

<a id="f-005"></a>

### F-005 — Walk-forward before Phase 0 (baseline)

The v3.1 code was re-run on the same data on 2026-11-27, unchanged except for the `.env` path.

| Variant | Obs | Days used | Hit rate (nominal 5 %) | Kupiec LR / p | Christoffersen LR / p |
|---------|-----|-----------|------------------------|---------------|-----------------------|
| v3.1 as-is | **0** | 0 of 22 (all skipped by R-01) | — | not run | not run |
| v3.1 with R-01 fixed only | 660 | 22 | **76.7 %** (h=1: 31.8 %, h=5: 68.2 %, h=15: 86.4 %, h=30: 72.7 %) | **LR = ∞** / p = 0 (R-12 underflow) | 242.5 / 0 |

Fixing R-01 alone makes the backtest run, but it rejects for the wrong reason. Per-minute
simulated returns are compared with cumulative realized returns (R-02), and the Kupiec product
underflows (R-12). This confirms both defects on real data. Supersedes F-001.

<a id="f-006"></a>

### F-006 — D-008a, cumulative return, EGARCH + U-shape (after Phase 0)

**Close, per horizon** (n = 528 per horizon. p-values raw unless marked Holm):

| h | hits | hit rate | Kupiec p | Kupiec p (Holm) | Christ. p | KS D | KS p | KS p (Holm) | days Kupiec-rej. | status |
|---|------|----------|----------|-----------------|-----------|------|------|-------------|------------------|--------|
| 1 | 35 | 0.0663 | 0.1012 | 1.0000 | 0.8159 | 0.0602 | 0.0418 | 0.0725 | 9.1 % | ok |
| 2 | 29 | 0.0549 | 0.6091 | 1.0000 | 0.0660 | 0.0845 | 0.0010 | 0.0094 | 4.5 % | ok |
| 3 | 27 | 0.0511 | 0.9050 | 1.0000 | 0.7191 | 0.0714 | 0.0087 | 0.0525 | 4.5 % | ok |
| 4 | 23 | 0.0436 | 0.4880 | 1.0000 | 0.1473 | 0.0864 | 0.0007 | 0.0084 | 4.5 % | ok |
| 5 | 23 | 0.0436 | 0.4880 | 1.0000 | 0.1473 | 0.0990 | 0.0001 | 0.0008 | 4.5 % | ok |
| 6 | 26 | 0.0492 | 0.9362 | 1.0000 | 0.5348 | 0.0674 | 0.0158 | 0.0725 | 4.5 % | ok |
| 7 | 17 | 0.0322 | 0.0452 | 1.0000 | 0.2870 | 0.0787 | 0.0027 | 0.0219 | 0.0 % | ok |
| 8 | 24 | 0.0455 | 0.6267 | 1.0000 | 0.9248 | 0.0873 | 0.0006 | 0.0078 | 4.5 % | ok |
| 9 | 23 | 0.0436 | 0.4880 | 1.0000 | 0.1473 | 0.0853 | 0.0009 | 0.0094 | 4.5 % | ok |
| 10 | 23 | 0.0436 | 0.4880 | 1.0000 | 0.9968 | 0.0852 | 0.0009 | 0.0094 | 0.0 % | ok |
| 11 | 26 | 0.0492 | 0.9362 | 1.0000 | 0.5348 | 0.0680 | 0.0145 | 0.0725 | 0.0 % | ok |
| 12 | 24 | 0.0455 | 0.6267 | 1.0000 | 0.9248 | 0.0730 | 0.0068 | 0.0479 | 0.0 % | ok |
| 13 | 18 | 0.0341 | 0.0758 | 1.0000 | 0.1399 | 0.0654 | 0.0210 | 0.0725 | 0.0 % | ok |
| 14 | 18 | 0.0341 | 0.0758 | 1.0000 | 0.6390 | 0.0679 | 0.0146 | 0.0725 | 0.0 % | ok |
| 15 | 27 | 0.0511 | 0.9050 | 1.0000 | 0.2023 | 0.1021 | 0.0000 | 0.0005 | 0.0 % | ok |
| 16 | 27 | 0.0511 | 0.9050 | 1.0000 | 0.2023 | 0.1007 | 0.0000 | 0.0006 | 4.5 % | ok |
| 17 | 23 | 0.0436 | 0.4880 | 1.0000 | 0.0854 | 0.1127 | 0.0000 | 0.0001 | 4.5 % | ok |
| 18 | 22 | 0.0417 | 0.3663 | 1.0000 | 0.0663 | 0.1082 | 0.0000 | 0.0002 | 0.0 % | ok |
| 19 | 21 | 0.0398 | 0.2642 | 1.0000 | 0.0505 | 0.1155 | 0.0000 | 0.0000 | 0.0 % | ok |
| 20 | 20 | 0.0379 | 0.1826 | 1.0000 | 0.2116 | 0.1067 | 0.0000 | 0.0002 | 0.0 % | ok |
| 21 | 24 | 0.0455 | 0.6267 | 1.0000 | 0.1083 | 0.1081 | 0.0000 | 0.0002 | 4.5 % | ok |
| 22 | 22 | 0.0417 | 0.3663 | 1.0000 | 0.0012 | 0.1122 | 0.0000 | 0.0001 | 0.0 % | ok |
| 23 | 21 | 0.0398 | 0.2642 | 1.0000 | 0.0071 | 0.1072 | 0.0000 | 0.0002 | 4.5 % | ok |
| 24 | 16 | 0.0303 | 0.0255 | 0.7651 | 0.5021 | 0.1200 | 0.0000 | 0.0000 | 0.0 % | ok |
| 25 | 17 | 0.0322 | 0.0452 | 1.0000 | 0.5694 | 0.1188 | 0.0000 | 0.0000 | 0.0 % | ok |
| 26 | 20 | 0.0379 | 0.1826 | 1.0000 | 0.0377 | 0.1006 | 0.0000 | 0.0006 | 0.0 % | ok |
| 27 | 19 | 0.0360 | 0.1206 | 1.0000 | 0.0276 | 0.1106 | 0.0000 | 0.0001 | 4.5 % | ok |
| 28 | 17 | 0.0322 | 0.0452 | 1.0000 | 0.0137 | 0.1150 | 0.0000 | 0.0000 | 4.5 % | ok |
| 29 | 22 | 0.0417 | 0.3663 | 1.0000 | 0.0663 | 0.1222 | 0.0000 | 0.0000 | 4.5 % | ok |
| 30 | 20 | 0.0379 | 0.1826 | 1.0000 | 0.0047 | 0.1268 | 0.0000 | 0.0000 | 4.5 % | ok |

**Summary by variable** (30 horizons each):

| Variable | Mean hit rate (range) | Kupiec rej. raw / Holm | Christoffersen rej. | KS rej. raw / Holm | KS D range | ⚠️ inestable |
|----------|-----------------------|------------------------|---------------------|--------------------|------------|--------------|
| Close | 0.0426 (0.0303–0.0663) | 4 / **0** | 6 | 30 / **24** | 0.060–0.127 | 0 |
| High | 0.0443 (0.0322–0.0833) | 2 / 1 | 3 | 29 / **29** | 0.044–0.129 | 0 |
| Low | 0.0443 (0.0322–0.0663) | 1 / 0 | 9 | 28 / **23** | 0.050–0.125 | 0 |

**Reading.**

- *Coverage passes:* 95 % interval coverage is not rejected at any horizon after Holm for the
  close, and only once for the high.
- *Uniformity fails:* KS rejects at most horizons for close, high and low.
- *Shape (`results/RUN-002/pit_real.png`):* the PIT histograms are **hump-shaped**. There is too
  much mass in 0.3–0.6, the upper tail is thin, and from h ≈ 5 the hit rates sit below 5 %. A
  Gaussian forecast with roughly the right variance does this when the realized distribution is
  more peaked with fatter tails.
- *Asymmetry:* the upper-tail deficit, seen in the close and also in the high, points to a
  negative realized drift over the sample that the zero-mean model does not have.
- *Caveat on long horizons:* for h > 15, consecutive 15-minute origins overlap, so KS and
  Christoffersen are liberal there. The synthetic gate (F-009) also shows hit rates of about 3–4 %
  at long horizons. Sub-5 % hit rates alone are not evidence against the model.

<a id="f-007"></a>

### F-007 — D-008b, 1-step return, rolling origins every minute (after Phase 0)

| Model | Segment | n | hits | hit rate | Kupiec LR | Kupiec p | Christ. LR | Christ. p | KS D | KS p | days Kupiec-rej. | status |
|-------|---------|---|------|----------|-----------|----------|------------|-----------|------|------|------------------|--------|
| EGARCH + U | all | 8,558 | 372 | 0.0435 | 8.03 | **0.0046** | 0.22 | 0.6402 | 0.0480 | **< 1e-4** | 27.3 % | ⚠️ inestable |
| EGARCH + U | opening (m ≤ 30) | 660 | 27 | 0.0409 | 1.22 | 0.2692 | 5.18 | 0.0228 | 0.1190 | < 1e-4 | 4.5 % | ok |
| EGARCH + U | rest (m > 30) | 7,898 | 345 | 0.0437 | 6.92 | 0.0085 | 0.09 | 0.7703 | 0.0453 | < 1e-4 | 13.6 % | ok |
| σ constant | all | 8,558 | 543 | 0.0634 | 30.14 | < 1e-4 | 187.20 | < 1e-4 | 0.0722 | < 1e-4 | 45.5 % | ⚠️ inestable |
| σ constant | opening (m ≤ 30) | 660 | 196 | **0.2970** | 419.00 | < 1e-4 | 4.92 | 0.0265 | 0.1500 | < 1e-4 | 86.4 % | ⚠️ inestable |
| σ constant | rest (m > 30) | 7,898 | 347 | 0.0439 | 6.37 | 0.0116 | 84.51 | < 1e-4 | 0.0863 | < 1e-4 | 59.1 % | ⚠️ inestable |

**Reading.**

- *Independence passes:* EGARCH + U-shape removes the clustering of 1-step hits (Christoffersen
  p = 0.64 overall).
- *Opening coverage is fixed:* the U-shape fix brings the opening hit rate to 4.1 %, against
  29.7 % with σ constant.
- *The model over-covers, in the wrong shape:* the 1-step intervals are too wide on average
  (4.35 % hits, Kupiec rejects), and the PIT is hump-shaped (KS D = 0.048). This is the same
  signature as F-006.
- *Flagged unstable:* 27 % of days reject Kupiec, which is above the 20 % `FAIL_THRESHOLD`. The
  walk-forward was not stopped (I-04a).
- *Remaining dependence at the open:* Christoffersen p = 0.023 in the opening segment.

<a id="f-008"></a>

### F-008 — EGARCH + U-shape vs σ constant

**Close, cumulative (D-008a), per horizon:**

| h | hit EGARCH | Kupiec p EGARCH | KS p EGARCH | hit σ-const | Kupiec p σ-const | KS p σ-const |
|---|-----------|-----------------|-------------|-------------|------------------|--------------|
| 1 | 0.0663 | 0.1012 | 0.0418 | 0.0928 | 0.0001 | 0.0044 |
| 2 | 0.0549 | 0.6091 | 0.0010 | 0.0720 | 0.0293 | 0.0000 |
| 3 | 0.0511 | 0.9050 | 0.0087 | 0.0871 | 0.0004 | 0.0001 |
| 4 | 0.0436 | 0.4880 | 0.0007 | 0.0814 | 0.0023 | 0.0000 |
| 5 | 0.0436 | 0.4880 | 0.0001 | 0.0777 | 0.0068 | 0.0000 |
| 6 | 0.0492 | 0.9362 | 0.0158 | 0.0701 | 0.0454 | 0.0003 |
| 7 | 0.0322 | 0.0452 | 0.0027 | 0.0814 | 0.0023 | 0.0001 |
| 8 | 0.0455 | 0.6267 | 0.0006 | 0.0909 | 0.0001 | 0.0000 |
| 9 | 0.0436 | 0.4880 | 0.0009 | 0.0909 | 0.0001 | 0.0000 |
| 10 | 0.0436 | 0.4880 | 0.0009 | 0.0928 | 0.0001 | 0.0001 |
| 11 | 0.0492 | 0.9362 | 0.0145 | 0.0947 | 0.0000 | 0.0001 |
| 12 | 0.0455 | 0.6267 | 0.0068 | 0.1061 | 0.0000 | 0.0001 |
| 13 | 0.0341 | 0.0758 | 0.0210 | 0.0966 | 0.0000 | 0.0026 |
| 14 | 0.0341 | 0.0758 | 0.0146 | 0.0871 | 0.0004 | 0.0002 |
| 15 | 0.0511 | 0.9050 | 0.0000 | 0.0833 | 0.0013 | 0.0000 |
| 16 | 0.0511 | 0.9050 | 0.0000 | 0.0947 | 0.0000 | 0.0000 |
| 17 | 0.0436 | 0.4880 | 0.0000 | 0.0795 | 0.0040 | 0.0000 |
| 18 | 0.0417 | 0.3663 | 0.0000 | 0.0833 | 0.0013 | 0.0000 |
| 19 | 0.0398 | 0.2642 | 0.0000 | 0.0833 | 0.0013 | 0.0000 |
| 20 | 0.0379 | 0.1826 | 0.0000 | 0.0833 | 0.0013 | 0.0000 |
| 21 | 0.0455 | 0.6267 | 0.0000 | 0.0814 | 0.0023 | 0.0000 |
| 22 | 0.0417 | 0.3663 | 0.0000 | 0.0814 | 0.0023 | 0.0000 |
| 23 | 0.0398 | 0.2642 | 0.0000 | 0.0720 | 0.0293 | 0.0000 |
| 24 | 0.0303 | 0.0255 | 0.0000 | 0.0777 | 0.0068 | 0.0000 |
| 25 | 0.0322 | 0.0452 | 0.0000 | 0.0739 | 0.0184 | 0.0000 |
| 26 | 0.0379 | 0.1826 | 0.0000 | 0.0739 | 0.0184 | 0.0000 |
| 27 | 0.0360 | 0.1206 | 0.0000 | 0.0739 | 0.0184 | 0.0000 |
| 28 | 0.0322 | 0.0452 | 0.0000 | 0.0720 | 0.0293 | 0.0000 |
| 29 | 0.0417 | 0.3663 | 0.0000 | 0.0682 | 0.0686 | 0.0000 |
| 30 | 0.0379 | 0.1826 | 0.0000 | 0.0795 | 0.0040 | 0.0000 |

**Scoreboard:**

| Test | EGARCH + U-shape | σ constant |
|------|------------------|------------|
| D-008a close: mean hit rate | 0.0426 | 0.0828 |
| D-008a close: Kupiec rejected, raw / Holm (of 30) | 4 / **0** | 29 / **20** |
| D-008a close: Christoffersen rejected (of 30) | 6 | 24 |
| D-008a close: KS rejected, raw / Holm (of 30) | 30 / 24 | 30 / 30 |
| D-008a close: horizons ⚠️ inestable | 0 | 9 |
| D-008b 1-step: hit rate / Kupiec p | 0.0435 / 0.0046 | 0.0634 / < 1e-4 |
| D-008b 1-step: Christoffersen p | 0.640 | < 1e-4 |
| D-008b 1-step: KS D / p | 0.048 / < 1e-4 | 0.072 / < 1e-4 |
| D-008b opening hit rate | 0.041 | 0.297 |

**Verdict.** **σ constant does not beat EGARCH + U-shape on any test.** EGARCH wins clearly on
coverage (Kupiec) and independence (Christoffersen), and has lower KS D. Both models fail KS.
By the trigger rule set for this iteration ("touch M-02/M-03 only if σ constant beats EGARCH"),
the model is **not broken**. The remaining miscalibration is in the *shape* of the distribution,
not in its scale or dynamics. Benchmark σ ranged from 0.064 % to 0.361 % per minute across
training windows: there is a clear volatility regime shift around 2026-11-11. This is why a
constant σ fails the independence test.

<a id="f-009"></a>

### F-009 — Synthetic check (G-04)

DGP: EGARCH(1,1) Gaussian with ω = −0.037894, α = 0.184917, γ = −0.029763, β = 0.986033 (the
RUN-001 fit). Same calendar as the real data (24 × 390 bars). Overnight gap N(0, 1 %) outside the
recursion. Intra-minute high/low come from the same 20-step bridge. Same walk-forward settings as
F-006/F-007.

| Run | Role | 1-step: hit rate / Kupiec p / Christ. p / KS D / KS p | Close: min KS p (Holm) | High: min KS p (Holm) | Low: min KS p (Holm) | Verdict |
|-----|------|--------------------------------------------------------|------------------------|-----------------------|----------------------|---------|
| **GATE**: pure EGARCH, U-shape OFF, parameters fitted per day | **pass/fail** | 0.0542 / 0.0772 / 0.5041 / 0.0057 / **0.9431** | **1.000** | **1.000** | **1.000** | ✅ **PIT uniform** |
| AUX: same DGP, true parameters (oracle) | separates estimation noise | 0.0492 / 0.7315 / 0.1702 / 0.0079 / 0.6516 | 1.000 | 1.000 | 1.000 | ✅ |
| DIAG: DGP with known opening U-shape `s(m) = 1 + 2.5·e^{-(m-1)/6}`, U-shape ON | diagnostic only | 0.0508 / 0.7254 / 0.5256 / 0.0119 / 0.1785 | 1.000 | 0.820 | 1.000 | ✅ pooled |

Further detail:

- Gate, D-008a: mean hit rate 0.045 (close), 0.046 (high), 0.044 (low). Kupiec-Holm rejections
  0/30 for each variable. Raw KS rejections: 0/30 for each variable.
- Gate model mix: 20 days EGARCH, 2 days GARCH fallback.
- DIAG, opening segment (m ≤ 30): hit rate 0.033, Kupiec p = 0.037, KS D = 0.090, KS p < 1e-4.
  The 2-day U-shape estimate (2 values per minute, clipped to [1, 4]) **does** miscalibrate the
  opening, as R-08 predicted, even when the true profile is multiplicative. Pooled over the day,
  the effect is diluted (KS p = 0.18).

**Verdict: ✅ gate passed.** With fitted parameters, the evaluation machinery (fit, fixed-parameter
filter, forecast, `cumsum`, bridge, PIT, Kupiec, Christoffersen, KS) produces uniform PITs:
KS p = 0.94 for 1-step and Holm-adjusted KS p = 1.00 at every horizon for close, high and low.
**The KS rejections on real data in F-006/F-007 are therefore properties of the model on NVDA
data, not artifacts of the evaluation code.**

The unit tests `tests/test_bridge.py::test_bridge_endpoints` and `::test_ohlc_consistency` pass
(`python -m pytest tests -q` → 2 passed).

### RUN-002 — single-day visual backtest (2026-11-25 open), for comparison with RUN-001

Same EGARCH fit as RUN-001. After I-03 the U-shape enters the closes and scales the variance by
f²:

| Min | PIT close | PIT high | PIT low |
|-----|-----------|----------|---------|
| +1 | 39.52 % | 25.39 % | 32.66 % |
| +2 | 72.21 % | 60.32 % | 54.43 % |
| +3 | 42.63 % | 61.26 % | 50.33 % |
| +4 | 34.77 % | 33.10 % | 38.52 % |
| +5 | 28.19 % | 31.05 % | 30.31 % |

The 09:31 low moved from the 0.93rd percentile (RUN-001) to the 32.7th. This agrees with
F-002's hypothesis that the opening range was too narrow because of R-03/R-04. It is still one
day of overlapping observations: F-006/F-007 are the evidence.


## RUN-003 — M-02 fat tails + AR(1) mean + parametric U-shape

**Setup common to F-010 and F-011**

| Item | Value |
|------|-------|
| Notebook | `notebooks/modelo1.ipynb` v3.3 (M-02). Code SHA-256 `7a10a54d18559bf81b5e81469d74667c38097793edd6fb3857f5dfb637daf72b`. Executed 2026-11-27 16:29. v3.2 archived as `notebooks/archive/modelo1_v3.2.ipynb` |
| Decisions | D-011 (start M-02, three innovation models, AR(1) mean), D-012 (parametric U-shape on standardized residuals), D-013 (own path simulator) |
| Data | Same as RUN-002: NVDA, 2026-10-21 → 2026-11-25, 24 days × 390 bars. Nothing cleaned (see data quality below) |
| Walk-forward | Same as RUN-002: 22 test days, 2-day training, one fit per day, μ_t and σ_t filtered forward with `arch .fix()`. D-008a: 528 origins × 30 h = 15,840 obs, 10,000 paths. D-008b: 8,558 obs |
| Models | AR(1) mean with constant + EGARCH(1,1) (GARCH(1,1) fallback, D-004). Innovations: **Normal** (Gaussian ML), **t** (Student-t ML, ν estimated), **FHS** (Gaussian QML fit, then bootstrap of the training standardized residuals `ε/(σ·f)`). Normal and FHS share the same fit |
| U-shape | `f(m) = 1 + A·exp(−B·(m−1))`, m = 1…30, fitted by least squares to the training standardized residuals \|ε/σ\| (variant `resid`, D-012). f = 1 after 10:00 |
| 1-step PIT | Exact: `F((r_t − μ_t) / (σ_t·f_m))`, F = Φ, standardized t CDF, or the FHS residual ECDF (mid-rank) |
| Multi-step | `simular_trayectorias` (D-013). The shock `f·e` feeds the variance recursion. High/low from the same 20-step bridge as RUN-002 |
| Tests | As in RUN-002 (Kupiec in logs, Christoffersen, KS, Holm over 30 horizons, "⚠️ inestable" if > 20 % of days reject). New: `hit_lo` / `hit_hi` = share below the 2.5th / above the 97.5th percentile |
| Ablation | `scripts/ablation_run003.py`: same code (lib cell of the notebook), data, seed and settings, with zero mean. Output `results/RUN-003/ablation*.csv` |
| Unit tests | `python -m pytest tests -q` → 5 passed (2 bridge, 3 simulator: arch re-filters a simulated path and returns σ_t and the residuals to 1e-9) |

**Data quality.** One isolated print: 2026-11-10 13:00, close 178.67 (+6.32 %), next bar opens
at 167.54 (−6.38 %). It is in the test day 11-10 and in the training windows of 11-11 and 11-12.
Those two days have the largest constant-σ benchmark of the sample (0.361 and 0.352 %/min; every
other day is ≤ 0.278) and the lowest ν (4.9 and 4.7). The "regime shift around 2026-11-11" in
F-008 is therefore partly this print. A real rise is still there: σ-constant goes from
0.06–0.09 (Oct) to 0.15–0.28 (from 11-06). The main run keeps the print, so it stays comparable
with RUN-002. F-011 repeats the comparison without the three affected days.

**Market regime.** NVDA fell from 221.80 to 149.29 (−33 %) over the 24 days. The sum of the
open-to-close returns is −30.5 %, and 15 of 24 days closed below their open. This matters for
the mean model (F-010 c).

<a id="f-010"></a>

### F-010 — Fat tails (t / FHS) with AR(1) mean: results

**a) 1-step (D-008b, n = 8,558; opening = m ≤ 30, n = 660; rest n = 7,898)**

| Model | Segment | hit rate (lo / hi) | Kupiec p | Christ. p | KS D | KS p | days Kupiec-rej. |
|-------|---------|--------------------|----------|-----------|------|------|------------------|
| t | all | 4.90 % (2.55 / 2.35) | 0.658 | 0.430 | 0.0152 | 0.037 | 13.6 % |
| t | opening | 8.48 % (3.94 / 4.55) | 0.0002 | 0.547 | 0.0702 | 0.003 | 18.2 % |
| t | rest | 4.60 % (2.43 / 2.17) | 0.095 | 0.739 | 0.0114 | 0.250 | 22.7 % ⚠️ |
| FHS | all | 5.57 % (2.62 / 2.96) | 0.017 | 0.492 | 0.0089 | 0.505 | 27.3 % ⚠️ |
| FHS | opening | 8.48 % (3.94 / 4.55) | 0.0002 | 0.904 | 0.0509 | 0.064 | 18.2 % |
| FHS | rest | 5.33 % (2.51 / 2.82) | 0.182 | 0.575 | 0.0069 | 0.850 | 27.3 % ⚠️ |

Outside the opening both fat-tailed models give a PIT that KS cannot tell from uniform (t: p =
0.25, FHS: p = 0.85). The "⚠️ inestable" flags come from the per-day Kupiec count (24 obs/day in
the opening, ~360 in the rest). The pooled Kupiec does not reject in the rest segment for either
model.

**b) Cumulative return (D-008a), close, n = 528 per horizon**

| h | t: hit (lo / hi) | t: Kupiec p | t: KS D / p | FHS: hit (lo / hi) | FHS: Kupiec p | FHS: KS D / p |
|---|------------------|-------------|-------------|--------------------|---------------|---------------|
| 1 | 6.44 % (2.65 / 3.79) | 0.145 | 0.050 / 0.132 | 8.14 % (3.22 / 4.92) | 0.002 | 0.048 / 0.162 |
| 2 | 6.44 % (3.41 / 3.03) | 0.145 | 0.057 / 0.064 | 6.25 % (3.22 / 3.03) | 0.204 | 0.053 / 0.101 |
| 5 | 5.30 % (2.65 / 2.65) | 0.752 | 0.030 / 0.711 | 5.49 % (2.46 / 3.03) | 0.609 | 0.040 / 0.346 |
| 10 | 6.25 % (2.65 / 3.60) | 0.204 | 0.030 / 0.710 | 5.68 % (2.84 / 2.84) | 0.481 | 0.031 / 0.664 |
| 15 | 6.06 % (1.89 / 4.17) | 0.279 | 0.032 / 0.624 | 5.87 % (2.08 / 3.79) | 0.371 | 0.039 / 0.395 |
| 20 | 4.36 % (1.89 / 2.46) | 0.488 | 0.024 / 0.906 | 4.17 % (1.89 / 2.27) | 0.366 | 0.033 / 0.605 |
| 25 | 4.55 % (2.08 / 2.46) | 0.627 | 0.027 / 0.827 | 4.73 % (2.46 / 2.27) | 0.778 | 0.041 / 0.343 |
| 30 | 4.36 % (2.27 / 2.08) | 0.488 | 0.049 / 0.159 | 4.36 % (2.08 / 2.27) | 0.488 | 0.031 / 0.694 |
| **1…30** | mean 5.31 % | Holm rej. **0/30** | KS Holm rej. **0/30**, mean D 0.033 | mean 5.22 % | Holm rej. **0/30** (min p 0.068, h = 1) | KS Holm rej. **0/30**, mean D 0.034 |

No horizon is flagged "⚠️ inestable" for either model. Christoffersen rejects at raw 5 % at 3 of
30 horizons for each (overlapping origins, R-09). Full tables: `results/RUN-003/{t,FHS}_close.csv`.

**High / low (bridge).** t: Kupiec-Holm rejects only high h = 1. KS-Holm rejects high h = 1 and
low h = 1, 2. FHS: Kupiec-Holm rejects only high h = 1. KS-Holm rejects none. The remaining
problem sits in the first minute, which is where the discrete bridge bias (R-06) and the 09:31
problem (below) both act.

**c) Estimated parameters (22 training windows)**

| Parameter | Normal / FHS fit | t fit |
|-----------|------------------|-------|
| ν | — | median **8.73**, range 4.67–11.47 (the two lowest: windows with the isolated print) |
| φ (AR lag) | median +0.0065, p < 0.05 in 3/22 windows | median −0.0011, p < 0.05 in 3/22 |
| μ (constant, %/min) | median −0.0042, p < 0.05 in 7/22 | median −0.0045 (≈ −1.74 %/day), negative in 21/22 |
| U-shape A / B | median 1.35 / 0.233 | median 1.72 / 0.266. A at its bound 3.0 in 9/22 windows |
| Excess kurtosis of training z | median 1.29 | median 1.33 |
| In-sample log-likelihood t − Normal | — | median **+15.1** per window, t higher in **22/22** |

The AR(1) term does nothing: φ ≈ 0 and is significant in 3 of 22 windows, about what chance
gives. What the mean model adds is the **constant**. It is negative in 21 of 22 windows because
the test month was a −33 % fall (see ablation in F-011). That is a regime effect. In a flat or
rising month, a 2-day drift estimate of about −1.7 %/day would shift every forecast the wrong
way. It should not be read as a structural improvement.

**d) Opening (m ≤ 30), 1-step, t model, by U-shape estimator** (`sensibilidad_u_shape.csv`)

| Minutes (n) | `libre` (v3.2): hit / KS D | `param` (raw \|r\|) | `resid` (main) | none |
|-------------|----------------------------|---------------------|----------------|------|
| m = 1 (22) | 22.7 % / 0.144 | 18.2 % / 0.144 | 18.2 % / 0.144 | 40.9 % / 0.284 |
| m = 2–3 (44) | 13.6 % / 0.098 | 2.3 % / 0.086 | 13.6 % / 0.173 | 50.0 % / 0.287 |
| m = 4–10 (154) | 4.5 % / 0.083 | 0.6 % / 0.126 | 12.3 % / 0.078 | 21.4 % / 0.127 |
| m = 11–30 (440) | 2.3 % / 0.117 | 0.7 % / 0.108 | 6.1 % / 0.074 | 7.0 % / 0.085 |
| all opening (660) | 4.2 % / 0.097 | 1.4 % / 0.099 | 8.5 % / **0.070** | 14.4 % / 0.093 |

- RUN-002's acceptable 4.1 % opening hit rate was **offsetting errors**: about 23 % at 09:31 and
  14 % at m = 2–3, against 2 % at m = 11–30.
- The raw-|r| profile, free or parametric, stays near 2 up to m = 30. The EGARCH filter already
  tracks most of that rise (D-012), so the range is too wide after the first few minutes.
- The residual-based profile has the most uniform opening PIT (lowest KS D), but it is too narrow
  at m = 2–10.
- **09:31 fails under every estimator** (18–41 %). The f(1) cap of 4 binds, and σ at 09:31 is
  carried over from the previous close. A smooth decay cannot repair that minute: it needs
  information about the open itself (M-03).

The `resid` target was chosen after this table was seen (D-012). The opening numbers of RUN-003
are therefore optimistic.

**e) Synthetic check for the v3.3 specification (G-04).** DGP: AR(1)-EGARCH-t with
μ = −0.003, φ = −0.02, ω = −0.065, α = 0.158, γ = −0.018, β = 0.985, ν = 6, generated by arch's
own simulator. GATE-t, GATE-FHS and POWER-N use the same synthetic data.

| Run | 1-step: hit / Kupiec p / KS D / KS p | Close: KS-Holm rej. | High / low: min KS p (Holm) | Verdict |
|-----|--------------------------------------|---------------------|-----------------------------|---------|
| GATE-t (fit t) | 5.36 % / 0.127 / 0.0070 / 0.790 | 0/30 | 1.0 / 1.0 | ✅ uniform. ν̂ median 5.50 |
| GATE-FHS (fit QML + FHS) | 5.07 % / 0.763 / 0.0062 / 0.898 | 0/30 | 1.0 / 1.0 | ✅ uniform |
| POWER-N (fit Normal) | 5.57 % / 0.017 / 0.0363 / 3e-10 | **0/30** | 1.0 / 1.0 | ❌ rejected (as intended) |
| AUX-t (true parameters) | 5.29 % / 0.217 / 0.0077 / 0.688 | 0/30 | 1.0 / 1.0 | ✅ uniform |
| DIAG-t (U-shape in DGP, `resid` ON) | 5.00 % / 0.996 / 0.0077 / 0.693 | 0/30 | 0.81 / 1.0 | ✅ uniform. Opening KS p = 0.79 (RUN-002 DIAG: < 1e-4) |

The v3.3 machinery gives uniform PITs when the model is right. The Normal model on t data is
caught by the 1-step test but **not** by the cumulative test at any horizon. Over 30 minutes the
sum of t shocks is close to Gaussian, and 528 overlapping origins per horizon are not enough to
see the tails. With the parametric U-shape, DIAG now passes in the opening. RUN-002's DIAG
failure there was estimation noise (R-08), and two parameters remove it.

<a id="f-011"></a>

### F-011 — Normal vs fat tails: direct PIT / KS comparison

All three RUN-003 models share the AR(1) mean, the `resid` U-shape, the simulator and the data.
Only the innovation distribution differs. RUN-002 (v3.2: zero mean, Normal, free U-shape, arch
simulator) is shown for reference.

| Metric | Normal | t | FHS | RUN-002 |
|--------|--------|---|-----|---------|
| 1-step all: hit rate | 4.65 % | 4.90 % | 5.57 % | 4.35 % |
| 1-step all: Kupiec p | 0.134 | **0.658** | 0.017 | 0.005 |
| 1-step all: KS D / p | 0.0384 / < 1e-4 | 0.0152 / 0.037 | **0.0089 / 0.505** | 0.0480 / < 1e-4 |
| 1-step rest (m > 30): KS D / p | 0.0415 / < 1e-4 | 0.0114 / 0.250 | **0.0069 / 0.850** | — |
| 1-step opening: hit / KS D / KS p | 7.12 % / 0.029 / 0.632 | 8.48 % / 0.070 / 0.003 | 8.48 % / 0.051 / 0.064 | 4.09 % / 0.119 / — |
| Close: mean hit rate (lo / hi) | 4.45 % (2.00 / 2.45) | 5.31 % (2.34 / 2.97) | 5.22 % (2.34 / 2.89) | 4.26 % |
| Close: Kupiec-Holm rejections | 0/30 | 0/30 | 0/30 | 0/30 |
| Close: KS-Holm rejections | 0/30 | 0/30 | 0/30 | **24/30** |
| Close: mean KS D | 0.046 | **0.033** | 0.034 | 0.096 |
| High: mean hit / KS-Holm rej. / mean KS D | 4.63 % / 0 / 0.044 | 5.61 % / 1 / 0.032 | 5.45 % / 0 / 0.033 | — |
| Low: mean hit / KS-Holm rej. / mean KS D | 4.36 % / 3 / 0.052 | 5.18 % / 2 / 0.039 | 5.18 % / 0 / 0.039 | — |

PIT histograms: `results/RUN-003/pit_real_F011.png` (1-step, close h = 1/5/30, high, low; three
models overlaid). Hit rate and KS D per horizon: `results/RUN-003/hit_ks_por_h.png`.

**Ablation: where does the improvement over RUN-002 come from?** (`scripts/ablation_run003.py`,
same settings)

| Configuration | 1-step all: KS D | 1-step rest: KS D | Close: KS-Holm rej. | Close: mean KS D | Close: hit lo / hi |
|---------------|------------------|-------------------|---------------------|------------------|--------------------|
| Zero mean, Normal, `libre` (≈ RUN-002 on the v3.3 simulator) | 0.0480 | 0.0453 | 29/30 | 0.105 | 2.39 / 1.63 % |
| Zero mean, Normal, `resid` | 0.0410 | 0.0453 | 22/30 | 0.092 | 2.59 / 1.93 % |
| Zero mean, t, `resid` | 0.0213 | 0.0245 | 16/30 | 0.080 | 2.87 / 2.32 % |
| AR(1), Normal, `resid` (RUN-003 Normal) | 0.0384 | 0.0415 | 0/30 | 0.046 | 2.00 / 2.45 % |
| AR(1), t, `resid` (RUN-003 t) | 0.0152 | 0.0114 | 0/30 | 0.033 | 2.34 / 2.97 % |

With zero mean the cumulative PIT is centred at 0.459, not 0.5 (realized returns sit below the
forecast median), and lower-tail hits exceed upper-tail hits.

**Same comparison without the three days touched by the isolated print** (11-10, 11-11, 11-12;
19 test days, `comparacion_F011_sin_tick.csv`)

| Metric | Normal | t | FHS |
|--------|--------|---|-----|
| 1-step all: hit / Kupiec p / KS D / KS p | 4.84 % / 0.536 / 0.024 / 0.0003 | 4.84 % / 0.536 / 0.016 / 0.053 | 5.47 % / 0.070 / 0.010 / 0.423 |
| 1-step rest: KS D / p | 0.027 / 0.0001 | 0.014 / 0.132 | 0.008 / 0.737 |
| Close: KS-Holm rej. / mean KS D / mean hit | 0 / 0.036 / 5.01 % | 0 / 0.034 / 5.49 % | 0 / 0.038 / 5.86 % |

Dropping those days narrows the Normal's 1-step gap (KS D 0.038 → 0.024) but does not close it:
the Normal is still rejected (p = 0.0003), and t and FHS are not.

**Conclusions.**

1. **The hump-shaped 1-step PIT of RUN-002 was the Gaussian tail assumption.** With everything
   else fixed, t and FHS cut KS D by 2.5–4.5× (outside the opening 0.042 → 0.011 / 0.007) and
   the PIT becomes statistically uniform outside the opening. The in-sample likelihood agrees:
   t beats Normal in 22/22 windows. This holds in the ablation without the mean term too
   (0.045 → 0.025) and without the print days.
2. **t vs FHS.** FHS has the flattest PIT (KS p = 0.85 outside the opening) but slightly too
   many hits (5.3–5.6 %, Kupiec p = 0.017 pooled). Its tails come from only ~780 training
   residuals. t is better calibrated at the 95 % interval (4.9 %, Kupiec p = 0.66) and has a
   slightly less uniform body. Neither is rejected outside the opening. On the cumulative return
   they are equivalent.
3. **The cumulative close improved mostly through the constant mean, not the tails.** With zero
   mean, KS-Holm rejections go 29 → 22 → 16 (free → `resid` U-shape → t). Adding μ takes all
   three models to 0/30. μ is negative in 21/22 windows because the month was a −33 % fall, so
   this improvement is specific to the regime (F-010 c). AR(1) itself contributes nothing (φ ≈ 0).
4. **The cumulative test cannot rank tail models here.** The synthetic POWER-N run shows it does
   not reject a Normal model on t data at any horizon. "0/30 rejections" on the close is
   necessary, not sufficient. The 1-step test is the one that discriminates.
5. **The opening is not fixed.** All three models over-reject there (7–8.5 % hits, Kupiec
   p ≤ 0.02). The Normal's opening KS (p = 0.63) is better than t/FHS. Probably, with a too-narrow opening
   factor, the Normal's misses in the body partly offset its missing tails: offsetting errors
   again, not a better model. The m = 1 failure needs opening information (M-03). The
   m = 2–10 under-coverage of the `resid` profile is an estimation question (2 training days;
   A at its bound in 9/22 windows).

## RUN-004 — zero mean, overnight gap (M-03), expanding opening layer

**Setup common to F-012 and F-013**

| Item | Value |
|------|-------|
| Notebook | `notebooks/modelo1.ipynb` v3.4 (M-02 + M-03). Code SHA-256 `141a37d1038a51cc516ae8964e37f8ee7da64c8850d2d143aa9e2bd69670f3f1`. Executed 2026-11-27 20:45. v3.3 archived as `notebooks/archive/modelo1_v3.3.ipynb` |
| Decisions | D-014 (zero mean), D-015 (M-03 design), D-016 (expanding window, bounds), D-017 (bad-tick cleaning), D-018 (git) |
| Data | Same 24 days. One isolated print repaired at load time: 2026-11-10 13:00, close 178.67 → 167.72 (`ticks_reparados.csv`). The 2026-11-12 09:30 bar is kept. Gap NaN on 10-21 (first day) and 10-30 (10-28 and 10-29 missing in the database, L-008) |
| Walk-forward | Same as RUN-003: 22 test days, EGARCH fitted on the 2 previous days, D-008a 528 origins × 30 h = 15,840 obs (10,000 paths), D-008b 8,558 obs |
| Mean / variance | **Zero mean** + EGARCH(1,1) (GARCH(1,1) fallback, D-004). Innovations t (main), FHS, Normal |
| Opening layer | `f_d(m) = 1 + (A + C·x_d)·exp(−B·(m−1))`, m = 1…30, f = 1 afterwards. `x_d = ln(1 + \|gap_d\|)`, `gap_d = 100·ln(O_{09:30,d} / C_{15:59,d−1})` (known at 09:30). Least squares on \|z\| / mean\|z\| over **all** previous days (expanding), residuals filtered with the current window's EGARCH. A, C ∈ [0, 10], B ∈ [0.01, 3]. C is fitted only when the pool has ≥ 5 days with a gap; a test day without a gap uses the pool median x. The simulator feeds `f·e` into the variance recursion (D-013) |
| Why not `arch_model(x=…)` | In arch 8.0 `x` enters only the **mean** (ARX / LS). There is no EGARCH-X variance regressor, so the gap enters through the opening factor (D-015) |
| Variants | `t`, `FHS`, `Normal`: v3.4 layer. `t-sinGap`: same, C = 0. `t-rolling`: the v3.3 layer (2 training days, A ≤ 3, no gap) on zero mean and cleaned data |
| Unit tests | `python -m pytest tests -q` → 10 passed (5 new in `tests/test_apertura.py`: tick repair and idempotence, persistent jumps untouched, gap NaN rules incl. Thanksgiving, recovery of A/B/C, default factor) |

<a id="f-012"></a>

### F-012 — Constant mean μ (RUN-003): regime/beta capture, not predictive

> **Label: regime/beta capture, not predictive.** The RUN-003 numbers with μ stay in F-010 /
> F-011 for the record. Production uses zero mean from v3.4 on (D-014). A stochastic mean or
> drift model is left for a much later phase.

**What μ bought** (t model; FHS shown because it gets the same drift another way)

| Metric | RUN-003 t (AR(1) + μ) | RUN-003 t, zero mean (ablation) | RUN-004 `t-rolling` (zero mean, cleaned) | RUN-004 `t` (main) | RUN-004 FHS (zero mean) |
|--------|-----------------------|---------------------------------|------------------------------------------|--------------------|-------------------------|
| Close: KS-Holm rejections | **0/30** | 16/30 | 16/30 | 16/30 | **0/30** |
| Close: mean KS D | 0.033 | 0.080 | 0.079 | 0.079 | 0.034 |
| Close: mean PIT | — | 0.459 | 0.459 | 0.459 | 0.498 |
| Close: hit lo / hi | 2.34 / 2.97 % | 2.87 / 2.32 % | 2.89 / 2.31 % | 2.58 / 2.01 % | 2.05 / 3.04 % |
| 1-step rest (m > 30): KS D / p | 0.0114 / 0.250 | 0.0245 / 0.0002 | 0.0246 / 0.0001 | 0.0246 / 0.0001 | 0.0044 / 0.998 |

The zero-mean rows agree to the third decimal across code versions, cleaning and opening layers,
so the gap to the first column is μ alone. On the t close, the rejections sit at h = 15–30: the
drift grows like h while the forecast spread grows like √h. With 7,898 observations μ is
visible even at 1 minute.

**Why it is not a predictive result**

1. μ is the month's drift. NVDA fell 33 % in 24 days; μ̂ was negative in 21 of 22 windows,
   median −0.0045 %/min (≈ −1.7 %/day).
2. It is not estimable per window. With σ ≈ 0.15–0.28 %/min and 780 training returns, the
   standard error of the mean is 0.005–0.010 %/min, as large as μ̂ itself. μ̂ was significant at
   5 % in only 7 of 22 windows (Normal fit). The forecasts gained because the fall lasted the
   whole month, not because a 2-day drift predicts the next day.
3. It was never tested against a reversal. In a flat or rising month the same estimator shifts
   every forecast down by about 1.7 %/day.

**FHS gets the drift through its residual pool.** FHS has zero mean in the fit, but it bootstraps
the training residuals `z = ε/(σ·f)` without centring them. In this month their sample mean is
negative, so the draws carry the training drift. That is why FHS under zero mean still has 0/30
close rejections, a mean PIT of 0.498, more upper-tail than lower-tail hits, and a 1-step rest
KS p of 0.998. Its good cumulative numbers are therefore partly the same regime capture. A
centred pool would separate the two effects; it was not run in v3.4.

**Interpretation of the cumulative rejections (added 2026-11-27, D-019).**

> **The failure at cumulative horizons comes from the trending market regime, not from the
> variance specification. The model is calibrated for volatility, not to predict long-run
> direction.**

The evidence for this reading:

1. **Coverage holds at every horizon.** Kupiec-Holm rejects 0/30 on the close for every
   zero-mean variant (F-013 g). A misspecified variance would show up as too many or too few
   hits, and it does not.
2. **The rejections are a shift, not a width problem.** The mean close PIT is 0.459 rather than
   0.5, and lower-tail hits exceed upper-tail hits (2.58 % against 2.01 %). Realized returns sit
   below the median of a correctly sized distribution.
3. **They grow with the horizon.** The rejections are at h = 15–30 only. A drift accumulates
   like h, while the forecast spread grows like √h.
4. **The variance side does not change them.** The zero-mean results agree to the third decimal
   across three different opening layers (t, t-sinGap, t-rolling) and across code versions
   (RUN-003 ablation). Adding a constant mean, without touching the variance, removes all of
   them (0/30 in RUN-003).

The same drift explains the rest-of-day 1-step KS rejection under t (D = 0.025, against 0.011
with μ), while the 1-step hit rate is 4.57 %. Per D-019, the model is **not** changed to remove
these rejections. Zero mean is the intended specification for a volatility forecast at this
frequency.

<a id="f-013"></a>

### F-013 — M-02 + M-03 final results (zero mean, gap, expanding layer)

**a) Synthetic gate (G-04).** DGP: zero-mean EGARCH-t (ω = −0.065, α = 0.158, γ = −0.018,
β = 0.985, ν = 6) from arch's simulator, opening layer A = 1.5, B = 0.25, C = 1.0, gaps
2 %·t(3).

| Run | 1-step all: hit / Kupiec p / KS D / KS p | Opening: hit / KS p | Close, high, low: min KS p (Holm) | Layer, last 5 days | Verdict |
|-----|------------------------------------------|---------------------|-----------------------------------|--------------------|---------|
| GATE-t (fit t, v3.4 layer) | 4.98 % / 0.925 / 0.0081 / 0.629 | 5.00 % / 0.066 | 1 / 1 / 1 | A 0.75, B 0.364, C 1.33. ν̂ median 6.34 | ✅ uniform |
| GATE-FHS | 4.77 % / 0.320 / 0.0095 / 0.425 | 4.09 % / 0.117 | 1 / 1 / 1 | — | ✅ uniform |
| DIAG-sinGap (fit without gap) | 4.99 % / 0.964 / 0.0077 / 0.684 | 5.15 % / 0.107 | 1 / 1 / 1 | A 2.18, B 0.409, C 0 | ✅ uniform |

The v3.4 machinery gives uniform PITs under the right model. Two warnings come with it. First,
the fit recovers the sum A + C·x better than A and C apart (0.75 / 1.33 against 1.5 / 1.0).
Second, DIAG-sinGap also passes: with 22 days × 30 opening minutes, **the tests cannot detect a
missing gap term even when the gap is real**. Test PITs alone cannot prove or disprove M-03 here.

**b) 1-step (D-008b): all (n = 8,558), opening m ≤ 30 (n = 660), rest (n = 7,898)**

| Model | All: hit (lo / hi), Kupiec p, KS D / p | Opening: hit (lo / hi), Kupiec p, KS D / p | Rest: hit, KS D / p |
|-------|----------------------------------------|--------------------------------------------|---------------------|
| **t** (main) | 4.62 % (2.56 / 2.06), 0.099, 0.0228 / 0.0003 | **5.15 %** (2.73 / 2.42), **0.859**, 0.045 / **0.132** | 4.57 %, 0.0246 / 0.0001 |
| FHS | 5.38 % (2.49 / 2.89), 0.116, 0.0066 / 0.846 | 6.21 % (2.73 / 3.48), 0.168, 0.053 / 0.050 | 5.31 %, 0.0044 / 0.998 |
| Normal | 4.83 % (2.66 / 2.16), 0.457, 0.0273 / < 1e-4 | 5.61 % (2.88 / 2.73), 0.483, 0.027 / 0.709 | 4.76 %, 0.0304 / < 1e-4 |
| t-sinGap | 4.64 % (2.56 / 2.08), 0.121, 0.0227 / 0.0003 | 5.45 % (2.73 / 2.73), 0.597, 0.045 / 0.138 | as t |
| t-rolling (v3.3 layer) | 4.79 % (2.65 / 2.14), 0.371, 0.0236 / 0.0001 | 7.42 % (3.94 / 3.48), 0.0075, 0.061 / 0.015 | as t |
| RUN-003 t (AR + μ) | 4.90 % (2.55 / 2.35), 0.658, 0.0152 / 0.037 | 8.48 % (3.94 / 4.55), 0.0002, 0.070 / 0.003 | 4.60 %, 0.0114 / 0.250 |

The rest segment does not depend on the opening layer (t, t-sinGap and t-rolling are identical
there). Its KS rejection under t is the drift of F-012, not the tails: the hit rate is 4.57 %.

**c) Opening by minute block, 1-step: hit rate (lo / hi)**

| Minutes (n) | t | t-sinGap | t-rolling | FHS | Normal | RUN-003 t |
|-------------|---|----------|-----------|-----|--------|-----------|
| m = 1, 09:31 (22) | **4.5 %** (0 / 4.5) | 13.6 % (4.5 / 9.1) | 22.7 % (9.1 / 13.6) | 4.5 % | 4.5 % | 18.2 % |
| m = 2–3 (44) | 2.3 % | 2.3 % | 13.6 % | 6.8 % | 6.8 % | 13.6 % |
| m = 4–10 (154) | 7.1 % (4.5 / 2.6) | 6.5 % | 9.7 % | 7.8 % | 7.8 % | 12.3 % |
| m = 11–30 (440) | 4.8 % | 5.0 % | 5.2 % | 5.7 % | 4.8 % | 6.1 % |
| all opening (660): KS p | 0.132 | 0.138 | 0.015 | 0.050 | 0.709 | 0.003 |

Table: `results/RUN-004/apertura_por_tramo.csv`. On 22 observations, 1 hit against 3 is not a
significant difference (expected 1.1).

**d) 09:31 day by day** (`apertura_0931_por_dia.csv`; |r|/σ = realized 09:31 return over the
EGARCH σ before the opening factor; a hit is u < 0.025 or u > 0.975)

| Day | gap % | \|r\|/σ | t-rolling: f(1) / u | t-sinGap: f(1) / u | t: f(1) / u |
|-----|-------|---------|---------------------|--------------------|-------------|
| 10-23 | −0.64 | 3.60 | 4.00 / 0.836 | 4.92 / 0.789 | 4.92 / 0.789 |
| 10-26 | +1.13 | 0.36 | 3.84 / 0.540 | 5.08 / 0.531 | 5.08 / 0.531 |
| 10-27 | +1.07 | 0.45 | 1.96 / 0.599 | 3.83 / 0.551 | 3.83 / 0.551 |
| 10-30 | NaN | 3.67 | 1.84 / **0.025** | 3.43 / 0.130 | 3.43 / 0.130 |
| 11-02 | +1.35 | 4.13 | 2.91 / 0.068 | 3.71 / 0.114 | 3.71 / 0.114 |
| 11-03 | +2.76 | 1.68 | 3.42 / 0.710 | 3.81 / 0.691 | 5.00 / 0.649 |
| 11-04 | −1.46 | 4.78 | 2.59 / 0.033 | 3.84 / 0.097 | 3.90 / 0.101 |
| 11-05 | −2.13 | 0.65 | 3.42 / 0.416 | 4.03 / 0.429 | 4.57 / 0.437 |
| 11-06 | +5.12 | 1.49 | 1.82 / 0.808 | 3.65 / 0.670 | 3.95 / 0.658 |
| 11-09 | −8.27 | 5.72 | 1.70 / **0.998** | 3.58 / 0.948 | 3.58 / 0.948 |
| 11-10 | −2.62 | 1.31 | 4.00 / 0.353 | 3.90 / 0.350 | 4.19 / 0.359 |
| 11-11 | +2.30 | 0.30 | 3.02 / 0.543 | 3.83 / 0.534 | 4.00 / 0.533 |
| 11-12 | −15.23 | 22.79 | 2.06 / **1.000** | 3.67 / **1.000** | 5.01 / **1.000** |
| 11-13 | +2.29 | 0.72 | 4.00 / 0.584 | 5.10 / 0.566 | 6.46 / 0.553 |
| 11-16 | −2.37 | 3.56 | 2.53 / 0.071 | 4.81 / 0.208 | 5.81 / 0.249 |
| 11-17 | +0.48 | 0.23 | 2.38 / 0.457 | 4.56 / 0.478 | 2.55 / 0.460 |
| 11-18 | +2.37 | 1.14 | 1.88 / 0.256 | 4.18 / 0.383 | 5.58 / 0.412 |
| 11-19 | +2.24 | 8.00 | 1.77 / **1.000** | 3.96 / **0.976** | 5.09 / 0.945 |
| 11-20 | −1.68 | 1.73 | 4.00 / 0.319 | 4.27 / 0.330 | 4.63 / 0.342 |
| 11-23 | +28.36 | 0.50 | 2.41 / 0.408 | 4.19 / 0.447 | 12.04 / 0.481 |
| 11-24 | −3.34 | 8.45 | 1.38 / **0.000** | 4.13 / **0.023** | 4.61 / 0.033 |
| 11-25 | −7.65 | 1.14 | 4.00 / 0.376 | 4.38 / 0.387 | 6.18 / 0.419 |

- **t-rolling misses 5 of 22 days**, mostly because its f(1) falls to 1.4–2.1 on days with a
  small 2-day A. The expanding layer keeps f(1) at 3.4–5.1 and removes 2 of them.
- **The gap removes 11-19 and 11-24**, two days with modest gaps (+2.2 %, −3.3 %). On 11-24 the
  PIT moves from 0.023 to 0.033, just inside the band. The two biggest gaps did not need it:
  11-23 (+28 %) had a calm 09:31 (0.5σ), so f(1) = 12 only widened the interval.
- **The remaining hit is 11-12**, the kept 09:30 bar (D-017): S0 = 149.28 and the 09:31 bar
  opens at 153.40. No variance model gives that 22.8σ move a finite PIT.
- Across days, the Spearman correlation between |gap| and |r|/σ at 09:31 is 0.29 (p = 0.20,
  21 days); without 11-12 it is 0.21 (p = 0.38).
- On typical days the 09:31 interval is wide: median |r|/σ is 1.5 against a median f(1) of 4.6
  for t. 13 of 22 PITs fall in the central half (11 expected), so the over-width is not
  significant.

**e) Opening-layer parameters, 22 windows** (`parametros_capa.csv`, `t_wf_log.csv`,
`parametros_capa_por_dia.png`)

| | t-rolling (2 days, A ≤ 3) | t-sinGap (expanding) | t (expanding + gap) |
|-|---------------------------|----------------------|---------------------|
| A: median (range) | 1.56 (0.38–3.00), at the bound 5/22 | **3.00 (2.43–4.10)** | 1.89 (0–4.08), A ≈ 0 on 7/22 |
| B: median (range) | 0.27 (0.06–2.37) | **0.29 (0.23–0.89)**; 0.23–0.39 after the first 3 windows | 0.30 (0.20–0.89) |
| C: median (max), days C > 0 | — | — | 1.15 (4.58), 16/22 |
| f(1): median (max) | 2.56 (4.00) | 4.00 (5.10) | 4.62 (12.04) |
| ν (t fit): median (range) | 8.98 (5.62–11.47) | same | same |

- **Without the gap, the expanding window stabilizes A and B** as intended (D-016). A sits
  above 3 in 11 of 22 windows, so the v3.3 bound A ≤ 3 was binding, not the noise.
- **With the gap, A and C are not separately identified.** x_d is 0.4–1.5 on most days (median
  1.19), so C·x acts almost like a constant, and the fit splits one amplitude between A and C.
  When 11-12 (−15 %) enters the pool, A drops to 0 and C rises from 0.77 to 4.58. When 11-23
  (+28 %) enters, A comes back to 1.6 and C falls to 1.3 (L-009). The total f(1) stays at
  3.6–6.5 except on 11-23 (12.0) and 11-17 (2.55: small gap with A = 0).
- ν no longer drops below 5.6. The two lowest values of RUN-003 (4.7, 4.9) came from windows
  with the repaired print.

**f) Sensitivity of the opening (1-step, t model, one setting changed at a time;
`sensibilidad_capa_apertura.csv`)**

| Opening layer | m = 1 hit | Opening hit | Opening KS p |
|---------------|-----------|-------------|--------------|
| rolling 2 days, A ≤ 3 (v3.3) | 22.7 % | 7.42 % | 0.015 |
| expanding, A ≤ 3 | 13.6 % | 5.30 % | 0.146 |
| expanding, A ≤ 10 | 13.6 % | 5.45 % | 0.137 |
| expanding, A ≤ 3 + gap, C ≤ 3 | 4.5 % | 5.00 % | 0.158 |
| **expanding, A ≤ 10 + gap, C ≤ 10 (main)** | 4.5 % | 5.15 % | 0.132 |
| expanding, A ≤ 10 + 09:30 range | 13.6 % | 5.45 % | 0.137 |

The expanding window does most of the work (7.4 % → 5.3–5.5 %). The bound (3 or 10) barely
changes the test PITs; it was chosen from training-side estimates (D-016). The 09:30 bar range,
the other M-03 covariate, adds nothing: its fitted C is essentially 0.

**g) Cumulative return (D-008a), n = 528 per horizon**

| Metric | t | FHS | Normal | t-sinGap | t-rolling | RUN-003 t (AR + μ) |
|--------|---|-----|--------|----------|-----------|--------------------|
| Close: mean hit (lo / hi) | 4.60 % (2.58 / 2.01) | 5.08 % (2.05 / 3.04) | 4.36 % (2.47 / 1.89) | 4.60 % | 5.20 % (2.89 / 2.31) | 5.31 % (2.34 / 2.97) |
| Close: Kupiec-Holm rej. | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 | 0/30 |
| Close: KS-Holm rej. | 16/30 (h = 15–30) | 0/30 | 17/30 | 16/30 | 16/30 | 0/30 |
| Close: mean KS D / mean PIT | 0.079 / 0.459 | 0.034 / 0.498 | 0.084 / 0.457 | 0.079 / 0.460 | 0.079 / 0.459 | 0.033 / — |
| High: KS-Holm rej. | 16/30 (h = 1, 16–30) | 1/30 (h = 1) | 16/30 | 16/30 | 16/30 | 1/30 |
| Low: KS-Holm rej. | 25/30 | 1/30 (h = 1) | 21/30 | 25/30 | 25/30 | 2/30 |

Interval coverage holds at every horizon for every variant (Kupiec-Holm 0/30 on the close). The
KS rejections of the zero-mean t and Normal are the drift of F-012. FHS rejects only the first
minute of high and low (bridge bias, R-06).

**Figures** (`results/RUN-004/`)

- `pit_apertura_0931.png`: 09:31 PIT per day (t, t-sinGap, t-rolling), 1-step PIT histograms for
  m = 2–10 and m = 11–30, and the 09:31 move (|r|/σ) against |gap| with each model's f(1).
- `pit_real_F013.png`: 1-step, close h = 1/5/30, high and low PIT histograms, all variants.
- `pit_synthetic_gate.png`: the same for GATE-t, GATE-FHS and DIAG-sinGap.
- `parametros_capa_por_dia.png`: A, B and C per window.
- `hit_ks_por_h.png`: hit rate and KS D per horizon.

**Conclusions**

1. **The opening is calibrated at the 95 % level for the first time.** t: 5.15 % hits in the
   first 30 minutes (Kupiec p = 0.86, KS p = 0.13), against 8.48 % in RUN-003 and 7.42 % for the
   v3.3 layer on the same zero-mean, cleaned data. At 09:31: 1 of 22 hits, and that one is the
   kept 11-12 bar.
2. **Most of the gain is the expanding window, not the gap.** Without the gap the opening hit
   rate is already 5.45 %, and m = 2–10 goes from 13.6 / 9.7 % to 2.3 / 6.5 %.
3. **The gap's effect is not established.** It changes 09:31 from 3 hits to 1 out of 22, which
   is not significant, and the synthetic DIAG-sinGap run shows these tests could not detect a
   missing gap term even if it were real. The correlation between |gap| and the 09:31 move is
   0.29 (p = 0.20). The gap stays in the main model because the training-side fit uses it (C > 0
   in 16 of 22 windows) and it costs nothing on the test PITs. This is a design choice, not a
   result.
4. **A and B are stable without the gap; with it, A and C trade off** and depend on a few
   extreme days (L-009). The total factor, not the split, is what the data identify.
5. **Zero mean costs the cumulative close and the 1-step body** (KS-Holm 16/30, mean PIT 0.459;
   rest KS D 0.025 against 0.011 with μ). This is the price of not betting on the month's drift
   (F-012). Coverage (Kupiec) is unaffected.
6. **t vs FHS.** t has the better-calibrated opening (5.15 % against 6.21 %). FHS has the most
   uniform PITs everywhere else, but partly because its residual pool carries the drift (F-012).
   The main model stays t.

## RUN-005 — data-quality check (G-07), M-04 base (Parkinson range), blocking gate

| Item | Setting |
|------|---------|
| Data | Same as RUN-004 (`FECHA_FIN = 2026-11-25`, D-025): NVDA, 2026-10-21 → 2026-11-25, 24 sessions × 390 bars, one isolated print repaired |
| Production variants | `t`, `FHS`, `Normal`, `t-sinGap`, `t-rolling`, unchanged from RUN-004. New column: the 1-step log score `ls` |
| M-04 variants | `t-PK` (EGARCH-X with `δ · ln(P_{t−1}/σ²_{t−1})`, own MLE, α ≥ \|γ\|, δ ≥ 0) and `t-E0` (same engine, δ = 0). 1-step only (D-023) |
| Decision rule (fixed before the run) | DM on the daily mean 1-step log score, `t-PK` − `t`, all minutes, two-sided 5 %, plus Kupiec p > 0.05 for `t-PK` in "all" and "opening" (D-023) |
| Gate | Blocking (D-024). GATE-t, GATE-FHS, DIAG-sinGap as in RUN-004, plus GATE-PK, NULL-PK, POWER-PK, DIAG-PK |
| Unit tests | `python -m pytest tests -q` → 30 passed (bridge, simulator, opening layer, data quality, M-04, reduced gate) |

### F-014 — First data-quality check (G-07): the gaps are ingestion problems, not market closures

The CLI (`scripts/check_data_quality.py`) checked all 11 tickers in `stock_bars_1m` from
2026-10-21 to 2026-11-27, the last completed session at run time (27 NYSE sessions, including the
13:00 early close of 2026-11-27).

| Ticker | Sessions with bars | Missing minutes | Zero-range bars with volume | Isolated prints | Status |
|--------|--------------------|-----------------|-----------------------------|-----------------|--------|
| NVDA | **25 / 27** | 780 (2026-10-28, 10-29: whole sessions) | 10 | 1 (2026-11-10 13:00, the D-017 bar) | 0 ERROR (the two sessions are listed as known) |
| SPY | 27 / 27 | **14** (2026-11-27 12:46–12:59) | 2 | 0 | **1 ERROR** |
| ORCL | 27 / 27 | **14** (2026-11-27 12:46–12:59) | 16 | 0 | **1 ERROR** |
| AMD, AMZN, AVGO, GOOGL, META, MSFT, PLTR, QQQ | 27 / 27 each | 0 | 2–9 each | 0 | OK / WARN |

No ticker has duplicated timestamps, OHLC inconsistencies, missing or non-positive prices, or
bars on a non-session day. Per-day tables: `logs/data_quality_<TICKER>.csv` (not versioned).

1. **The two missing NVDA sessions are an ingestion problem specific to NVDA.** The other 10
   tickers have 2026-10-28 and 10-29, and Yahoo has them for NVDA (D-017). They stay in the
   known-missing list (WARN) until they are back-filled; a back-fill will change the walk-forward
   (the 10-27 → 10-30 overnight, L-008).
2. **The early-close day was ingested incompletely for SPY and ORCL.** Both stop at 12:45 on
   2026-11-27; NVDA has all 210 bars. This is exactly the failure G-07 was built to catch: a run
   that used 2026-11-27 for those tickers would have treated a truncated session as complete.
3. **The database is filled during the session.** A query on 2026-11-27 already returned that
   day's NVDA 09:30 bar while the session was open. Hence the CLI and `FECHA_FIN = None` only use
   sessions whose close has passed (L-011).
4. **Zero-range bars with volume are a vendor-wide pattern** (2–16 per ticker over 27 sessions).
   NVDA's 10 (e.g. 2026-11-23 10:22, 3.4 M shares, high = low) are intraday bars, not the 09:30
   auction. The Parkinson variant treats them as "no information" (D-023, L-010).

In the notebook (NVDA up to 2026-11-25) the check returns 24 sessions with bars, 0 ERROR and 12
days with a WARN (13 warnings: the two known sessions, 10 zero-range bars and the one isolated
print)
(`results/RUN-005/calidad_datos.csv`, `calidad_incidencias.csv`).

### F-015 — M-04 base: the Parkinson range improves the 1-step density forecast (D-023 rule passes)

**Gate first.** The synthetic gate passed 17/17 checks (`gate_sintetico.csv`):
- GATE-PK: uniform 1-step PITs (KS p = 0.69 all, 0.28 opening) and median δ̂ = 0.169, against
  0.13 in the DGP.
- NULL-PK: uniform PITs, with |t_δ| > 1.96 in 1 of 22 windows.
- POWER-PK: the DM rule detects the DGP's δ (p = 3·10⁻⁵).
- DIAG-PK: the production model on the δ DGP **passes** the PIT tests (KS p = 0.36). PIT
  uniformity therefore cannot tell whether the range is missing; the log score can.

**a) Diagnostic** (out-of-sample z of the production `t`, n = 8,526, errors clustered by day)

| Regressor | Coefficient | t |
|-----------|-------------|---|
| `x_{t−1} = ln(P_{t−1} / (σ_{t−1} f_{t−1})²)` | **+0.119** | 7.7 |
| `\|z_{t−1}\|` | **−0.108** | −8.5 |

A bar whose range was larger than the model expected is followed by larger |z|. Given the range,
a large close-to-close shock is followed by *smaller* |z|. Of the two signals, the production
EGARCH responds to the one that predicts in the wrong direction.

**b) Decision rule of D-023** (fixed before the run; DM on the daily mean 1-step log score,
22 days, `m04_dm.csv`)

| Comparison | Segment | Mean (log-points/min) | DM | p | Days in favour |
|------------|---------|-----------------------|----|---|----------------|
| **`t-PK` − `t`** | **all (primary)** | **+0.0059** | **2.47** | **0.022** | 16 / 22 |
| `t-PK` − `t` | opening (m ≤ 30) | +0.0275 | 1.40 | 0.18 | 17 / 22 |
| `t-PK` − `t` | rest (m > 30) | +0.0041 | 2.34 | 0.029 | 15 / 22 |
| `t-PK` − `t-E0` | all | +0.0063 | 2.74 | 0.012 | 17 / 22 |
| `t-E0` − `t` | all | −0.0004 | −1.01 | 0.32 | 6 / 22 |

Guard: the `t-PK` 1-step Kupiec p is 0.134 (all) and 0.858 (opening), both above 0.05. **The
rule passes.** The `t-E0` row shows that the gain comes from the range, not from the change of
engine (no GARCH fallback, α ≥ |γ|). On its own, the new engine changes nothing.

**c) Calibration is unchanged: the gain is information, not coverage** (`m04_1step.csv`)

| Variant | All: hit / Kupiec p / KS D | Opening: hit / Kupiec p / KS D / KS p | Mean log score (all / opening) |
|---------|----------------------------|---------------------------------------|--------------------------------|
| `t` (production) | 4.62 % / 0.099 / 0.023 | 5.15 % / 0.86 / 0.045 / 0.13 | 0.708 / −0.203 |
| `t-PK` | 4.65 % / 0.134 / 0.023 | 4.85 % / 0.86 / 0.039 / 0.25 | 0.714 / −0.176 |
| `t-E0` | 4.52 % / 0.039 / 0.023 | 5.91 % / 0.30 / 0.051 / 0.07 | 0.708 / −0.203 |

The KS rejection over all minutes is the drift of F-012, and it is the same for the three
variants. `t-PK` gives sharper densities where the range says the variance moved, with the same
coverage.

**d) Parameters** (`m04_parametros.csv`, 22 training windows)

| Parameter | Median | Range / count |
|-----------|--------|---------------|
| δ | 0.130 | 0.064–0.316; robust t > 1.96 in 16/22 |
| In-sample LR against δ = 0 | 13.2 | > 3.84 in **22/22** |
| β | 0.983 | 0.947–0.997 |
| α | 0.011 | **the constraint α = \|γ\| binds in 19/22 windows** |
| ν | 10.5 | 5.6–15.7 (production `t`: 8.98) |

Given the range, the likelihood wants α < 0 in most windows. That is the same sign as the
diagnostic's `|z_{t−1}|` coefficient. The constraint keeps the filter stable (D-023), so α and γ
sit on the boundary and their standard errors are not valid. ν rises from about 9 to 10.5: part of
what looked like fat tails was variance change that the range already shows.

**e) Robustness** (post-hoc, not part of the rule). Files: `scripts/m04_sensibilidad_run005.py`,
`m04_sensibilidad.csv`, `m04_ls_por_dia.csv`.
- The script reproduces the D-023 statistic exactly (DM 2.473, p 0.0220).
- Leaving out any single day keeps p < 0.05 (22/22). The worst case, without 2026-11-05, gives
  p = 0.047.
- Without the two largest days (11-16, 11-17): mean +0.0036, p = 0.044.
- Sign test, 16 of 22 days in favour: p = 0.052.

**f) Cost.** 1-step walk-forward over 22 days: `t-PK` 30 s, `t-E0` 9 s, production `t` about
5 s (its 1-step part). The full notebook takes about 1.5 hours, almost all of it in the
10,000-path simulations, so the range adds a negligible amount of time.

Figure: `m04_parkinson.png` (daily log-score difference, δ per window, 1-step PIT histograms).

**Conclusions**

1. **The previous bar's high/low carries variance information that the close-to-close EGARCH
   misses.** Using it improves the 1-step density forecast out of sample (DM p = 0.022, robust to
   dropping any day). The pre-registered rule passes.
2. **The improvement is in sharpness, not calibration.** Coverage and PIT shape are the same as
   production. The opening KS p improves slightly (0.13 → 0.25), but not significantly.
3. **The model wants the range to replace the close-to-close shock** (α on its lower bound in
   19/22 windows, negative `|z_{t−1}|` coefficient). A Realized EGARCH, where the range has its
   own measurement equation, is the natural form. It is also what the multi-step forecast needs.
4. **Production does not change.** `t-PK` has no cumulative or high/low forecast (D-023, L-010).
   With 22 days the result is exploratory; the same rule is re-run unchanged at 60+ days.

### F-016 — The missing NVDA sessions were back-filled and match Yahoo bar for bar

After RUN-005 had loaded its data, the user inserted the NVDA sessions of 2026-10-28 and 10-29
and completed 2026-11-27. G-07 was re-run on 2026-11-28
(`scripts/check_data_quality.py --tickers NVDA`):
- **27/27 sessions and 10,350 of 10,350 expected bars** (390 per session, 210 on the 2026-11-27
  early close), with 0 ERROR.
- The 780 inserted bars equal the Yahoo 1-minute files of `Path-Integral Quench Shock/` on every
  minute (max |Δ| over O/H/L/C < 5·10⁻⁹, identical volume).

L-008 is resolved for NVDA; the SPY and ORCL gaps of F-014 remain. RUN-004 and RUN-005 used the
database before the back-fill (D-026).

## RUN-006 — full sample (new baseline), M-04 full (Realized EGARCH)

| Item | Setting |
|------|---------|
| Data | NVDA, 2026-10-21 → 2026-11-27 (`FECHA_FIN = None`), **27 sessions** (26 × 390 bars + the 210-bar early close of 2026-11-27), back-filled 10-28/29 included, `DQ_SESIONES_CONOCIDAS = []` (D-029). 25 test days. One isolated print repaired (2026-11-10 13:00, D-017) |
| Production variants | `t`, `FHS`, `Normal`, `t-sinGap`, `t-rolling`, unchanged from RUN-005. New column: the multi-step log score `ls_cum` |
| M-04 variants | `t-PK`, `t-E0` (1-step, D-023, unchanged) and **`t-REG`** (Realized EGARCH, 1-step and multi-step, D-028) |
| Decision rules (fixed before the run) | D-028 for `t-REG`; D-023 and the M-03 test re-run unchanged (D-029). All verdicts are provisional below 60 test days |
| Gate | Blocking (D-024, D-030): the RUN-005 checks plus GATE-REG and NULL-REG |
| Code | SHA-256 `9c88a7d75886b62d…` (code cells + `src/data_quality.py`). `python -m pytest tests -q` → 38 passed |
| Run time | Full notebook 1 h 53 min. Gate about 1 h (GATE-REG 735 s, NULL-REG 646 s); walk-forward per variant 485–556 s (`t` 507 s, `t-REG` 528 s) |

### F-017 — Full-sample baseline (25 test days): production unchanged, M-03 and D-023 still open

**a) Data.** G-07 on the NYSE calendar alone: 27/27 sessions, **0 ERROR**, 11 days with a WARN
(11 zero-range bars with volume and the 2026-11-10 isolated print; `calidad_datos.csv`,
`calidad_incidencias.csv`). The added sessions contain the month's largest moves:

| Session | Overnight gap | Open → close | Context |
|---------|---------------|--------------|---------|
| 2026-11-12 | −14.1 % | +11.2 % | CEO resignation announced on 11-12 (press reports) |
| 2026-11-20 | −1.7 % | −12.4 % | — |
| 2026-11-23 | **+32.8 %** (125.79 → 167.04) | −1.1 % | Not found in press reports |
| 2026-11-25 | −7.4 % | +3.7 % | — |

The closes of 11-16, 11-17 and 11-18 in the database match press reports to within 0.1 $. The
11-20 close and the 11-23 open could not be checked against an independent source. G-07 does not
test overnight gaps, so a +33 % gap passes it (L-015). The bar volumes are also irregular: the
median bar has 0.1–1 M shares, but a few bars per day carry 50 M–2 B. The model does not use
volume. All numbers below include these days.

**b) Reproducibility (D-029).** The wf logs of the 2026-10-23, 10-26 and 10-27 test days are
identical to RUN-005's for all seven variants (`t`, `FHS`, `Normal`, `t-sinGap`, `t-rolling`,
`t-PK`, `t-E0`). This covers the per-day fits and the opening layers. From 10-28 on the windows
contain the back-filled sessions and differ from RUN-004/005 (D-026).

**c) Headline metrics, RUN-006 (25 test days) against RUN-005 (22)** (`linea_base_vs_run005.csv`)

| Metric | `t` | `FHS` | `Normal` | `t-sinGap` | `t-rolling` | `t-REG` | RUN-005 `t` |
|--------|-----|-------|----------|------------|-------------|---------|-------------|
| 1-step n | 9,545 | 9,545 | 9,545 | 9,545 | 9,545 | 9,545 | 8,558 |
| 1-step hit / Kupiec p | 4.58 % / 0.055 | 5.31 % / 0.17 | 4.78 % / 0.31 | 4.60 % / 0.069 | 4.74 % / 0.23 | 4.67 % / 0.14 | 4.62 % / 0.098 |
| 1-step KS p | 0.0004 | 0.85 | 2·10⁻⁶ | 0.0004 | 0.0003 | 0.0001 | 0.0003 |
| Opening hit / Kupiec p / KS p | 5.33 % / 0.68 / 0.18 | 6.80 % / **0.032** / 0.10 | 5.87 % / 0.29 / 0.96 | 5.60 % / 0.46 / 0.15 | 7.33 % / **0.006** / **0.011** | 4.40 % / 0.44 / 0.15 | 5.15 % / 0.86 / 0.13 |
| Close: h with Kupiec Holm < 0.05 | 0 / 30 | 0 | 0 | 0 | 0 | 0 | 0 |
| Close: h with KS Holm < 0.05 | 17 / 30 | 0 | 21 | 17 | 18 | 17 | 16 |
| Close: mean hit | 4.30 % | 4.69 % | 4.19 % | 4.30 % | 4.86 % | 4.57 % | 4.60 % |

The production picture of F-013 holds with three more days and the back-filled windows. `t`
covers at the 95 % level everywhere: the opening at 5.33 %, Kupiec-Holm 0/30 on the close. Its KS
rejections on the close (17/30) and on the 1-step body are the zero-mean drift of F-012,
accepted in D-019. The 1-step Kupiec p of `t` falls from 0.098 to 0.055 (4.58 % hits, a slight
over-coverage). FHS loses its opening calibration (6.80 %, p = 0.032).

**d) M-03 test, re-run unchanged** (D-029; the check fixed in the roadmap after v3.4;
`m03_dm_apertura.csv`, `m03_m1.csv`)

| Comparison | Segment | Mean (log-points/min) | DM | p | Days in favour of the gap |
|------------|---------|-----------------------|----|---|---------------------------|
| `t` − `t-sinGap` | opening (m ≤ 30) | **−0.0205** | −1.91 | 0.069 | 5 / 25 |
| `t` − `t-sinGap` | all | −0.0016 | −1.97 | 0.061 | 5 / 25 |

Alongside the test (not the rule):
- hits at m = 1: `t` 1, `t-sinGap` 3, `t-rolling` 4, `t-REG` 1, against 1.25 expected;
- Spearman(|gap|, |r_09:31|/σ) = +0.17 (p = 0.42).

On 25 days the gap term does not improve the opening density forecast. If anything it worsens it,
on 20 of 25 days, though not significantly at 5 %. The opening layer of `t` now has a median
C = 1.75, driven by a few very large gaps (x = 3.38 on 11-23, 2.16 on 11-25). This repeats L-009:
the data identify the total opening factor, not the split between A and C. Production keeps the
gap until the binding run.

**e) D-023, re-run unchanged** (`m04_dm.csv`, `m04_1step.csv`, `m04_parametros.csv`)

| Comparison | Segment | Mean | DM | p | Days in favour |
|------------|---------|------|----|---|----------------|
| **`t-PK` − `t`** | **all (primary)** | **+0.0072** | 3.63 | **0.0013** | 20 / 25 |
| `t-PK` − `t` | opening | +0.0231 | 1.39 | 0.18 | 19 / 25 |
| `t-PK` − `t-E0` | all | +0.0077 | 4.29 | 0.0003 | 21 / 25 |
| `t-E0` − `t` | all | −0.0006 | −0.97 | 0.34 | 8 / 25 |

The forecast gain from the range is stronger than in RUN-005 (p 0.022 → 0.0013). The δ estimates
are unchanged: median 0.130, robust t > 1.96 in 18/25 windows, in-sample LR > 3.84 in 25/25.

The guard fails by a hair: the 1-step Kupiec p of `t-PK` (all) is **0.0494**. That is 436 hits
against 437 for `t`, whose own p is 0.055, so the guard fails on the slight over-coverage that
`t-PK` shares with production, not on anything the range changed. Opening Kupiec p = 0.80. **By
the letter of D-023 the rule does not pass on this run (provisional, < 60 days).** D-023 has no
binding consequence before 60 days. M-04 had already moved on (D-027), and its multi-step
successor is judged by D-028.

**Conclusions**

1. **The production model is stable on the full sample.** Three days of RUN-005 reproduce
   exactly; coverage holds; the KS rejections are the drift of D-019.
2. **M-03 is still unproven and now leans negative** (opening DM −0.021, p = 0.069). The
   binding test is the one at 60+ days.
3. **The range's 1-step information is confirmed** (DM p = 0.0013, 20/25 days). The D-023 guard
   failure is a coverage borderline shared with production.

### F-018 — M-04 full: the Realized EGARCH improves the 1-step forecast but not the multi-step one (D-028 does not pass, provisional)

**a) Design evidence** (in-sample, real training windows and synthetic data only, before any
out-of-sample result; see methodology § 5c and D-028):
- With the plain high/low range, 0.7 % of bars have |r| above the range and the measurement
  residuals had skewness −4. With the range extended to the previous close (`P*`) the skewness is
  +0.2, and σ_u falls from 0.57 to 0.50.
- `δ ln(1 + e²)` with δ ≤ φ prevents the filter collapse of § 5b.
- The gate DGP uses the median parameters of 9 real training fits.

**b) Gate** (`gate_sintetico.csv`, `gate_informativo.csv`). The blocking gate passed 24/24.

| Run | 1-step KS p (all / opening) | Close KS min Holm | Other |
|-----|-----------------------------|-------------------|-------|
| GATE-REG (Realized EGARCH DGP, fit `t-REG`) | 0.73 / 0.73 | 1 | κ̂ median 0.164 against 0.16 (ratio 1.03); t_κ > 1.96 in 25/25 |
| NULL-REG (production DGP, fit `t-REG`) | 0.98 / 0.20 | 1 | κ̂ median 0.037, t_κ > 1.96 in 36 % of windows (informative) |
| DIAG-REG (Realized EGARCH DGP, fit `t`), informative | **0.048** / 0.80 | 1 | `t` falls back to GARCH(1,1) in 11/25 windows |

Informative results:
- **High/low PITs of `t-REG` on its own DGP reject** (min Holm p ≈ 10⁻⁴). Expected: the bridge
  is not the DGP's range mechanism (L-014).
- **POWER-REG** (25 synthetic days, one seed): mean +0.012, p = 0.20.
- **SIZE-REG** (the D-028 DM on the production DGP, where the range carries no extra information):
  mean **+0.016, p = 0.021**. On this seed `t-REG` beats `t` even when the range adds nothing,
  and by more than on its own DGP. In development the same check gave p = 0.70. See L-013.

**c) Power of the D-028 test** (`scripts/m04_potencia_regarch.py`, 8 seeds × 60 synthetic days,
`m04full_potencia.csv`; run before RUN-006)

| Origin set | Power, 25 days | Power, 60 days | Mean difference | Median p (60 days) |
|------------|----------------|----------------|-----------------|--------------------|
| 09:30 | 0 / 8 | 0 / 8 | ≈ 0 | 0.60 |
| 12:00–13:00 | 2 / 8 | 4 / 8 | +0.010 | 0.12 |
| **10:00–15:15 (rule)** | **4 / 8** | **7 / 8** | +0.013 | 0.0015 |
| All origins | 5 / 8 | 7 / 8 | +0.012 | 0.0014 |

With 25 days a true effect of the DGP's size is detected half the time.

**d) Decision rule of D-028** (fixed before the run; DM on the daily mean multi-step log score
`ls_cum`, h = 1..30, `t-REG` − `t`; `m04full_dm_multipaso.csv`, `m04full_dm_por_h.csv`,
`m04full_regla_D028.csv`)

| Segment | Mean (log-points per origin and h) | DM | p | Days in favour |
|---------|------------------------------------|----|---|----------------|
| **10:00–15:15 (rule)** | **+0.0065** | 0.91 | **0.37** | 14 / 25 |
| 09:30 (no-harm condition) | −0.0236 | −0.25 | 0.81 | 21 / 25 |
| All origins (secondary) | +0.0054 | 0.68 | 0.50 | 15 / 25 |
| 10:00–15:15, h 1–5 / 6–15 / 16–30 | +0.0050 / +0.0018 / +0.0102 | — | 0.39 / 0.81 / 0.28 | — |

| Condition | Result |
|-----------|--------|
| (1) Intraday DM: mean > 0 | ✅ +0.0065 |
| (1) Intraday DM: p < 0.05 | ❌ p = 0.37 |
| (2) 09:30: no significant loss | ✅ (mean −0.024, p = 0.81) |
| (3) 1-step Kupiec p > 0.05, all / opening | ✅ 0.138 / 0.442 |
| (4) Close horizons with Kupiec Holm < 0.05 ≤ those of `t` | ✅ 0 against 0 |
| (5) Walk-forward time ≤ 2 × `t` | ✅ 528 s against 507 s (1.04 ×) |

**The rule does not pass on 25 days (provisional).** Production stays `t`. The binding verdict
is the first run with ≥ 60 test days, with the rule unchanged (D-028).

**e) 1-step and calibration (secondary)** (`m04full_dm_1step.csv`, `m04full_calibracion.csv`)

| Comparison | Segment | Mean (log-points/min) | DM | p | Days in favour |
|------------|---------|-----------------------|----|---|----------------|
| `t-REG` − `t` | all | **+0.0112** | 6.48 | **10⁻⁶** | 23 / 25 |
| `t-REG` − `t` | opening (m ≤ 30) | +0.0420 | 2.91 | 0.008 | 21 / 25 |
| `t-REG` − `t` | rest (m > 30) | +0.0086 | 5.34 | 2·10⁻⁵ | 22 / 25 |
| `t-REG` − `t-PK` | all | +0.0040 | 3.51 | 0.002 | 16 / 25 |

| Metric | `t` | `t-REG` |
|--------|-----|---------|
| 1-step KS p (all) | 0.0004 | 0.0001 |
| Close: h with KS Holm < 0.05 | 17 | 17 |
| Close: mean hit | 4.30 % | 4.57 % |
| High / low: h with KS Holm < 0.05 | 15 / 25 | 16 / 25 |

As a 1-step forecaster the Realized EGARCH is the best variant so far. It beats production on 23
of 25 days and beats the EGARCH-X `t-PK` too, with the same calibration. The 1-step forecast
conditions on the range of the bar just observed. Beyond one step the future ranges have to be
simulated, and in the simulated paths the measurement surprise `u` is independent noise. The
gain then shrinks to +0.005–0.010 per (origin, h), not significant.

Part of the difference in significance is sample density. The 1-step test uses all 390
minutes of each day; the multi-step test uses 22 origins per day, whose 30 horizons are strongly
correlated. At h = 1 the two scores are the same quantity.

**f) Parameters** (`m04full_parametros.csv`, 25 windows)

| Parameter | Median | Range / count |
|-----------|--------|---------------|
| κ | 0.174 | 0.096–0.249; robust t > 1.96 in **25/25** (t from 3.2 to 6.6) |
| β | 0.986 | 0.977–0.992 |
| α / γ | 0.116 / −0.006 | **α = \|γ\| in 0/25 windows** (EGARCH-X: 19/22 in F-015) |
| φ / δ | 1.001 / 0.976 | δ = φ (no-collapse bound) in 12/25 |
| λ (opening term) | 0.63 | 0.01–1.35 |
| σ_u | 0.487 | 0.451–0.531 |
| ν | 11.1 | 6.2–18.1 (production `t`: 8.95) |
| Return log-likelihood, `t-REG` − `arch` | +6.9 | negative in 1/25 |

The measurement equation does what F-015 asked of it. The range surprise feeds the variance in
every window, and the return's news coefficient α no longer sits on its bound. The no-collapse
bound δ ≤ φ binds in half the windows, where the standard errors are not valid. As with `t-PK`,
ν rises: part of the fat tails is variance change the range already shows.

**g) Robustness** (post-hoc, not part of the rule; computed from `m04full_ls_por_dia.csv`)
- Intraday segment, leaving out any one day: p from 0.22 to 0.64, mean from +0.002 to +0.009.
  Without 11-12, 11-20 and 11-23: +0.0094, p = 0.22. Sign test 14/25: p = 0.69. There is no
  hidden significant effect.
- 09:30 origin: `t-REG` is better on 21/25 days (sign test p = 0.0009, median +0.060). One day
  decides the mean: 2026-11-12, −14 % gap, difference −2.28. Without 11-12, 11-20 and 11-23 the
  mean is +0.055, p = 0.10. The power study gives this origin no power under the DGP, so this is
  a pattern to watch, not a finding.

Figure: `m04full_realized_egarch.png` (daily difference in the rule segment, difference by
horizon, κ̂ ± 1.96 se per window).

**Conclusions**

1. **The pre-registered rule does not pass on 25 days.** The multi-step gain intraday is positive
   but small and not significant (p = 0.37). With the test's power at 25 days (about 50 %), this
   does not rule out an effect of the synthetic size; the binding run at 60 days has a power of
   about 7/8.
2. **The Realized EGARCH is a clear 1-step improvement** (p = 10⁻⁶ against `t`, p = 0.002 against
   `t-PK`). It solves the structural problem of the EGARCH-X: κ is significant in every window
   and α no longer binds.
3. **The size check is a warning for the binding verdict.** On one seed of the production DGP,
   `t-REG` beats `t` multi-step (p = 0.021) although the range carries no extra information.
   A pass at 60 days would then not by itself show that the range information carries to the
   multi-step forecast. A multi-seed size study is needed first (L-013, roadmap).
4. **Production stays `t`.** `t-REG` stays in the pipeline unchanged until the binding run.

### F-018 addendum (2026-11-30) — D-034 controls: `t-REG` also wins where the DGP has no range channel; the engine is not the cause

The checks of D-034 were fixed and committed before they were run (`d1960b5`). Script:
`scripts/d034_controles.py`. Outputs: `results/RUN-006/d034_*.csv`. Every job finished; the 21 runs
took 42 minutes on 7 cores.

**a) Reproduction.** Run by the script on the RUN-006 sample, `t`, `t-REG` and `t-sinGap`
reproduce RUN-006's per-day fits exactly, and so does the D-028 statistic (intraday p = 0.3737).
The new `sin_rango` option leaves `t-REG` unchanged.

**b) Gate of `t-R0`** (seed 601, `d034_gate_r0.csv`). As written in D-034 it passes: 1-step KS
p = 0.36 (all minutes) and cumulative-close KS min Holm p = 1.0. The opening 1-step KS, which the
notebook gate checks separately but D-034 did not name, gives **p = 0.0026**. This is not specific
to `t-R0`. On the same 60-day synthetic samples the opening KS rejects at 5 % in 5 of 8 seeds for
each of `t`, `t-R0` and `t-REG`, and for production `t` on seed 601 it is also 0.0026 (median p:
0.013 / 0.020 / 0.033). The opening hit rates are about 4 % (over-coverage).

With 1,800 opening observations, against 750 in the notebook's 25-day gate, the KS test now
detects a mismatch that D-030 had already noted. The generator applies its opening seasonality
outside the variance recursion, while the pipeline puts it inside (D-013). See L-017: at 60 days
this will likely stop the notebook's blocking gate.

**c) Size on the production DGP — the pre-registered reading** (`d034_tamano.csv`; intraday D-028
DM; false positive = mean > 0 and p < 0.05; oversized = ≥ 2 of 8)

| Comparison | False positives, 25 days | False positives, 60 days | Mean | Median p (60 days) |
|------------|--------------------------|--------------------------|------|--------------------|
| `t-REG` − `t` | 2 / 8 | **5 / 8** | +0.008 | 0.026 |
| `t-R0` − `t` (engine) | 0 / 8 | 0 / 8 | ≈ 0 | 0.60 |
| `t-REG` − `t-R0` (range given the engine) | 3 / 8 | **6 / 8** | +0.008 | 0.025 |

By the reading fixed in D-034: `t-REG` − `t` is oversized; the cause is not the engine (`t-R0` −
`t` never rejects, although `t` falls back to GARCH(1,1) in 11–21 of 60 windows per seed,
`d034_tamano_motor.csv`); it is the measurement equation (`t-REG` − `t-R0` is oversized). **A
D-028 pass at 60 days therefore cannot be credited to a range channel in the variance:** the
attribution clause of D-034 cannot be met.

**d) Power on the Realized EGARCH DGP** (`d034_potencia_r0.csv`, seeds 501–508)

| Comparison | Power, 25 days | Power, 60 days |
|------------|----------------|----------------|
| `t-REG` − `t` | 4 / 8 | 7 / 8 |
| `t-REG` − `t-R0` | 5 / 8 | 7 / 8 |
| `t-R0` − `t` | 2 / 8 | 1 / 8 |

On its own DGP the test detects the range about as often (7/8 at 60 days) as it "detects" it on
the production DGP (6/8). It does not separate the two DGPs.

**e) Post-hoc diagnostics** (not pre-registered; added after reading (c); `d034_posthoc_*.csv`)
- **At 1 step the effect is stronger.** On the production DGP, `t-REG` − `t-R0` is positive and
  significant in **8 / 8** seeds at both 25 and 60 days (mean +0.0044 per minute at 60 days).
  `t-R0` − `t` is not (1 / 8 at 60 days, mean +0.0005).
- **The gain is spread over the day, not at the opening.** The mean multi-step `t-REG` − `t-R0`
  by origin block is: 09:30 +0.006; 10:00–11:15 +0.005; 11:30–12:45 +0.011; 13:00–14:15 +0.007;
  14:30–15:15 +0.009. This refutes the opening-mismatch explanation of D-030 and L-013.
- **Hypothesis (not tested).** Each window estimates the parameters from 2 days, so the filtered
  σ_t drifts from the DGP's σ_t. The bar range comes from the DGP's own diffusion and measures the
  current σ_t independently of the return, so it corrects that drift. In a DGP whose bars come
  from a diffusion, the range carries information about the current σ_t even when the variance
  recursion has no range term. The "false positives" would then be genuine out-of-sample forecast
  gains on the production DGP, not look-ahead or over-fitting: the measurement equation uses only
  past bars, and every score is out of sample. A test of the hypothesis: compare against `t` with
  the DGP's true parameters (an oracle). If the gain disappears, the range only corrects
  estimation error.

**f) Real data, 25 days** (`d034_real.csv`, `d034_real_extra.csv`; provisional)

| Comparison | 09:30 | 10:00–15:15 | All origins |
|------------|-------|-------------|-------------|
| `t-REG` − `t` (D-028) | −0.024 (p 0.81) | +0.0065 (p 0.37) | +0.0054 (p 0.50) |
| `t-R0` − `t` (engine) | +0.013 (p 0.56) | +0.0041 (p 0.22) | +0.0044 (p 0.14) |
| `t-REG` − `t-R0` (range given the engine) | −0.036 (p 0.73) | +0.0024 (p 0.67) | +0.0011 (p 0.88) |
| `t-REG-sinGap` − `t-sinGap` | −0.133 (p 0.39) | +0.0065 (p 0.37) | +0.0008 (p 0.94) |

1-step, all minutes: `t-REG` − `t-R0` **+0.0117 per minute, p = 3·10⁻⁷**; `t-R0` − `t` −0.0006,
p = 0.34. That is the same as `t-E0` − `t` in F-017, as it should be: both are the constrained own
EGARCH-t without the range.

- **Multi-step.** The small intraday gain of `t-REG` splits into engine (+0.004) and range
  (+0.002). Neither is significant.
- **Production layer.** `t-REG-sinGap` − `t-sinGap` is identical to `t-REG` − `t` from 10:00 on,
  because the opening layer only acts on 09:31–10:00. It differs only at 09:30.
- **1 step.** The gain is entirely the range. On real data it is about 2.7 times what the range
  gives on the production DGP (+0.0117 against +0.0044 per minute). That is consistent with
  information beyond the mechanism of (e), but the comparison is post-hoc.
- **`t-R0` itself:** κ = 0 in 25/25 windows, the optimizer converged in 25/25, α = |γ| in 0/25.
  1-step hit 4.49 % (Kupiec p = 0.021); opening hit 6.27 % (p = 0.13).

**Conclusions of the addendum**

1. **The pre-registered reading (D-034):** the D-028 comparison is oversized against a DGP without
   a range channel. The cause is the measurement equation, not the engine. A pass at 60 days would
   not show that the range enters the variance dynamics.
2. **This is not cheating in the sense of look-ahead or in-sample fitting.** The gains are out of
   sample. On the production DGP the range still measures the current volatility, and a filter
   with estimated parameters benefits from that. What D-028 can still decide at 60 days is the
   user's adoption question, "does `t-REG` forecast better than the base model?". It cannot decide
   *why*.
3. **On real data at 25 days there is no multi-step gain from the range** (+0.0024, p = 0.67).
   The 1-step gain is large and is all from the range.
4. **The blocking gate needs attention before the 60-day run** (L-017): on 60-day synthetic
   samples its opening KS rejects for the production model too.


### F-019 — G-07 gap and volume checks: the 2026-11-23 gap is market-wide, and the extreme volumes are the vendor's cumulative volume

G-07 with the two v3.7 checks (D-032) was run on 2026-11-30 for all 11 tickers, 2026-10-21 →
2026-11-27 (`scripts/check_data_quality.py`). Summary: `results/DQ-2026-11-30/resumen_por_ticker.csv`;
gaps: `gaps_overnight_pct.csv`.

**a) Overnight gaps.** Two sessions cross the 15 % threshold, both on Monday 2026-11-23:
NVDA +32.79 % and ORCL +15.09 %. That day **every ticker in the database gapped up**:

| AMD | AMZN | AVGO | GOOGL | META | MSFT | NVDA | ORCL | PLTR | QQQ | SPY |
|-----|------|------|-------|------|------|------|------|------|-----|-----|
| +9.7 % | +5.3 % | +5.4 % | +7.0 % | +5.4 % | +4.3 % | **+32.8 %** | **+15.1 %** | +9.6 % | +7.5 % | +4.8 % |

It followed a two-day fall in all of them (open to close):

| Session | SPY | QQQ | AMD | NVDA |
|---------|-----|-----|-----|------|
| 2026-11-19 | −2.9 % | −3.9 % | −9.8 % | −5.4 % |
| 2026-11-20 | −3.2 % | −4.5 % | −10.1 % | −12.4 % |
| Gap to 11-23 | +4.8 % | +7.5 % | +9.7 % | +32.8 % |

What the data rule out:
- **A bad closing print on 11-20.** NVDA falls gradually through the session, 143.6 → 125.8 in
  half-hour steps, with heavy volume.
- **A time-zone shift.** Every session has its 390 bars and the prices are continuous within the
  day.
- **An unadjusted split.** The jump is in all 11 tickers, and NVDA's post-gap level (150–167)
  matches its level of 11-16 to 11-19, which also matches press reports (F-017 a).

The move is consistent across the database. Whether it is real is for the check of the source.
Outside 2026-11-23 the largest gaps are below the threshold (GOOGL 11.9 %, AMD 10.3 %, NVDA −14.1 %
on 11-12).

**b) Extreme volumes.** Bars above 50 × their session's median volume (09:30 exempt) appear in
every ticker:

| Ticker | NVDA | QQQ | SPY | GOOGL | MSFT | AMZN | META | AMD | ORCL | AVGO | PLTR |
|--------|------|-----|-----|-------|------|------|------|-----|------|------|------|
| Bars | 293 | 587 | 161 | 89 | 63 | 47 | 39 | 36 | 35 | 34 | 30 |
| Sessions (of 27) | 27 | 27 | 27 | 26 | 26 | 24 | 21 | 19 | 20 | 20 | 17 |

In NVDA:
- **Normal bars sit far below the threshold.** The 90th percentile is 2.7 × the session median.
- **The flagged bars are 50–600 ×, and their values grow through the day.** On 2026-11-23: 161 M
  at 09:35, 241 M at 09:52, 313 M at 10:11, … 609 M at 14:24. This is the signature of the day's
  cumulative volume written into a bar, not of trades in that minute.
- **The error is upstream.** NVDA's Yahoo 1-minute files (2026-10-28 → 11-18, 6,240 bars) carry
  exactly the same volumes, the 178 flagged bars included.
- **The 09:30 auction bar is exempt** at 19–165 × the median. From 11-09 on it holds 18–124 M
  shares and may be contaminated too (L-016).

**c) Consequences.**
- No forecast changes. The model does not use volume, and RUN-006's results stand. From v3.7 the
  notebook sets the flagged volumes to NaN after G-07.
- Every NVDA session now carries a WARN for its extreme volumes. Errors are unchanged: 0 for NVDA;
  SPY and ORCL keep the 14 missing minutes of 2026-11-27 (F-014).
- L-015 is updated: the gap is flagged by G-07 now, and it is market-wide.


## v3.8 — G-01 refactor, aligned gate DGP, oracle diagnostic (2026-11-30)

| Item | Setting |
|------|---------|
| Code | The notebook's lib cell moved to `src/` (D-038): `data`, `models`, `simulate`, `evaluate`, `synthetic`, `walkforward`, re-exported by `src.lib`. The notebook keeps configuration, orchestration, tables and figures |
| Tests | `python -m pytest tests -q` → 44 passed (shared `lib` fixture in `tests/conftest.py`, importing `src.lib`) |
| New checks | G-07 known market events (D-037); gate production DGP with the opening factor inside the recursion (D-035); oracle diagnostic (D-036) |

### F-020 — The refactor reproduces RUN-006 byte for byte; the aligned gate DGP and the oracle

**a) G-01 reproduces RUN-006 exactly** (`results/G01-reproduccion/reproduccion_run006.csv`).
- **The code was moved, not rewritten.** For every function of the former lib cell, the bytecode,
  the constants (nested code objects included), the names and the default arguments equal those of
  the `src/` version. The module-level constants and arrays are equal too.
- **The outputs are identical.** `scripts/reproducir_run006.py` recomputed every library output
  of RUN-006 with RUN-006's configuration: same data, seeds, 10,000 paths and 20 bridge sub-steps.
  It wrote each table with the notebook's own `to_csv` call. **72 of 72 files are byte-identical**
  to `results/RUN-006/`:
  - the 6 multi-step variants: close, high, low, benchmark, 1-step and 1-step-benchmark tables,
    and the per-day logs;
  - the 2 one-step M-04 variants;
  - the three DM tables (D-023, D-028 multi-step, 1-step);
  - the 9 gate runs.
- **The data loader is shared.** The script loaded the data through the new `cargar_barras` /
  `preparar_barras`, so the result also covers the loader that the notebook now uses.

**b) G-07: known market events** (D-037). The user checked the source: NVDA's +32.8 % gap of
2026-11-23 was the market's reaction to Jensen Huang's return as CEO, a real event. G-07 now
reports it as `GAP_EVENTO_CONOCIDO` (INFO), and the data stay as they are. Two unit tests pin
that no check modifies prices: G-07 leaves the frame untouched, and the D-017 repair leaves a
+33 % overnight gap alone. L-015 is closed.

**c) D-035: the aligned gate DGP** (`results/D035-D036/d035_*.csv`; 8 seeds × 62 sessions, run after
the pre-registration commit `e1ca841`). The production DGP now feeds the opening shock `f·η` into
the variance recursion, as the filter and the simulator do.

| Variant | Opening 1-step KS p < 0.05 | Median opening KS p | Median opening hit rate | 1-step KS (all) p < 0.05 | Close KS min Holm < 0.05 |
|---------|---------------------------|---------------------|-------------------------|--------------------------|--------------------------|
| `t` | **1 / 8** | 0.28 | 6.0 % | 0 / 8 | 1 / 8 |
| `t-oracle` | 1 / 8 | 0.48 | 5.8 % | 0 / 8 | 1 / 8 |
| `t-REG` | 1 / 8 | 0.28 | 6.2 % | 0 / 8 | 1 / 8 |
| `t-R0` | 1 / 8 | 0.22 | 6.2 % | 0 / 8 | 0 / 8 |

The old DGP gave 5 of 8 rejections, a median p of 0.013 and opening hit rates around 3.9 %
(F-018 addendum b). **Acceptance criterion (1) of D-035 is met** (1 of 8, at most 1 allowed). The
remaining rejection is the same seed (604) for every variant, the true-parameter model included,
so it is a property of that draw.

The opening hit rate moves from slight over-coverage (3.9 %) to slight under-coverage (about
6 %). The oracle shows it too (5.8 %), so it comes from the estimated opening layer, not from
the EGARCH. Criterion (2), the notebook's 25-day gate, is in e).

**d) D-036: the oracle diagnostic** (`d036_oraculo.csv`; same runs; positive = mean > 0 and p < 0.05;
60 test days)

| Comparison | 1-step, all minutes: positive / mean | Multi-step 10:00–15:15: positive / mean |
|------------|--------------------------------------|-----------------------------------------|
| `t-oracle` − `t` (cost of estimating the parameters) | **8 / 8**, +0.0062 | 6 / 8, +0.0085 |
| `t-REG` − `t` | 8 / 8, +0.0040 | 5 / 8, +0.0052 |
| `t-REG` − `t-R0` | 7 / 8, +0.0039 | 4 / 8, +0.0067 |
| `t-R0` − `t` (engine) | 2 / 8, +0.0000 | 0 / 8, −0.0015 |
| **`t-REG` − `t-oracle`** | **0 / 8**, −0.0022 | **0 / 8**, −0.0033 |

**By the reading fixed in D-036**, `t-REG` never beats the model with the true parameters (0 of 8
seeds, both tests; the mean is negative and at 1 step the median p is 0.0005 in the oracle's
favour). On a DGP with no range term in the variance, the range's gain is no more than the
correction of parameter-estimation error. This confirms the hypothesis of the F-018 addendum (e).

At 1 step, estimating the parameters on 2 days costs 0.0062 log-points per minute against the
truth. The range recovers about two thirds of that (0.0040); the engine alone recovers nothing.

What this means for the real data: there the true parameters are unknown and estimation error
is real, so the same mechanism is a genuine forecast improvement there too. That is exactly what
the D-028 adoption rule measures (D-036). These diagnostics cannot tell whether the range carries
information beyond that correction on real data (L-018).

**e) D-035 criterion (2) fails: the aligned DGP is not adopted.** The full v3.8 notebook, run with
`GATE_DGP_ALINEADO = True` (output to the git-ignored `results/DRY/`), stopped at the blocking gate
(D-024). The only failing check was GATE-FHS, opening 1-step KS **p = 0.033**. Every other check
passed: GATE-t opening 0.11, NULL-REG opening 0.055, NULL-PK 0.089.

As pre-registered, the change is not adopted: the notebook keeps `GATE_DGP_ALINEADO = False`, the
RUN-006 DGP. The cause was investigated:

**f) Investigation** (post-hoc, after the failure; `scripts/d035_investigacion.py`,
`results/D035-D036/d035_investigacion*.csv`). The gate's 1-step check was re-run on the RUN-006
calendar (25 test days) for 21 seeds: the notebook's seed 342 and 1001–1020. Both DGPs, `t` and
FHS. On seed 342 the script reproduces the notebook's values exactly.

| DGP | Variant | Opening KS p < 0.05 | Median opening KS p | All-minutes KS p < 0.05 | Mean opening hit rate (lower / upper tail) |
|-----|---------|---------------------|---------------------|-------------------------|--------------------------------------------|
| RUN-006 (factor outside the recursion) | `t` | **6 / 21** | 0.17 | 1 / 21 | 4.4 % (2.2 / 2.2) |
| RUN-006 | FHS | **4 / 21** | 0.24 | 0 / 21 | 4.3 % (2.2 / 2.1) |
| Aligned (D-035) | `t` | 1 / 21 | 0.42 | 3 / 21 | 6.5 % (3.3 / 3.2) |
| Aligned | FHS | 1 / 21 | 0.40 | 0 / 21 | 6.7 % (3.3 / 3.3) |

1. **The gate's opening check was already oversized with the old DGP at 25 days.** It rejected
   in 19–29 % of seeds against 5 % nominal. The gates of RUN-004 to RUN-006 passed it on seed 342,
   which had about a 70 % chance of passing each check. L-017 is worse than thought: the problem
   is there at 25 days, not only at 60.
2. **With the aligned DGP the opening KS has its nominal size** (1 of 21 for each variant). The
   notebook's seed 342 is the one FHS rejection.
3. **The aligned DGP exposes a small, systematic under-coverage of the estimated opening layer.**
   The opening hit rate is about 6.5 % at 25 days, about 6 % at 60 days, and 5.8 % with the true
   EGARCH parameters (c), evenly split between the two tails. Under the old DGP it was hidden: the
   filter there saw the opening shocks as EGARCH shocks and widened the forecast. On the real
   data the opening is covered (`t`: 5.33 %, Kupiec p = 0.68, F-017), see L-019.

Whether to re-open D-035 is the user's decision; any revised gate has to be fixed before it is
run. Picking another seed for the failing check is not an option.

**g) The v3.8 notebook runs end to end on `src/` and reproduces RUN-006** (dry run with
`GATE_DGP_ALINEADO = False`, output in the git-ignored `results/DRY/`, 1 h 04 min). The first
attempt stopped at a `NameError`: `from src.lib import *` does not import names that begin with
an underscore, and the notebook uses `_fila_tests`. The import cell now names it explicitly.
On the second attempt every acceptance check of the notebook passed, including "Reproduce RUN-006
on the days with the same data". The notebook's output files were compared with `results/RUN-006/`:
- **87 of the 93 shared CSV files are byte-identical**, among them both gate tables, so the blocking
  gate gives exactly RUN-006's result.
- The other 6 differ only where v3.7–v3.8 added something:
  - new columns for `t-R0` and `t-REG-sinGap` in `apertura_por_tramo`, `comparacion_F013` and
    `parametros_capa` (the common columns are equal);
  - the new G-07 columns and incidents in `calidad_datos` and `calidad_incidencias` (gap,
    extreme volume, the known event of 2026-11-23 as INFO);
  - wall-clock time in `m04full_calibracion` (every statistic is equal).


## v3.9 — multi-seed gate, production tool (2026-11-30)

| Item | Setting |
|------|---------|
| Code | `src/gate.py` (GATE-MS, D-039), `src/production.py` and `scripts/run_production.py` (D-040) |
| Notebook | `GATE_DGP_ALINEADO = True`, `GATE_SEMILLAS = 2001–2010`, `GATE_MAX_RECHAZOS = 2`; the single-seed 1-step checks of GATE-t and GATE-FHS are reported as information |
| Tests | `python -m pytest tests -q` → 56 passed (new: `test_gate_multisemilla.py`, `test_production.py`) |
| Pre-registration | commit `ea68296`, before any run of GATE-MS or of the tool on real data |

### F-021 — The multi-seed gate passes (D-039 adopted); the production tool equals the validated walk-forward

**a) D-039 acceptance: the 25-day gate passes.** The v3.9 notebook was run as pre-registered.
It used the RUN-006 calendar (`FECHA_FIN = "2026-11-27"`, 25 test days) and wrote its output to
the git-ignored `results/DRY/`. It took 2 h 22 min, GATE-MS in parallel. Every acceptance check
of the notebook passed, including "Reproduce RUN-006 on the days with the same data". D-039 is
adopted, so the gate's production DGP is now the aligned one of D-035.

GATE-MS: 10 seeds, aligned production DGP, 1-step walk-forward, rejection when KS p < 0.05; the gate fails at 3 or more of 10.

| Variant | Check | Rejecting seeds | Median p | Mean hit rate (95 %) | Passes |
|---------|-------|-----------------|----------|----------------------|--------|
| `t` | opening (m ≤ 30) | 1 / 10 (2010: 0.043) | 0.34 | 5.9 % | ✅ |
| `t` | all minutes | 1 / 10 (2009: 0.001) | 0.38 | 5.0 % | ✅ |
| FHS | opening | 1 / 10 (2010: 0.025) | 0.25 | 5.8 % | ✅ |
| FHS | all minutes | 0 / 10 | 0.77 | 5.1 % | ✅ |

- **The rates match nominal size.** Three rejections in 40 checks, against 2 expected at 5 %.
  This agrees with the investigation of F-020 f (1 of 21 seeds per variant).
- **The opening under-coverage of L-019 shows again.** The opening hit rate is 5.9 % for `t`
  and 5.8 % for FHS, and the all-minutes rate is 5.0–5.1 %.
- **The single-seed values are now information only.** On seed 342 FHS still gives an opening p
  of 0.033, the value that stopped v3.8 (F-020 e). `t` gives 0.11.

The rest of the gate ran on seed 342 with the aligned DGP. It passed with the same thresholds:
- **GATE-t and GATE-FHS:** close, high and low KS min Holm = 1.0.
- **NULL-PK:** opening 0.089 (0.37 in RUN-006), all minutes 0.70.
- **NULL-REG:** opening 0.055 (0.20 in RUN-006), all minutes 0.99.

The checks that do not use the production DGP are identical to RUN-006: GATE-PK, POWER-PK,
GATE-REG and the κ ratio.

There are two informative changes, both from the new DGP draw:
- **NULL-REG's κ:** the share of windows with t_κ > 1.96 falls from 0.36 to 0.08, and its median
  falls from 0.037 to 0.
- **SIZE-REG:** the p-value rises from 0.021 to 0.11.

With the aligned DGP, the Realized EGARCH no longer finds a spurious range term in data that
have none.

**b) D-040 acceptance: the tool's inputs to the simulator equal the walk-forward's.**
- **Synthetic** (`tests/test_production.py`, 10 tests):
  - On a 8-session calendar, the tool's inputs to the simulator equal those of `walk_forward` for
    the same day. Six cases: origins 09:30, 10:15 and 14:07, on one EGARCH day and on one day
    that falls back to GARCH. The parameters, A and B agree to a relative 1e-12, and the
    first-step σ·f to 1e-9.
  - Cutting the data at the origin gives identical paths: no look-ahead.
  - Further tests cover the origin rules (in progress, closed with missing bars, horizon cut at
    the close), the tables and the stale-database warning.
- **Real data, the 25 test days of RUN-006** (`scripts/d040_aceptacion_real.py`,
  `results/D040-produccion/aceptacion_run006.csv`). For each test day, the tool ran from the
  09:30 origin and was compared with the `t-sinGap` log of RUN-006:
  - the model (EGARCH or GARCH fallback) is the same on 25 of 25 days;
  - the largest relative difference is 5.7e-13 in the parameters, 2e-16 in A and B, and 1.4e-16
    in the first-minute opening factor.

**c) Example.** `python scripts/run_production.py --ticker NVDA --date latest`, run on 2026-11-30.
The data end at 2026-11-27, an early-close session, so the tool makes a historical forecast. It
uses the origin 12:29, S0 = 149.35, and a GARCH fallback fitted on 2026-11-24 and 2026-11-25
(ν = 11.4). The opening layer is A = 3.11, B = 0.265, from 26 sessions. The run took 3.4 s.

| h | Close P50 | Close 95 % | Bar high 95 % | Bar low 95 % | Realized close (PIT) |
|---|-----------|------------|---------------|--------------|----------------------|
| 5 | 149.35 | [148.52, 150.19] | [148.72, 150.29] | [148.43, 150.00] | 149.16 (32 %) |
| 15 | 149.35 | [147.86, 150.84] | [148.04, 150.97] | [147.75, 150.66] | 149.12 (38 %) |
| 30 | 149.35 | [147.21, 151.60] | [147.38, 151.68] | [147.08, 151.39] | 150.62 (88 %) |

A single day's PIT values are an illustration, not evidence. The evidence for these intervals
is F-017.

**d) Three corrections and deviations, stated here because the decisions log is append-only:**
1. **The median close is not S0 exactly.** D-040 says that "the median close equals S0 up to
   Monte Carlo noise". That holds only for a symmetric model:
   - When the EGARCH is fitted, its γ makes the variance depend on the sign of the shocks, so
     the simulated paths are not symmetric around S0. The median can then move away from S0 by
     more than the Monte Carlo noise.
   - In the example the fallback is a GARCH, which is symmetric, and the median equals S0 to
     the cent.
   - The tool's console note says this. The model still has zero mean and forecasts volatility,
     not direction (D-019).
2. **Training window.** The brief named 1,170 bars, the window of the notebook's visual
   backtest. The tool fits on the 2 complete sessions before the forecast session, as the
   validated walk-forward does (D-040). For example, on a Monday these are Thursday and Friday.
   It never fits on fewer bars: a day with too few sessions or a G-07 error stops it with a
   message.
3. **Ingestion lag.** On 2026-11-30 the database had no bars for that day. The tool's
   `--date latest` therefore falls back to the last session in the base, 2026-11-27. It prints a
   warning that the forecast is not live. A forecast that is genuinely live needs the ingestion
   to keep up with the market (L-020).


## v3.10 — shadow production (2026-12-01)

| Item | Setting |
|------|---------|
| Code | `src/shadow.py`; `scripts/run_production.py --shadow`, `scripts/update_logs.py`, `scripts/check_shadow_health.py`, `scripts/shadow_tarea.bat`, `scripts/instalar_tareas_shadow.ps1` |
| Output | `results/PROD/{reports,figures}/` git-ignored; `results/PROD/shadow_log.csv` and `results/PROD/logs/` versioned |
| Tests | `python -m pytest tests -q` → 63 passed (new: `test_shadow.py`, 7 tests) |
| Pre-registration | D-041, commit `2351e13`, before any shadow run |

### F-022 — The shadow pipeline runs end to end on real data; the database is loaded once a day

**a) The tool reads the new session.** `python scripts/run_production.py --ticker NVDA --date latest` was run
on 2026-12-01 at 01:02 New York time, after the user loaded the 2026-11-30 bars. It took the
session of 2026-11-30 with no stale-database warning, and wrote the CSV and the PNG (11.9 s).

At that hour no session is open, so the forecast is historical: origin 15:29, the last origin with
30 minutes. A live forecast needs an open session, so the live path was rehearsed instead (c).

**b) The database is loaded in one batch per session, at night.** The `ingested_at` column of
`stock_bars_1m` has a single value per NVDA session. In New York time, the sessions were loaded:

| Session | Loaded |
|---------|--------|
| 2026-11-20 | 11-22 22:30 |
| 2026-11-23 | 11-25 15:12 |
| 2026-11-24 | 11-25 23:02 |
| 2026-11-25 | 11-26 00:40 |
| 2026-11-27 | 11-27 22:52 |
| 2026-11-30 | 12-01 00:33 |

The user's scheduled download (20:15) writes CSV files, not the database. As it stands, the
database never holds today's bars at 09:35 or the realized bars at 16:05.

Two options were offered: fetch the current session from Yahoo, or make the PostgreSQL
ingestion intraday. The user chose the second (D-041). Until that ingestion exists, every shadow
day ends with an `[ERROR]` and no forecast (L-021).

**c) Rehearsal on real data with the clock set to 2026-11-30** (`--ahora`, output to a scratch folder):
- **Forecast at 09:35:30.** The origin is 09:34; the 5 bars from 09:30 to 09:34 had closed, and
  the 09:35 bar was left out. The fit fell back to GARCH, trained on 11-25 and 11-27, with
  ν = 8.96. The opening layer was A = 2.93, B = 0.283 (27 sessions), and the first-step σ was
  0.284 %. The 95 % interval of the close at +30 minutes was [142.20, 155.16] around S0 = 148.62.
  The run took 5.5 s.
- **Second run the same day:** `[INFO]` "already exists", and the files are unchanged.
- **Scoring at 16:05:** the row was written with 0 of 9 cells outside the 95 % interval. The PIT at
  +30 minutes was 0.50 for the close, 0.55 for the high and 0.50 for the low, and
  `revision_S0 = False`. A second scoring added no row.
- **Holiday (2026-11-26):** both scripts printed `[INFO] Mercado cerrado` and exited 0.
- **Session with no bars (2026-12-01):** the forecast logged `[ERROR]` and exited 1. The scoring
  logged `[ERROR]` for the missing forecast and exited 1.
- **`shadow_tarea.bat`:** tested with stub scripts. stdout and stderr both reach
  `cron_YYYY-MM-DD.log`, and the exit code is passed on (1, 0, and 2 for a wrong argument).

**d) Fixed during the rehearsal.** The code commit `2351e13`, stored in the log, was read back by
pandas as the number 2.351·10¹⁶. The log is now read with text types, and a unit test covers it.


## v3.11 — shadow production as a nightly batch (2026-12-01)

| Item | Setting |
|------|---------|
| Code | `src/shadow.py` rewritten for the batch: `eod_shadow`, `estado_shadow`; `scripts/eod_shadow.py`; `scripts/check_shadow_health.py` rewritten |
| Removed (live scheduling, D-041) | `scripts/shadow_tarea.bat`, `scripts/instalar_tareas_shadow.ps1`, `scripts/update_logs.py`; the `--shadow`, `--esperar-ny` and `--ahora` options of `run_production.py`. They can be recovered from tag `v3.10-shadow-production` |
| Tests | `python -m pytest tests -q` → 60 passed (`test_shadow.py` rewritten: 4 tests instead of 7) |
| Pre-registration | D-042, commit `cff63f3`, at 11:51 New York time on 2026-12-01; the database then had no bars of that session |

### F-023 — The nightly shadow run works on real data and cannot see past 09:35

**a) Rehearsal on the session of 2026-11-30** (real PostgreSQL data, output to a scratch folder,
the start-date check switched off because the session precedes 2026-12-01):
- **Forecast.** The origin is 09:35, with S0 = 149.15. The fit fell back to GARCH, trained on
  2026-11-25 and 2026-11-27, with ν = 8.96. The opening layer was A = 2.93, B = 0.283
  (27 sessions), and the first-step σ was 0.288 %. The session had 390 of 390 bars, and the run
  took 3.3 s.
- **Score.** 0 of 9 cells fell outside the 95 % interval. At +30 minutes the PIT was 0.49 for the
  close, 0.46 for the high and 0.44 for the low. The +5 minute cells were low (PIT 0.14–0.22):
  the price fell about 0.7 % in the first five minutes after the origin. `revision_S0 = False`.

  This is one illustrative day; the evidence for these intervals is F-017.
- **The script on the real `results/PROD/`:**
  - `--date latest` on 2026-12-01 was refused: the last session in the base, 2026-11-30, is before
    the first shadow session.
  - A holiday (2026-11-26) printed `[INFO] Mercado cerrado`, exit 0.
  - The session of 2026-12-01, still open, was refused.
  - With the clock at 2026-12-01 20:00 and no bars of that day, `--date latest` names the missing
    session and asks whether the ingestion has finished.
- **The monitor** reported no closed shadow session yet, 0 of 60 rows (the 60th session is
  2027-02-26), and 28 of 62 sessions for RUN-007.

**b) No look-ahead in the batch** (`test_flujo_y_sin_look_ahead`). Every price of the session
after 09:35 was multiplied by 1.01. The simulated paths were identical, and all 9 cells of the
altered day fell outside the interval, as they should. The same test checks:
- that the run's simulator inputs and paths equal those of the production tool on data cut at 09:35;
- that a session already in the log is not scored again;
- that a commit that looks like a number survives a rewrite of the log.
