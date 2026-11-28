# Limitations

What this study **cannot** claim in its current state. These entries are append-only (`L-xxx`).

**L-001 — No out-of-sample calibration evidence.** The walk-forward has not produced valid
observations yet (R-01, R-02). Every statement about calibration is pending.

**L-002 — Short sample.** 24 trading days in the database (2026-10-21 → 2026-11-25). With one
origin per day, that gives about 22 independent test days. This is too few to test 95 % interval
coverage with useful power. With 22 observations, the expected number of hits is about 1.

**L-003 — One ticker, one regime.** Only NVDA, in a period with annualized σ ≈ 80 %. The results
may not carry over to other volatility regimes or less liquid names.

**L-004 — Short training windows.** 2–3 days (780–1,170 returns) to estimate a 4-parameter
EGARCH with β ≈ 0.99. The parameters are likely unstable from window to window, and this has not
been measured.

**L-005 — Regular session only.** Overnight and pre-market information is not used to predict
opening volatility (R-07, M-03).

**L-006 — Bar data, not ticks.** High and low come from the vendor's 1-minute aggregation, and
they include bid-ask bounce (M-06). Simulated extremes describe an efficient-price diffusion, so
the two quantities are not exactly comparable.

**L-007 — No event control.** Earnings, macro releases and other scheduled news are not flagged.
A few event days can dominate tail calibration.

**L-008 — Missing sessions and vendor prints.** The database has no bars for 2026-10-28 and
2026-10-29, so 2026-10-27 → 2026-10-30 is treated as one overnight (the EGARCH recursion and the
training windows run across it, and its gap is set to NaN). The bars are identical to Yahoo's
1-minute feed, including one isolated print (repaired, D-017) and a suspicious 2026-11-12 09:30 bar
(kept). No independent second source has been checked.

**L-009 — The gap effect rests on a handful of days.** 22 of the 24 sessions have a usable gap,
and the opening-layer coefficient C is driven by the few days with very large gaps (2026-11-12:
−15 %, 2026-11-23: +28 %). One unusual opening moves C by a factor of 2–6: adding 11-12 to the
pool takes C from 0.77 to 4.58 (and A to 0), and adding 11-23 takes it from 3.27 back to 1.34
(F-013 e). Across days, |gap| and the size of the 09:31 move have a Spearman correlation of
0.29 (p = 0.20, 21 days), so the sample cannot confirm that the gap predicts the opening.

**L-010 — The Parkinson variant (M-04) is 1-step only and uses vendor ranges.** `t-PK` has no
cumulative or high/low forecast, because simulating future ranges needs a measurement equation
that does not exist yet (D-023). Its δ is estimated on vendor 1-minute ranges, which include
bid-ask bounce and 10 zero-range NVDA bars with volume (F-014), so δ measures "the vendor's range
adds information", not a clean efficient-price effect. Its constraints (α ≥ |γ|, δ ≥ 0) were set
on synthetic data and bind in some real windows, where the robust standard errors are not valid.

**L-011 — The data feed is filled during the day and has small defects in every ticker.** On
2026-11-27 the database held part of that session before the close, and after the close SPY and
ORCL still missed their last 14 minutes (12:46–12:59, F-014). Zero-range bars with volume appear
in all 11 tickers. Any run that does not cap the end date at the last *completed* session (G-07)
can mix complete and partial days.

**L-008 follow-up (2026-11-28).** Resolved for NVDA: the two sessions were back-filled and match
Yahoo bar for bar (F-016, D-026). RUN-001…RUN-005 were computed without them.
