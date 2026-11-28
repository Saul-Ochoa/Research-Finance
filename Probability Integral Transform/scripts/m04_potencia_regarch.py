"""Power of the D-028 rule (M-04 full, Realized EGARCH): synthetic Monte Carlo, run before RUN-006.

For each seed, 62 synthetic sessions (390 bars, no early close) are drawn from the Realized EGARCH
DGP of the gate (`generar_sintetico_reg`, parameters = medians of the real training fits, D-028), with
the gate's opening layer and gaps. `t-REG` and the production `t` run the same walk-forward (2-day
fit, expanding opening layer with the gap, origins every 15 minutes, h = 1..30, 2,000 paths; the
bridge uses 2 sub-steps because high/low are not used here). The DM test of D-028 is then computed
on the first 25 test days (the RUN-006 sample size) and on all 60, for each candidate origin set.

    python scripts/m04_potencia_regarch.py --seeds 501 502 503 504 505 506 507 508 --workdir <dir>
    python scripts/m04_potencia_regarch.py --resumir --workdir <dir> --out results/RUN-006

The lib is read from the notebook's cell tagged 'lib' (or from PIT_LIB_FILE). Each seed takes about
15 minutes on one core; run several processes with different seeds in parallel.
"""
import argparse
import os
import warnings
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
PAR = np.array([-0.070, 0.128, -0.006, 0.987, 0.16, -0.81, 1.0, 0.99, 0.56, 0.49])   # NOMBRES_REG
NU = 8.4
APERTURA = dict(A=1.5, B=0.25, C=1.0, n_open=30)
SPEC_T = {"mean": "Zero", "dist": "t", "innov": "t"}
CAPA = dict(u_metodo="resid", u_ventana="expanding", x_open="gap", A_max=10.0, C_max=10.0, min_dias_x=5)
SEGMENTOS = {"apertura (o = 0)": [0],
             "mediodía 12:00–13:00": [150, 165, 180, 195, 210],
             "intradía 10:00–15:15 (o ≥ 30)": list(range(30, 360, 15)),
             "todos los orígenes": list(range(0, 360, 15))}


def cargar_lib():
    alt = os.environ.get("PIT_LIB_FILE")
    if alt:
        src = Path(alt).read_text(encoding="utf-8")
    else:
        nb = nbformat.read(ROOT / "notebooks" / "modelo1.ipynb", as_version=4)
        src = next(c.source for c in nb.cells if c.cell_type == "code" and "lib" in c.metadata.get("tags", []))
    ns: dict = {}
    exec(compile(src, "modelo1.ipynb[lib]", "exec"), ns)
    return ns


def correr(seed, lib, workdir):
    idx = pd.DatetimeIndex(np.concatenate([
        pd.date_range(f"{d.date()} 09:30", periods=390, freq="1min", tz="America/New_York")
        for d in pd.bdate_range("2027-01-04", periods=62)]))
    df = lib["generar_sintetico_reg"](idx, PAR, NU, APERTURA, 2.0, 3, seed=seed)
    a, _, _ = lib["walk_forward"](df, SPEC_T, 2, 30, "15min", 2000, 2, n_open=30, seed=seed, motor="regarch", **CAPA)
    at, _, _ = lib["walk_forward"](df, SPEC_T, 2, 30, "15min", 2000, 2, n_open=30, seed=seed, **CAPA)
    m = a[["dia", "o", "h", "ls_cum"]].merge(at[["dia", "o", "h", "ls_cum"]], on=["dia", "o", "h"], suffixes=("_r", "_t"))
    m["d"] = m["ls_cum_r"] - m["ls_cum_t"]
    m[["dia", "o", "h", "d"]].to_pickle(Path(workdir) / f"pow_{seed}.pkl")


def resumir(lib, workdir):
    filas = []
    for f in sorted(Path(workdir).glob("pow_*.pkl")):
        m = pd.read_pickle(f)
        seed = int(f.stem.split("_")[1])
        for seg, ors in SEGMENTOS.items():
            d = m[m["o"].isin(ors)].groupby("dia")["d"].mean()
            for n in (25, 60):
                r = lib["diebold_mariano"](d.iloc[:n])
                filas.append({"semilla": seed, "segmento": seg, "dias_test": n, "media": r["media"], "p": r["p"],
                              "detecta": bool(r["media"] > 0 and r["p"] < 0.05)})
    det = pd.DataFrame(filas)
    pot = det.groupby(["segmento", "dias_test"]).agg(semillas=("semilla", "nunique"), potencia=("detecta", "mean"),
                                                    media=("media", "mean"), p_mediana=("p", "median")).reset_index()
    return det, pot


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="*", default=[])
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--resumir", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    lib = cargar_lib()
    for s in args.seeds:
        correr(s, lib, args.workdir)
        print(s, "listo", flush=True)
    if args.resumir:
        det, pot = resumir(lib, args.workdir)
        pd.set_option("display.width", 200)
        print(pot.round(4).to_string(index=False))
        if args.out:
            det.to_csv(Path(args.out) / "m04full_potencia_por_semilla.csv", index=False)
            pot.to_csv(Path(args.out) / "m04full_potencia.csv", index=False)
