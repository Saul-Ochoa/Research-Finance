"""Production forecast from the terminal (D-040): the validated `t-sinGap` model for the next 30 minutes.

    python scripts/run_production.py --ticker NVDA --date latest
    python scripts/run_production.py --ticker NVDA --date 2026-11-26 --hora 09:30
    python scripts/run_production.py --ticker NVDA --date latest --shadow --esperar-ny 09:35   # scheduled (D-041)

`--date latest` takes the last session in the database. `--hora auto` (default) forecasts from the last bar if
the session is in progress, or from the last origin with the full 30 minutes if it is complete (historical
forecast, with the realized bars). All the logic is in `src/production.py` and `src/shadow.py`; this script
parses, prints and saves. Output: console summary, a CSV of percentiles in results/PROD/reports/ and a PNG fan
chart in results/PROD/figures/ (both git-ignored).

--shadow (D-041): today's live forecast only, saved for the end-of-day scoring (scripts/update_logs.py). On a
day without an NYSE session it logs [INFO] Mercado cerrado and exits 0; with no bars of today in PostgreSQL after
10 minutes of retries it logs [ERROR] to results/PROD/logs/shadow_errors.log and exits 1.
"""
import argparse
import sys
import time
import warnings
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

from src.production import (SERIES, ErrorProduccion, grafico_abanico, pronosticar,  # noqa: E402
                            resumen_horizontes, tabla_percentiles)
from src.shadow import ErrorShadow, esperar_hasta_ny, pronostico_shadow, rutas  # noqa: E402


def imprimir(pr, resumen):
    if pr["en_vivo"]:
        modo = "EN VIVO (desde la última barra)"
    elif pr["barras_faltantes_al_cierre"]:
        modo = (f"HISTÓRICO: la sesión cerró pero a la base le faltan sus últimas "
                f"{pr['barras_faltantes_al_cierre']} barras")
    else:
        modo = "HISTÓRICO (las barras realizadas se muestran al lado)"
    print(f"\n{pr['ticker']} · sesión {pr['fecha']} · origen {pr['ts_origen']:%H:%M} NY · {modo}")
    if pr["aviso_datos"]:
        print(f"⚠️  {pr['aviso_datos']}")
    print(f"S0 = {pr['S0']:.2f} USD (close de la barra de origen) · horizonte {pr['H']} min")
    p = pr["params"]
    print(f"Modelo t-sinGap: {pr['modelo']}-t, media cero, ajustado con {', '.join(map(str, pr['dias_train']))}"
          f" | ν = {p.get('nu', float('nan')):.2f} | capa de apertura A = {pr['A']:.2f}, B = {pr['B']:.3f} "
          f"({pr['n_dias_capa']} sesiones) | σ primer paso = {pr['sigma2_1'] ** 0.5:.4f} %")
    dq = pr["dq_inc"]
    n_warn = int((dq["severidad"] == "WARN").sum()) if len(dq) else 0
    print(f"G-07: {pr['n_errores_dq']} errores, {n_warn} avisos · prints reparados: {pr['ticks_reparados']}")
    print("Media cero: el modelo pronostica la volatilidad, no la dirección (D-019). La mediana puede separarse "
          "un poco de S0 por la asimetría del EGARCH (γ) y el ruido de simulación.")
    hay_real = "real" in resumen
    for h, g in resumen.groupby("h"):
        print(f"\n+{h} min ({g['hora'].iloc[0]})")
        print(f"   {'':24s} {'P50':>9s}   {'IC 90 % [P5, P95]':>21s}   {'IC 95 % [P2.5, P97.5]':>21s}"
              + (f"   {'real':>9s} {'PIT':>6s}" if hay_real else ""))
        for r in g.itertuples(index=False):
            r = r._asdict()
            lin = (f"   {SERIES[r['serie']]:24s} {r['p50']:9.2f}   [{r['p5']:9.2f}, {r['p95']:9.2f}]"
                   f"   [{r['p2_5']:9.2f}, {r['p97_5']:9.2f}]")
            if hay_real:
                lin += f"   {r['real']:9.2f} {100 * r['pit']:5.1f}%"
            print(lin)
    print("\nValidado (F-017, 95 %): close y high / low de la barra cubren. Los IC del 90 % y el máximo / mínimo "
          "desde el origen no están validados.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ticker", default="NVDA")
    ap.add_argument("--date", default="latest", help="latest o YYYY-MM-DD")
    ap.add_argument("--hora", default="auto", help="auto o HH:MM (barra de origen, hora de Nueva York)")
    ap.add_argument("--sims", type=int, default=10_000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(ROOT / "results" / "PROD"))
    ap.add_argument("--permitir-errores", action="store_true", help="seguir aunque G-07 encuentre errores")
    ap.add_argument("--shadow", action="store_true", help="pronóstico shadow de hoy (D-041), para update_logs.py")
    ap.add_argument("--esperar-ny", metavar="HH:MM", help="esperar hasta esa hora de Nueva York antes de empezar")
    ap.add_argument("--ahora", help="solo ensayos de --shadow: reloj fijo 'YYYY-MM-DD HH:MM:SS' (hora NY)")
    a = ap.parse_args()

    if a.esperar_ny:
        esperar_hasta_ny(a.esperar_ny)
    t0 = time.perf_counter()
    if a.shadow:
        return shadow(a, t0)
    try:
        pr = pronosticar(ticker=a.ticker, fecha=a.date, hora=a.hora, seed=a.seed,
                         permitir_errores=a.permitir_errores, n_sim=a.sims)
    except ErrorProduccion as e:
        print(f"❌ {e}")
        print(f"Tiempo de ejecución: {time.perf_counter() - t0:.1f} s")
        return 1
    tabla = tabla_percentiles(pr)
    resumen = resumen_horizontes(tabla).rename(columns=lambda c: c.replace(".", "_"))
    imprimir(pr, resumen)

    r = rutas(Path(a.out))
    base = f"{a.ticker}_{pr['fecha']}_{pr['ts_origen']:%H%M}"
    tabla.to_csv(r["reports"] / f"{base}_percentiles.csv", index=False)
    grafico_abanico(pr, r["figures"] / f"{base}_abanico.png")
    print(f"\nGuardado: {r['reports'] / (base + '_percentiles.csv')}\n          {r['figures'] / (base + '_abanico.png')}")
    print(f"Tiempo de ejecución: {time.perf_counter() - t0:.1f} s")
    return 0


def shadow(a, t0):
    """--shadow: today's live forecast (D-041). Exit 0 if made or not due (market closed, already made)."""
    ahora = pd.Timestamp(a.ahora, tz="America/New_York") if a.ahora else None
    try:
        res = pronostico_shadow(a.ticker, out=Path(a.out), ahora=ahora, seed=a.seed, n_sim=a.sims)
    except ErrorShadow:
        print(f"Tiempo de ejecución: {time.perf_counter() - t0:.1f} s")
        return 1
    if res["estado"] == "ok":
        pr = res["pr"]
        imprimir(pr, resumen_horizontes(tabla_percentiles(pr)).rename(columns=lambda c: c.replace(".", "_")))
        print("\nGuardado:\n" + "\n".join(f"          {v}" for v in res["archivos"].values()))
    print(f"Tiempo de ejecución: {time.perf_counter() - t0:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
