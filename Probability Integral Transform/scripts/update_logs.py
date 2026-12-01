"""End-of-day scoring of the shadow forecasts (D-041), scheduled at 16:05 New York time.

    python scripts/update_logs.py                      # NVDA, today
    python scripts/update_logs.py --esperar-ny 16:05   # as the scheduled task runs it

1. No NYSE session today: [INFO] Mercado cerrado, exit 0.
2. Today's shadow forecast (results/PROD/reports/NVDA_<today>_shadow_percentiles.csv) is missing: [ERROR] to
   results/PROD/logs/shadow_errors.log.
3. Every shadow forecast without a row in results/PROD/shadow_log.csv is scored against the realized bars in
   PostgreSQL (h = 5, 15, 30; close, bar high, bar low: P2.5, P5, P50, P95, P97.5, realized, PIT, 95 % miss).
   Forecasts whose bars are not in the database yet stay pending; after 3 sessions they are an [ERROR].
Exit code 1 if an [ERROR] was logged. All the logic is in `src/shadow.py`."""
import argparse
import sys
import time
import warnings
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

from src.shadow import cierre_del_dia, esperar_hasta_ny  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ticker", default="NVDA")
    ap.add_argument("--out", default=str(ROOT / "results" / "PROD"))
    ap.add_argument("--esperar-ny", metavar="HH:MM", help="esperar hasta esa hora de Nueva York antes de empezar")
    ap.add_argument("--ahora", help="solo ensayos: reloj fijo 'YYYY-MM-DD HH:MM:SS' (hora NY)")
    a = ap.parse_args()
    if a.esperar_ny:
        esperar_hasta_ny(a.esperar_ny)
    t0 = time.perf_counter()
    ahora = pd.Timestamp(a.ahora, tz="America/New_York") if a.ahora else None
    reloj = ahora if ahora is not None else pd.Timestamp.now(tz="America/New_York")
    print(f"=== update_logs {reloj:%Y-%m-%d %H:%M:%S} NY{' (ensayo)' if ahora is not None else ''} ===", flush=True)
    codigo = cierre_del_dia(a.ticker, out=Path(a.out), ahora=ahora)
    print(f"Tiempo de ejecución: {time.perf_counter() - t0:.1f} s")
    return codigo


if __name__ == "__main__":
    sys.exit(main())
