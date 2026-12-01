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

**L-012 — The D-028 verdict is provisional and the multi-step test has low power on 25 days.**
The synthetic power of the rule is about 4/8 at 25 test days and 7/8 at 60 (F-018 c). The
multi-step score is computed at 22 origins per day (every 15 minutes), against 390 minutes for the
1-step score, and its 30 horizons per origin are strongly correlated. A non-significant
multi-step result next to a highly significant 1-step result (F-018 e) is therefore partly a
difference in sample density, not only in information.

**L-013 — The D-028 comparison is not a clean test of "range information".** `t-REG` and `t`
differ in more than the range. `t-REG` is always an EGARCH, while `t` falls back to GARCH(1,1) in
11/25 real windows. It also has its own opening term λ g(m), and its κ u can absorb the opening
mismatch between the filter and the opening layer (D-030). On one seed of the production DGP,
where the range adds nothing, `t-REG` beat `t` multi-step with p = 0.021 (SIZE-REG, F-018 b),
against p = 0.70 on the development seed. The size of the D-028 test is therefore not established.
At 1 step the engine effect is nil (`t-E0` − `t`, p = 0.34), but there is no multi-step control
with κ = 0.

**L-014 — `t-REG` high/low forecasts come from the production bridge, not from its measurement
equation.** On its own DGP, the high/low PITs of `t-REG` reject uniformity (GATE-REG min Holm
p ≈ 10⁻⁴), so its high/low forecasts are not a test of the model and should not be used. The
no-collapse bound δ ≤ φ binds in 12/25 real windows, where the robust standard errors are not
valid.

**L-015 — The sample month has extreme events and one gap could not be verified.** The 25 test
days include the 2026-11-12 CEO-resignation session (gap −14 %), a −12 % session on 11-20 and a
**+32.8 % overnight gap on 11-23**, which could not be matched to an independent source. G-07
does not check overnight gaps. Single days dominate some statistics: 11-12 alone turns the 09:30
multi-step difference from positive to negative (F-018 g), and the largest gaps drive the
opening-layer C (F-017 d). Bar volumes are also irregular (a few bars per day with 50 M–2 B
shares), which matters only for the zero-range check of G-07.

**L-015 follow-up (2026-11-30).** G-07 now flags overnight gaps above 15 % (D-032). The NVDA gap of
2026-11-23 is flagged, and it is part of a gap-up in all 11 tickers after a two-day market-wide
fall (F-019), so it is not an NVDA-specific ingestion error. It stays in the sample unless the
check of the source shows otherwise. If 2026-11-20 or 11-23 is corrected in the database,
`REPRO_HASTA` moves to that date and the later test days no longer reproduce RUN-006.

**L-016 — The extreme-volume check is a heuristic, and the 09:30 volume is not checked.** The
factor 50 separates NVDA's cumulative-volume bars from normal bars (normal bars stay below about
20 × the session median). In a quiet ticker or on a day with genuine block trades it can flag real
volume. Early in the day, when the cumulative volume is still small, it can miss a cumulative
print. The 09:30 bar is exempt because the opening auction is legitimately large, but from
2026-11-09 on NVDA's 09:30 volumes (18–124 M shares) may carry the same error. The model does not
use volume; any future use of volume (for example as an opening covariate) needs a clean source
first.

**L-013 follow-up (2026-11-30).** The D-034 controls answer it: the engine is not the cause
(`t-R0` − `t`, 0/8 false positives). The size problem comes from the measurement equation, and it
is spread over the whole day, so the opening-mismatch explanation given here and in D-030 is wrong
(F-018 addendum).

**L-017 — At 60 days the blocking gate will probably reject the opening for every variant.** The
synthetic generator applies its opening seasonality as r × s(m), outside its variance recursion.
The pipeline's simulator feeds f·e into the recursion (D-013), and the filter sees the scaled
shocks. With 25 test days the opening KS could not see the mismatch (GATE-t p = 0.26). On 60-day
samples it rejects at 5 % in 5 of 8 seeds for `t`, `t-R0` and `t-REG` alike (F-018 addendum b).
Unchanged, the binding run would probably stop at the gate because of how the test data are
generated, not because of a pipeline error. Any fix changes the gate, so it has to be decided and
pre-registered before that run (D-024, D-030). Two options: align the generator's opening with
D-013, or make the gate's opening KS informative.

**L-015 closed (2026-11-30).** The source confirms the 2026-11-23 move as a real market event
(the return of Jensen Huang as CEO). It stays in the data and G-07 reports it as INFO (D-037).

**L-017 follow-up (2026-11-30): still open, and worse than described.** The aligned gate DGP of
D-035 failed its acceptance criterion (2) and was not adopted (F-020 e). The investigation
(F-020 f) shows that the current gate's opening KS rejects in 19–29 % of seeds already at 25 test
days, not only at 60. Each blocking run therefore has a sizeable chance of stopping for a reason
unrelated to the code, and a pass says less than it seems. A gate design has to be decided and
pre-registered before the 60-day run.

