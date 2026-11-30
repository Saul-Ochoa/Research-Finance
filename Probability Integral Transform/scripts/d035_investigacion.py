"""D-035 follow-up (post-hoc, after its acceptance criterion (2) failed in the notebook): is the GATE-FHS opening
rejection with the aligned DGP a chance draw or systematic?

On the RUN-006 calendar (27 sessions, 25 test days, early close included), many seeds of the gate's production
DGP, the OLD one (arch's simulator, opening factor outside the recursion) and the ALIGNED one (D-035), are fitted
by the gate's `t` and `FHS` variants. Only the 1-step forecast is computed (the opening KS does not depend on the
Monte Carlo paths). Output: opening and all-minutes KS p and the opening hit rate per seed.

    python scripts/d035_investigacion.py --indice <dir>                  # saves the calendar once (database)
    python scripts/d035_investigacion.py --jobs 342 1001 --workdir <dir>
    python scripts/d035_investigacion.py --resumir --workdir <dir> --out results/D035-D036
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

PARAMS = np.array([-0.065, 0.158, -0.018, 0.985, 6.0])
APERTURA = dict(A=1.5, B=0.25, C=1.0, n_open=30)
CAPA = dict(u_metodo="resid", u_ventana="expanding", x_open="gap", A_max=10.0, C_max=10.0, min_dias_x=5)
SPECS = {"t": {"mean": "Zero", "dist": "t", "innov": "t"}, "FHS": {"mean": "Zero", "dist": "normal", "innov": "fhs"}}


def dgp(idx, seed, alineado):
    if alineado:
        return L.generar_sintetico_produccion(idx, PARAMS, APERTURA, 2.0, 3, 20, seed=seed)
    return L.generar_sintetico(idx, PARAMS, mean="Zero", dist="t", n_sub=20, seed=seed, sigma_overnight_pct=2.0,
                               gap_df=3, apertura=APERTURA)


def job(seed, w):
    idx = pd.read_pickle(Path(w) / "indice.pkl")
    filas = []
    for alineado in (False, True):
        df = dgp(idx, seed, alineado)
        for k, spec in SPECS.items():
            _, b, _ = L.walk_forward(df, spec, 2, 30, "15min", 1000, 2, n_open=30, seed=seed, solo_1step=True, **CAPA)
            rb = L.resumen_1step(b, "u", 0.95, 0.20, 30)
            filas.append({"semilla": seed, "dgp": "alineado" if alineado else "RUN-006", "variante": k,
                          "ks_p_apertura": rb.loc[1, "ks_p"], "ks_p_todas": rb.loc[0, "ks_p"],
                          "hit_apertura": rb.loc[1, "hit_rate"], "hit_lo_apertura": rb.loc[1, "hit_lo"],
                          "hit_hi_apertura": rb.loc[1, "hit_hi"]})
    pd.DataFrame(filas).to_pickle(Path(w) / f"inv_{seed}.pkl")


def resumir(w, out):
    t = pd.concat([pd.read_pickle(p) for p in sorted(Path(w).glob("inv_*.pkl"))])
    res = t.groupby(["dgp", "variante"]).agg(
        semillas=("semilla", "nunique"),
        rechazos_apertura=("ks_p_apertura", lambda p: int((p < 0.05).sum())),
        ks_p_apertura_mediana=("ks_p_apertura", "median"),
        rechazos_todas=("ks_p_todas", lambda p: int((p < 0.05).sum())),
        hit_apertura_medio=("hit_apertura", "mean"), hit_lo_medio=("hit_lo_apertura", "mean"),
        hit_hi_medio=("hit_hi_apertura", "mean")).reset_index()
    Path(out).mkdir(parents=True, exist_ok=True)
    t.to_csv(Path(out) / "d035_investigacion_por_semilla.csv", index=False)
    res.to_csv(Path(out) / "d035_investigacion.csv", index=False)
    pd.set_option("display.width", 200)
    print(res.round(4).to_string(index=False))
    print(t[t["semilla"] == 342].round(4).to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--indice", default=None)
    ap.add_argument("--jobs", nargs="*", type=int, default=[])
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--resumir", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "results" / "D035-D036"))
    a = ap.parse_args()
    if a.indice:
        df_raw = L.cargar_barras("NVDA", hasta="2026-11-27")
        df, _, _ = L.preparar_barras(df_raw, 5.0, 2)
        pd.to_pickle(df.index, Path(a.indice) / "indice.pkl")
    for s in a.jobs:
        job(s, a.workdir)
        print(s, "listo", flush=True)
    if a.resumir:
        resumir(a.workdir, a.out)
