"""G-07 — data-quality check of the 1-minute bars in PostgreSQL (D-022).

Checks every NYSE session from the first bar of each ticker up to the last *completed* session
(the database is filled during the day): missing sessions, missing minutes (390 per session, 210
on early-close days), duplicates, OHLC inconsistencies, zero-range bars and isolated prints.

Run from the project root:
    python scripts/check_data_quality.py                    # every ticker in stock_bars_1m
    python scripts/check_data_quality.py --tickers NVDA SPY --desde 2026-11-01
    python scripts/check_data_quality.py --hasta 2026-11-25

Output: logs/data_quality.log (appended) and logs/data_quality_<TICKER>.csv (one row per day).
Exit code 1 if any ERROR was found, so a scheduler (e.g. Windows Task Scheduler after 16:30 ET)
can flag the run. Credentials come from .env and are never printed.
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data_quality import TZ, chequear_calidad, resumen_texto, ultima_sesion_completa  # noqa: E402

# Sessions known to be missing from the database, reported as WARN instead of ERROR.
# Empty since 2026-11-28: the NVDA sessions 2026-10-28 and 10-29 (L-008, F-014) were back-filled
# and match Yahoo bar for bar (D-026, F-016).
SESIONES_CONOCIDAS: dict[str, list[str]] = {}


def cargar(tickers, desde, hasta):
    from dotenv import load_dotenv
    from sqlalchemy import create_engine, text
    load_dotenv(ROOT / ".env")
    url = (f"postgresql+psycopg2://{os.getenv('DB_USER')}:{quote_plus(os.getenv('DB_PASS', ''))}"
           f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}")
    q = """SELECT symbol, bar_time_utc, open, high, low, close, volume
           FROM public.stock_bars_1m
           WHERE market_session = 'REGULAR'
             AND (bar_time_utc AT TIME ZONE 'America/New_York')::date <= :hasta"""
    params = {"hasta": str(hasta)}
    if desde:
        q += " AND (bar_time_utc AT TIME ZONE 'America/New_York')::date >= :desde"
        params["desde"] = str(desde)
    if tickers:
        q += " AND symbol = ANY(:tickers)"
        params["tickers"] = list(tickers)
    with create_engine(url, pool_pre_ping=True).connect() as conn:
        df = pd.read_sql(text(q + " ORDER BY symbol, bar_time_utc"), conn, params=params)
    df["bar_time_utc"] = pd.to_datetime(df["bar_time_utc"], utc=True)
    return df


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tickers", nargs="*", help="default: every symbol in the table")
    ap.add_argument("--desde", help="first date (default: first bar of each ticker)")
    ap.add_argument("--hasta", help="last date (default: last completed NYSE session)")
    ap.add_argument("--margen-min", type=int, default=30,
                    help="minutes after the close before a session counts as completed (default 30)")
    ap.add_argument("--out", default=str(ROOT / "logs"))
    a = ap.parse_args(argv)

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    log = logging.getLogger("data_quality")
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    for hnd in (logging.FileHandler(out / "data_quality.log", encoding="utf-8"), logging.StreamHandler()):
        hnd.setFormatter(fmt)
        log.addHandler(hnd)

    hasta = pd.Timestamp(a.hasta).date() if a.hasta else ultima_sesion_completa(margen_min=a.margen_min)
    df = cargar(a.tickers, a.desde, hasta)
    if df.empty:
        log.error("no REGULAR bars found for %s up to %s", a.tickers or "any ticker", hasta)
        return 1
    log.info("check up to %s (last completed session) — %d tickers", hasta, df["symbol"].nunique())
    n_err = 0
    for tk, g in df.groupby("symbol"):
        g = g.set_index("bar_time_utc").sort_index()
        g.index = g.index.tz_convert(TZ)
        por_dia, inc = chequear_calidad(g, desde=a.desde, hasta=hasta,
                                        sesiones_conocidas=SESIONES_CONOCIDAS.get(tk, ()))
        por_dia.to_csv(out / f"data_quality_{tk}.csv")
        for r in inc.itertuples():
            nivel = {"ERROR": log.error, "WARN": log.warning}.get(r.severidad, log.info)
            nivel("%s %s %s: %s", tk, r.fecha, r.codigo, r.detalle)
        n_e = int((inc["severidad"] == "ERROR").sum())
        n_err += n_e
        log.info(resumen_texto(tk, por_dia, inc.iloc[0:0]))
    if n_err:
        log.error("data-quality check FAILED: %d error(s). Per-day tables in %s", n_err, out)
        return 1
    log.info("data-quality check passed (warnings, if any, are listed above)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
