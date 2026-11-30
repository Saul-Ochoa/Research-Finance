"""G-01 acceptance test (D-038): the refactored code in src/ must reproduce RUN-006 bit for bit.

Every piece of RUN-006 that comes out of the library is recomputed with RUN-006's configuration (same data,
seeds, paths and variants) and written with the same `to_csv` call the notebook used. The files are then
compared BYTE FOR BYTE with results/RUN-006/. Any difference, even in the last printed digit, fails.

Jobs (run them in parallel; each writes a pickle to --workdir):
  real:<variant>   t, FHS, Normal, t-sinGap, t-rolling, t-REG   (cumulative + 1-step walk-forward)
  real1:<variant>  t-PK, t-E0                                    (1-step only, M-04 base)
  gate:<run>       GATE-t, GATE-FHS, DIAG-sinGap, GATE-REG, NULL-REG, DIAG-REG, GATE-PK, DIAG-PK, NULL-PK

    python scripts/reproducir_run006.py --jobs real:t gate:GATE-t --workdir <dir>
    python scripts/reproducir_run006.py --comparar --workdir <dir>

The synthetic gate runs use the generator settings of RUN-006 (the arch-based production DGP, before D-035).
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

REF = ROOT / "results" / "RUN-006"
FIN = "2026-11-27"
SEED, N_SUB, N_SIM, N_OPEN, ALPHA, FAIL = 42, 20, 10_000, 30, 0.95, 0.20
SPEC_T = {"mean": "Zero", "dist": "t", "innov": "t"}
SPEC_FHS = {"mean": "Zero", "dist": "normal", "innov": "fhs"}
SPEC_N = {"mean": "Zero", "dist": "normal", "innov": "normal"}
CAPA = dict(u_metodo="resid", u_ventana="expanding", x_open="gap", A_max=10.0, C_max=10.0, min_dias_x=5)
VARIANTES = {
    "t": dict(spec=SPEC_T, **CAPA), "FHS": dict(spec=SPEC_FHS, **CAPA), "Normal": dict(spec=SPEC_N, **CAPA),
    "t-sinGap": dict(spec=SPEC_T, **{**CAPA, "x_open": None}),
    "t-rolling": dict(spec=SPEC_T, u_metodo="resid", u_ventana="rolling", x_open=None, A_max=3.0),
    "t-REG": dict(spec=SPEC_T, motor="regarch", **CAPA),
}
VARIANTES_1STEP = {"t-PK": dict(spec=SPEC_T, motor="propio", vol_x="parkinson", **CAPA),
                   "t-E0": dict(spec=SPEC_T, motor="propio", vol_x=None, **CAPA)}
PARAMS_SINT = np.array([-0.065, 0.158, -0.018, 0.985, 6.0])
APERTURA_SINT = dict(A=1.5, B=0.25, C=1.0, n_open=N_OPEN)
PARAMS_X_SINT, NU_X_SINT = np.array([-0.028, 0.02, -0.01, 0.983, 0.13]), 10.0
PARAMS_REG_SINT = np.array([-0.070, 0.128, -0.006, 0.987, 0.16, -0.81, 1.0, 0.99, 0.56, 0.49])
NU_REG_SINT = 8.4
SEG_D028 = {"apertura (09:30)": [0], "intradía (10:00–15:15)": list(range(30, 360, 15))}


def datos():
    df_raw = L.cargar_barras("NVDA", hasta=FIN)
    df, _, _ = L.preparar_barras(df_raw, 5.0, 2)
    return df


def wf(df, cfg, seed, solo_1step=False):
    cfg = dict(cfg)
    spec = cfg.pop("spec")
    return L.walk_forward(df, spec, 2, 30, "15min", N_SIM, N_SUB, n_open=N_OPEN, seed=seed,
                          solo_1step=solo_1step, **cfg)


def job(spec, w):
    tipo, k = spec.split(":", 1)
    df = datos()
    s3 = SEED + 300
    if tipo == "real":
        out = wf(df, VARIANTES[k], SEED)
    elif tipo == "real1":
        out = wf(df, VARIANTES_1STEP[k], SEED, solo_1step=True)
    else:
        prod = lambda: L.generar_sintetico(df.index, PARAMS_SINT, mean="Zero", dist="t", n_sub=N_SUB, seed=s3,  # noqa: E731
                                           sigma_overnight_pct=2.0, gap_df=3, apertura=APERTURA_SINT)
        reg = lambda: L.generar_sintetico_reg(df.index, PARAMS_REG_SINT, NU_REG_SINT, APERTURA_SINT, 2.0, 3,  # noqa: E731
                                              seed=s3, n_open=N_OPEN)
        cap = {kk: v for kk, v in CAPA.items()}
        cfg_reg = {kk: v for kk, v in VARIANTES["t-REG"].items()}
        tabla = {"GATE-t": (prod, dict(spec=SPEC_T, **cap), False), "GATE-FHS": (prod, dict(spec=SPEC_FHS, **cap), False),
                 "DIAG-sinGap": (prod, dict(spec=SPEC_T, **{**cap, "x_open": None}), False),
                 "GATE-REG": (reg, cfg_reg, False), "NULL-REG": (prod, cfg_reg, False),
                 "DIAG-REG": (reg, dict(spec=SPEC_T, **cap), False),
                 "GATE-PK": (lambda: L.generar_sintetico_x(df.index, PARAMS_X_SINT, NU_X_SINT, APERTURA_SINT, 2.0, 3,
                                                         N_SUB, seed=s3), VARIANTES_1STEP["t-PK"], True),
                 "DIAG-PK": (lambda: L.generar_sintetico_x(df.index, PARAMS_X_SINT, NU_X_SINT, APERTURA_SINT, 2.0, 3,
                                                         N_SUB, seed=s3), VARIANTES["t"], True),
                 "NULL-PK": (prod, VARIANTES_1STEP["t-PK"], True)}
        gen, cfg, uno = tabla[k]
        out = wf(gen(), cfg, s3, solo_1step=uno)
    pd.to_pickle(out, Path(w) / f"{tipo}_{k}.pkl")


def comparar(w):
    w = Path(w)
    tmp = w / "csv"
    tmp.mkdir(exist_ok=True)
    escritos = []

    def escribir(df, nombre, **kw):
        df.to_csv(tmp / nombre, **kw)
        escritos.append(nombre)

    WF = {k: pd.read_pickle(w / f"real_{k}.pkl") for k in VARIANTES}
    for k, (a, b, lg) in WF.items():
        res = {"close": L.resumen_por_horizonte(a, "u_close", ALPHA, FAIL),
               "high": L.resumen_por_horizonte(a, "u_high", ALPHA, FAIL),
               "low": L.resumen_por_horizonte(a, "u_low", ALPHA, FAIL),
               "bench_close": L.resumen_por_horizonte(a, "u_bench", ALPHA, FAIL),
               "1step": L.resumen_1step(b, "u", ALPHA, FAIL, N_OPEN),
               "1step_bench": L.resumen_1step(b, "u_bench", ALPHA, FAIL, N_OPEN)}
        for nombre, tabla in res.items():
            escribir(tabla, f"{k}_{nombre}.csv", index=False)
        escribir(lg, f"{k}_wf_log.csv", index=False)
    WF1 = {k: pd.read_pickle(w / f"real1_{k}.pkl") for k in VARIANTES_1STEP}
    for k, (_, _, lg) in WF1.items():
        escribir(lg, f"{k}_wf_log.csv", index=False)
    B1 = {"t": WF["t"][1], **{k: v[1] for k, v in WF1.items()}}
    SEGS = {"todas": None, f"apertura (m ≤ {N_OPEN})": lambda m: m["m"] <= N_OPEN,
            f"resto (m > {N_OPEN})": lambda m: m["m"] > N_OPEN}
    DM_TAB = pd.DataFrame([{"comparación": f"{k1} − {k2}", "segmento": s, **L.dm_log_score(B1[k1], B1[k2], f)}
                           for k1, k2 in (("t-PK", "t"), ("t-PK", "t-E0"), ("t-E0", "t")) for s, f in SEGS.items()])
    escribir(DM_TAB, "m04_dm.csv", index=False)
    A_T, A_R = WF["t"][0], WF["t-REG"][0]
    orig = sorted(A_T["o"].unique())
    SEGS_MS = {**SEG_D028, "todos los orígenes": None, "orígenes desde 10:00 (o ≥ 30)": [o for o in orig if o >= N_OPEN]}
    DM_MS = pd.DataFrame([{"segmento": s, "regla": "D-028" if s in SEG_D028 else "secundario", **L.dm_ms(A_R, A_T, o)}
                          for s, o in SEGS_MS.items()])
    escribir(DM_MS, "m04full_dm_multipaso.csv", index=False)
    B1["t-REG"] = WF["t-REG"][1]
    DM_1S = pd.DataFrame([{"comparación": f"t-REG − {k2}", "segmento": s, **L.dm_log_score(B1["t-REG"], B1[k2], f)}
                          for k2 in ("t", "t-PK") for s, f in SEGS.items()])
    escribir(DM_1S, "m04full_dm_1step.csv", index=False)
    for k in ("GATE-t", "GATE-FHS", "DIAG-sinGap", "GATE-REG", "NULL-REG", "DIAG-REG"):
        a, b, _ = pd.read_pickle(w / f"gate_{k}.pkl")
        res = {"rb": L.resumen_1step(b, "u", ALPHA, FAIL, N_OPEN), "rc": L.resumen_por_horizonte(a, "u_close", ALPHA, FAIL),
               "rh": L.resumen_por_horizonte(a, "u_high", ALPHA, FAIL), "rl": L.resumen_por_horizonte(a, "u_low", ALPHA, FAIL)}
        for kk, t in res.items():
            escribir(t, f"syn_{k}_{kk}.csv", index=False)
    checks = {}
    for k in ("GATE-PK", "DIAG-PK", "NULL-PK"):
        _, b, _ = pd.read_pickle(w / f"gate_{k}.pkl")
        rb = L.resumen_1step(b, "u", ALPHA, FAIL, N_OPEN)
        checks[k] = {"KS 1-step (todas)": float(rb.loc[0, "ks_p"]), "KS 1-step (apertura)": float(rb.loc[1, "ks_p"])}
    escribir(pd.DataFrame(checks), "syn_m04_checks.csv")

    filas = []
    for nombre in escritos:
        nuevo, viejo = (tmp / nombre).read_bytes(), (REF / nombre).read_bytes()
        fila = {"archivo": nombre, "bytes": len(viejo), "identico": nuevo == viejo}
        if not fila["identico"]:
            a, b = pd.read_csv(tmp / nombre), pd.read_csv(REF / nombre)
            num = [c for c in b.columns if c in a and pd.api.types.is_numeric_dtype(b[c])]
            fila["max_dif_rel"] = float(np.nanmax(np.abs(a[num].to_numpy(float) - b[num].to_numpy(float))
                                                  / np.maximum(np.abs(b[num].to_numpy(float)), 1e-300))) if num else np.nan
        filas.append(fila)
    rep = pd.DataFrame(filas)
    rep.to_csv(w / "reproduccion_run006.csv", index=False)
    pd.set_option("display.width", 200)
    print(rep.to_string(index=False))
    print(f"\n{int(rep['identico'].sum())}/{len(rep)} files byte-identical to results/RUN-006")
    return bool(rep["identico"].all())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", nargs="*", default=[])
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--comparar", action="store_true")
    a = ap.parse_args()
    for j in a.jobs:
        job(j, a.workdir)
        print(j, "listo", flush=True)
    sys.exit(0 if (not a.comparar or comparar(a.workdir)) else 1)
