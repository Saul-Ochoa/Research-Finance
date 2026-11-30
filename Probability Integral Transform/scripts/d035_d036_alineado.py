"""D-035 acceptance and D-036 oracle diagnostic, pre-registered in docs/decisions.md before running.

For each seed: 62 synthetic sessions from the ALIGNED production DGP (`generar_sintetico_produccion`, the
opening factor inside the variance recursion, D-035), with the gate's parameters. Four variants run the same
walk-forward (2-day fit, expanding opening layer with the gap, origins every 15 minutes, h = 1..30, 2,000
paths; 2 bridge sub-steps because high/low are not used here):
  t         production engine (arch, GARCH fallback)
  t-oracle  t with the DGP's true (ω, α, γ, β, ν); its opening layer is still estimated
  t-REG     Realized EGARCH (D-028)
  t-R0      the t-REG engine with κ = 0 and the variance from the returns alone (D-034)

    python scripts/d035_d036_alineado.py --jobs 601 602 --workdir <dir>
    python scripts/d035_d036_alineado.py --resumir --workdir <dir> --out results/D035-D036
"""
import argparse
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import src.lib as L  # noqa: E402

SPEC_T = {"mean": "Zero", "dist": "t", "innov": "t"}
CAPA = dict(u_metodo="resid", u_ventana="expanding", x_open="gap", A_max=10.0, C_max=10.0, min_dias_x=5)
PARAMS = np.array([-0.065, 0.158, -0.018, 0.985, 6.0])            # gate DGP (ω, α, γ, β, ν)
APERTURA = dict(A=1.5, B=0.25, C=1.0, n_open=30)
VARIANTES = {"t": dict(CAPA), "t-oracle": dict(params_oracle=PARAMS, **CAPA),
             "t-REG": dict(motor="regarch", **CAPA), "t-R0": dict(motor="regarch", sin_rango=True, **CAPA)}
INTRADIA = list(range(30, 360, 15))
PARES = [("t-oracle", "t"), ("t-REG", "t-oracle"), ("t-REG", "t"), ("t-REG", "t-R0"), ("t-R0", "t")]


def indice():
    return pd.DatetimeIndex(np.concatenate([
        pd.date_range(f"{d.date()} 09:30", periods=390, freq="1min", tz="America/New_York")
        for d in pd.bdate_range("2027-01-04", periods=62)]))


def job(seed, w):
    df = L.generar_sintetico_produccion(indice(), PARAMS, APERTURA, 2.0, 3, 20, seed=seed)
    for v, cfg in VARIANTES.items():
        a, b, lg = L.walk_forward(df, SPEC_T, 2, 30, "15min", 2000, 2, n_open=30, seed=seed, **cfg)
        pd.to_pickle({"a": a[["dia", "o", "h", "ls_cum", "u_close"]], "b": b[["ts", "dia", "m", "u", "ls"]], "log": lg},
                     Path(w) / f"al_{seed}_{v}.pkl")


def resumir(w, out):
    w, out = Path(w), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    semillas = sorted({int(p.stem.split("_")[1]) for p in w.glob("al_*_t.pkl")})
    ks, dms = [], []
    for s in semillas:
        R = {v: pd.read_pickle(w / f"al_{s}_{v}.pkl") for v in VARIANTES}
        for v, r in R.items():
            rb = L.resumen_1step(r["b"], "u", 0.95, 0.20, 30)
            rc = L.resumen_por_horizonte(r["a"], "u_close", 0.95, 0.20)
            ks.append({"semilla": s, "variante": v, "ks_p_todas": rb.loc[0, "ks_p"], "ks_p_apertura": rb.loc[1, "ks_p"],
                       "hit_apertura": rb.loc[1, "hit_rate"], "kupiec_p_todas": rb.loc[0, "kupiec_p"],
                       "ks_close_min_holm": rc["ks_p_holm"].min(),
                       "garch_fallback": int((r["log"]["modelo"] == "GARCH(1,1)").sum())})
        for v1, v2 in PARES:
            b = R[v1]["b"][["ts", "dia", "ls"]].merge(R[v2]["b"][["ts", "ls"]], on="ts", suffixes=("_1", "_2"))
            d1 = (b["ls_1"] - b["ls_2"]).groupby(b["dia"]).mean()
            dm_ = L.dif_diaria_ms(R[v1]["a"], R[v2]["a"], INTRADIA)
            for prueba, d in (("1-step, todos los minutos", d1), ("multi-paso, intradía 10:00–15:15", dm_)):
                for n in (25, 60):
                    r = L.diebold_mariano(d.iloc[:n])
                    dms.append({"semilla": s, "comparación": f"{v1} − {v2}", "prueba": prueba, "dias_test": n,
                                "media": r["media"], "p": r["p"], "positivo_sig": bool(r["media"] > 0 and r["p"] < 0.05)})
    ks, dms = pd.DataFrame(ks), pd.DataFrame(dms)
    acept = ks.groupby("variante").agg(rechazos_ks_apertura=("ks_p_apertura", lambda p: int((p < 0.05).sum())),
                                       ks_p_apertura_mediana=("ks_p_apertura", "median"),
                                       hit_apertura_mediana=("hit_apertura", "median"),
                                       rechazos_ks_todas=("ks_p_todas", lambda p: int((p < 0.05).sum())),
                                       rechazos_ks_close=("ks_close_min_holm", lambda p: int((p < 0.05).sum())),
                                       garch_fallback_medio=("garch_fallback", "mean"), semillas=("semilla", "nunique"))
    res = dms.groupby(["comparación", "prueba", "dias_test"]).agg(
        positivos_sig=("positivo_sig", "sum"), semillas=("semilla", "nunique"), media=("media", "mean"),
        p_mediana=("p", "median")).reset_index()
    ks.to_csv(out / "d035_ks_por_semilla.csv", index=False)
    acept.to_csv(out / "d035_aceptacion.csv")
    dms.to_csv(out / "d036_dm_por_semilla.csv", index=False)
    res.to_csv(out / "d036_oraculo.csv", index=False)
    pd.set_option("display.width", 220)
    print("D-035 acceptance (opening KS of t: at most 1 of 8 seeds below 0.05)\n", acept.round(4).to_string())
    print("\nD-036\n", res.round(5).to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", nargs="*", type=int, default=[])
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--resumir", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "results" / "D035-D036"))
    a = ap.parse_args()
    for s in a.jobs:
        job(s, a.workdir)
        print(s, "listo", flush=True)
    if a.resumir:
        resumir(a.workdir, a.out)
