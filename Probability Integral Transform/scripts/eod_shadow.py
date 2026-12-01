"""Nightly shadow production (D-042): forecast one finished session from the 09:35 bar and score it at once.

    # after the night's Yahoo Finance ingestion into PostgreSQL:
    python scripts/eod_shadow.py --ticker NVDA --date latest
    python scripts/eod_shadow.py --ticker NVDA --date 2026-12-02     # a session that was missed

Checks the session (NYSE calendar, closed, on or after 2026-12-01, bars 09:30–10:05 in PostgreSQL), runs the
production model from the 09:35 bar (only bars up to 09:35 are used), scores h = 5, 15, 30 for the close and the
bar's high and low, and appends one row to results/PROD/shadow_log.csv. A session already in the log is not
scored again. Every event is also written to results/PROD/logs/eod_shadow.log. Exit code 1 on [ERROR].
All the logic is in `src/shadow.py`."""
import argparse
import sys
import time
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

from src.shadow import HORIZONTES_SHADOW, SERIES_SHADOW, ErrorShadow, eod_shadow, rutas  # noqa: E402

NOMBRES = {"close": "Close", "high": "High (barra)", "low": "Low (barra)"}


def imprimir(res):
    f, pr = res["fila"], res["pr"]
    print(f"\n{f['ticker']} · sesión {f['fecha']} · origen {pr['ts_origen']:%H:%M} NY · S0 = {f['S0']:.2f} USD")
    print(f"Modelo t-sinGap: {f['modelo']}-t, media cero, ajustado con {f['dias_train']} | ν = {f['nu']:.2f} | "
          f"A = {f['A']:.2f}, B = {f['B']:.3f} ({f['n_dias_capa']} sesiones) | σ primer paso = {f['sigma_1']:.4f} %")
    print(f"Barras de la sesión: {f['barras_dia']} de {f['barras_esperadas']} · G-07: {f['n_errores_dq']} errores · "
          f"commit {f['version']}")
    print(f"\n   {'':16s} {'P50':>9s}   {'IC 90 % [P5, P95]':>21s}   {'IC 95 % [P2.5, P97.5]':>21s}   "
          f"{'real':>9s} {'PIT':>6s}")
    for h in HORIZONTES_SHADOW:
        print(f" +{h} min ({pr['ts_h'][h - 1]:%H:%M})")
        for s in SERIES_SHADOW:
            p = f"h{h:02d}_{s}_"
            marca = "  ✗ fuera del 95 %" if f[p + "fuera95"] else ""
            print(f"   {NOMBRES[s]:16s} {f[p + 'p50']:9.2f}   [{f[p + 'p5']:9.2f}, {f[p + 'p95']:9.2f}]   "
                  f"[{f[p + 'p2_5']:9.2f}, {f[p + 'p97_5']:9.2f}]   {f[p + 'real']:9.2f} {100 * f[p + 'pit']:5.1f}%{marca}")
    print("\nValidado (F-017): el IC 95 % de close y high / low de la barra. El 90 % es informativo (L-020).")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ticker", default="NVDA")
    ap.add_argument("--date", default="latest", help="latest o YYYY-MM-DD (una sesión terminada)")
    ap.add_argument("--sims", type=int, default=10_000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(ROOT / "results" / "PROD"))
    a = ap.parse_args()
    t0 = time.perf_counter()
    try:
        res = eod_shadow(a.ticker, a.date, out=Path(a.out), seed=a.seed, n_sim=a.sims)
    except ErrorShadow:
        print(f"Tiempo de ejecución: {time.perf_counter() - t0:.1f} s")
        return 1
    if res["estado"] == "ok":
        imprimir(res)
        r = rutas(Path(a.out))
        print(f"\nGuardado: {r['shadow_log']}\n          {r['reports']} · {r['figures']}")
    print(f"Tiempo de ejecución: {time.perf_counter() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