**L-018 — On real data the share of the range's gain that goes beyond correcting estimation
error is not identified.** The oracle diagnostic (D-036) shows that on a DGP with no range term
the Realized EGARCH's gain is at most the correction of parameter-estimation error. On real data
there is no oracle. Of the real 1-step gain over `t-R0` (+0.0117 per minute, about 2.7 times the
synthetic gain), it is unknown how much is that correction and how much is other information.
D-028 decides adoption only (D-036).

**L-019 — The estimated opening layer under-covers slightly when the data follow the model.** On
synthetic data generated the way the pipeline models the opening (D-035 DGP), the 95 % interval
of the first 30 minutes misses about 6–6.5 % of the time. This holds at 25 and 60 days, in both
tails, and also with the true EGARCH parameters (F-020 c, f), so the opening-layer estimate is the
cause. On real data the opening coverage is correct (5.33 %, F-017), so this is a property of the
estimator to watch at 60 days, not a failure seen in the data.

**L-017 follow-up (2026-11-30, v3.9): the opening check is fixed by D-039.** The gate's 1-step
checks now count rejections over 10 fixed seeds of the aligned DGP. Each of the four checks
stops the gate by chance with probability 1.2 %, at most 4.6 % for all four. The rule passed its
25-day acceptance (F-021 a). What remains of L-017: the gate's other checks still run on one seed
(342). Each of them keeps a false-stop chance of about 5 %, so some false stops are still possible.

**L-020 — The production tool forecasts only what was validated, and only as fresh as the
database.** `scripts/run_production.py` (D-040) runs the validated `t-sinGap` model exactly
(F-021 b). Its output still carries these limits:
- **Validated output.** Only the 95 % intervals of the close and of the bar's high and low have
  been validated (F-017). The 90 % intervals and the running max / min since the origin are
  printed but have never been tested. On the real data the PIT's body drifts, so the inner
  quantiles are less reliable than the 95 % tails (D-019).
- **No direction.** The median is not a price forecast. The model has zero mean (D-019), and any
  gap between the median and S0 comes from the EGARCH asymmetry and the simulation (F-021 d).
- **Data timeliness.** The tool forecasts from the last bar in the database. When the ingestion
  lags, the forecast is historical and the tool says so; on 2026-11-30 the base had no bars of
  that session. A forecast is live only when the database is.
- **No pre-open forecast.** The model does not cross the close or the overnight gap (D-033), so
  there is no forecast for a session before its first bar.
- **Each run is one draw.** The Monte Carlo quantiles of 10,000 paths carry noise of a few cents
  at the tails, and the seed is fixed (42) for reproducibility.

**L-021 — Shadow production is only as good as the intraday ingestion and the machine it runs
on.** D-041 reads PostgreSQL only.
- **Loading schedule.** The database is filled in one batch per session at night (F-022 b), so
  shadow forecasts start only once the ingestion is intraday. It has to store today's closed bars
  by about 09:45 New York time (the 10-minute retry window), and the session's bars after the
  close.
- **A lost day stays lost.** It is not back-filled: a forecast made later from the stored bars
  would not be prospective.
- **Forming bars.** If the ingestion stores a bar that is still forming, the tool ignores it, and
  the scoring flags a changed origin close (`revision_S0`).
- **Origins vary.** The origin is the last closed bar at run time, so it varies with the
  ingestion's timing (09:3x). A task that starts late runs as soon as the machine is available,
  so its origin can fall outside the opening window. The origin is recorded in each row.
- **The machine.** The Windows tasks run only while the machine is on and the user is logged on.
- **Weak test at 60 rows.** With 60 forecasts per cell and Holm over the 9 cells, a cell is
  flagged with these probabilities (binomial, first Holm step):

  | True miss rate | Flagged |
  |----------------|---------|
  | 7 % | about 2 % |
  | 10 % | 14 % |
  | 15 % | 56 % |
  | 20 % | 87 % |

  The reading can catch a gross failure only. The three horizons of a day share an origin, so
  its cells are not independent.

**L-021 follow-up (2026-12-01, v3.11): shadow production is now a nightly batch (D-042).** The limits
tied to the intraday ingestion and the scheduled tasks no longer apply: the retry window,
forming bars, varying origins, the machine being on at 09:35. These replace them:
- **Not prospective in time.** The forecast is made at night, when the session's bars are already
  in the database. That it is out of sample rests on two things:
  - the truncation at 09:35, which is tested (F-023 b);
  - the frozen model, configuration and seed.
  The commit in each row shows which code made it, but nothing stops a run with other code. The
  protection is procedural: the log is append-only and the first row stands.
- **Sessions are missed when no one runs the script.** A missed session can be run on any later
  night, with the same result, since it uses only bars up to 09:35. The monitor lists the sessions
  without a row.
- **Vendor revisions.** The bars are Yahoo's consolidated ones as ingested at night. A forecast and
  its score use the same stored bars, so a vendor revision before the ingestion is invisible.
- **The reading at 60 rows stays weak** (L-021): a cell that misses 15 % of the time is flagged
  only about half the time.
