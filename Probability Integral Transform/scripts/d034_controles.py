"""Secondary checks of the D-028 rule, pre-registered in D-034 (run after notebook v3.7 was frozen).

Three kinds of job, each writing pickles to --workdir; --resumir builds the tables.

  size:<seed>      62 synthetic sessions from the gate's PRODUCTION DGP (zero-mean EGARCH-t, opening layer
                   A = 1.5, B = 0.25, C = 1.0, gaps 2 %·t(3), 20-step bridge ranges). Runs `t`, `t-REG` and
                   `t-R0` (2,000 paths, 2 bridge sub-steps, origins every 15 minutes). Size of the D-028 DM.
  potencia:<seed>  the Realized EGARCH DGP of the power study (scripts/m04_potencia_regarch.py), `t` and
                   `t-R0`. Together with that study's pow_<seed>.pkl (t-REG − t) it gives t-REG − t-R0.
  real:<variant>   NVDA, the RUN-006 sample (2026-10-21 → 2026-11-27), the notebook's settings (10,000
                   paths, 20 sub-steps, seed 42). Variants: t, t-REG, t-R0, t-sinGap, t-REG-sinGap.

    python scripts/d034_controles.py --jobs size:601 real:t-R0 --workdir <dir>
    python scripts/d034_controles.py --resumir --workdir <dir> --pow-dir <dir with pow_5xx.pkl> --out results/RUN-006

The lib is read from the notebook's cell tagged 'lib' (or PIT_LIB_FILE). Real data come from PostgreSQL with
the notebook's query and cleaning (credentials from .env, never printed).
"""
import argparse
import os
import sys
import warnings
from pathlib import Path
from urllib.parse import quote_plus

import nbformat
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
SPEC_T = {"mean": "Zero", "dist": "t", "innov": "t"}
CAPA = dict(u_metodo="resid", u_ventana="expanding", x_open="gap", A_max=10.0, C_max=10.0, min_dias_x=5)
SIN_GAP = {**CAPA, "x_open": None}
VARIANTES = {"t": dict(CAPA), "t-REG": dict(motor="regarch", **CAPA),
             "t-R0": dict(motor="regarch", sin_rango=True, **CAPA),
             "t-sinGap": dict(SIN_GAP), "t-REG-sinGap": dict(motor="regarch", **SIN_GAP)}
PARAMS_PROD = np.array([-0.065, 0.158, -0.018, 0.985, 6.0])          # gate DGP (notebook § 4)
APERTURA = dict(A=1.5, B=0.25, C=1.0, n_open=30)
PAR_REG = np.array([-0.070, 0.128, -0.006, 0.987, 0.16, -0.81, 1.0, 0.99, 0.56, 0.49])
NU_REG = 8.4
INTRADIA = list(range(30, 360, 15))                                   # D-028 rule segment
SEGMENTOS = {"apertura (09:30)": [0], "intradía (10:00–15:15)": INTRADIA, "todos los orígenes": None}
FIN_REAL = "2026-11-27"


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


def indice_sintetico():
    return pd.DatetimeIndex(np.concatenate([
        pd.date_range(f"{d.date()} 09:30", periods=390, freq="1min", tz="America/New_York")
        for d in pd.bdate_range("2027-01-04", periods=62)]))


def cargar_real(lib):
    from dotenv import load_dotenv
    from sqlalchemy import create_engine, text
    load_dotenv(ROOT / ".env")
    url = (f"postgresql+psycopg2://{os.getenv('DB_USER')}:{quote_plus(os.getenv('DB_PASS', ''))}"
           f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}")
    q = text("SELECT bar_time_utc, open, high, low, close, volume FROM public.stock_bars_1m "
             "WHERE symbol = 'NVDA' AND market_session = 'REGULAR' ORDER BY bar_time_utc")
    with create_engine(url, pool_pre_ping=True).connect() as conn:
        df = pd.read_sql(q, conn)
    df["bar_time_utc"] = pd.to_datetime(df["bar_time_utc"], utc=True)
    df = df.set_index("bar_time_utc").sort_index()
    df.index = df.index.tz_convert("America/New_York")
    df = df[df.index.date <= pd.Timestamp(FIN_REAL).date()]
    df = df.between_time("09:30", "15:59").dropna(subset=["close"])
    df, _ = lib["limpiar_ticks"](df, 5.0, 2)
    return df


def correr(lib, df, variante, n_sim, n_sub, seed):
    return lib["walk_forward"](df, SPEC_T, 2, 30, "15min", n_sim, n_sub, n_open=30, seed=seed,
                               **VARIANTES[variante])


def job(lib, spec, workdir):
    tipo, arg = spec.split(":", 1)
    w = Path(workdir)
    if tipo == "size":
        seed = int(arg)
        df = lib["generar_sintetico"](indice_sintetico(), PARAMS_PROD, mean="Zero", dist="t", n_sub=20, seed=seed,
                                      sigma_overnight_pct=2.0, gap_df=3, apertura=APERTURA)
        for v in ("t", "t-REG", "t-R0"):
            a, b, lg = correr(lib, df, v, 2000, 2, seed)
            pd.to_pickle({"a": a, "b": b, "log": lg}, w / f"size_{seed}_{v}.pkl")
    elif tipo == "potencia":
        seed = int(arg)
        df = lib["generar_sintetico_reg"](indice_sintetico(), PAR_REG, NU_REG, APERTURA, 2.0, 3, seed=seed)
        for v in ("t", "t-R0"):
            a, b, lg = correr(lib, df, v, 2000, 2, seed)
            pd.to_pickle({"a": a[["dia", "o", "h", "ls_cum"]], "log": lg}, w / f"pot_{seed}_{v}.pkl")
    elif tipo == "real":
        df = cargar_real(lib)
        a, b, lg = correr(lib, df, arg, 10_000, 20, 42)
        pd.to_pickle({"a": a, "b": b, "log": lg}, w / f"real_{arg}.pkl")
    else:
        raise ValueError(spec)


def dif_ms(a1, a2, origenes=None):
    m = a1[["dia", "o", "h", "ls_cum"]].merge(a2[["dia", "o", "h", "ls_cum"]], on=["dia", "o", "h"],
                                               suffixes=("_1", "_2"))
    if origenes is not None:
        m = m[m["o"].isin(origenes)]
    return (m["ls_cum_1"] - m["ls_cum_2"]).groupby(m["dia"]).mean()


def resumir(lib, workdir, pow_dir, out):
    dm = lib["diebold_mariano"]
    w = Path(workdir)
    out = Path(out)
    PARES = [("t-REG", "t"), ("t-R0", "t"), ("t-REG", "t-R0")]

    # ---- (1) size on the production DGP
    filas = []
    for seed in sorted({int(p.stem.split("_")[1]) for p in w.glob("size_*_t.pkl")}):
        A = {v: pd.read_pickle(w / f"size_{seed}_{v}.pkl")["a"] for v in ("t", "t-REG", "t-R0")}
        for v1, v2 in PARES:
            d = dif_ms(A[v1], A[v2], INTRADIA)
            for n in (25, 60):
                r = dm(d.iloc[:n])
                filas.append({"semilla": seed, "comparación": f"{v1} − {v2}", "dias_test": n, "media": r["media"],
                              "p": r["p"], "falso_positivo": bool(r["media"] > 0 and r["p"] < 0.05)})
    tam = pd.DataFrame(filas)
    tam_res = tam.groupby(["comparación", "dias_test"]).agg(
        semillas=("semilla", "nunique"), falsos_positivos=("falso_positivo", "sum"),
        media=("media", "mean"), p_mediana=("p", "median")).reset_index()
    tam_res["sobredimensionado (≥ 2/8)"] = tam_res["falsos_positivos"] >= 2
    tam.to_csv(out / "d034_tamano_por_semilla.csv", index=False)
    tam_res.to_csv(out / "d034_tamano.csv", index=False)

    # ---- (1b) gate of t-R0 on seed 601 (D-034 (6)) and engine diagnostics on the production DGP
    g = pd.read_pickle(w / "size_601_t-R0.pkl")
    rb = lib["resumen_1step"](g["b"], "u", 0.95, 0.20, 30)
    rc = lib["resumen_por_horizonte"](g["a"], "u_close", 0.95, 0.20)
    gate = pd.DataFrame([{"chequeo": "KS 1-step (todas)", "p": float(rb.loc[0, "ks_p"])},
                         {"chequeo": "KS 1-step (apertura)", "p": float(rb.loc[1, "ks_p"])},
                         {"chequeo": "KS close, min Holm", "p": float(rc["ks_p_holm"].min())}])
    gate["pasa"] = gate["p"] > 0.05
    gate.to_csv(out / "d034_gate_r0.csv", index=False)
    motor = pd.DataFrame([{"semilla": int(p.stem.split("_")[1]),
                           "t: GARCH(1,1) (ventanas)": int((pd.read_pickle(p)["log"]["modelo"] == "GARCH(1,1)").sum()),
                           "ventanas": len(pd.read_pickle(p)["log"])} for p in sorted(w.glob("size_*_t.pkl"))])
    motor.to_csv(out / "d034_tamano_motor.csv", index=False)

    # ---- (2) power of t-REG − t-R0 on the Realized EGARCH DGP
    filas = []
    for seed in sorted({int(p.stem.split("_")[1]) for p in w.glob("pot_*_t.pkl")}):
        at = pd.read_pickle(w / f"pot_{seed}_t.pkl")["a"]
        a0 = pd.read_pickle(w / f"pot_{seed}_t-R0.pkl")["a"]
        old = pd.read_pickle(Path(pow_dir) / f"pow_{seed}.pkl")          # dia, o, h, d = t-REG − t
        m = old.merge(at[["dia", "o", "h", "ls_cum"]], on=["dia", "o", "h"]).merge(
            a0[["dia", "o", "h", "ls_cum"]], on=["dia", "o", "h"], suffixes=("_t", "_r0"))
        m["d_reg_r0"] = m["d"] - (m["ls_cum_r0"] - m["ls_cum_t"])
        m["d_r0_t"] = m["ls_cum_r0"] - m["ls_cum_t"]
        m = m[m["o"].isin(INTRADIA)]
        for col, nombre in (("d_reg_r0", "t-REG − t-R0"), ("d_r0_t", "t-R0 − t"), ("d", "t-REG − t")):
            d = m.groupby("dia")[col].mean()
            for n in (25, 60):
                r = dm(d.iloc[:n])
                filas.append({"semilla": seed, "comparación": nombre, "dias_test": n, "media": r["media"],
                              "p": r["p"], "detecta": bool(r["media"] > 0 and r["p"] < 0.05)})
    pot = pd.DataFrame(filas)
    pot_res = pot.groupby(["comparación", "dias_test"]).agg(
        semillas=("semilla", "nunique"), potencia=("detecta", "mean"), media=("media", "mean"),
        p_mediana=("p", "median")).reset_index()
    pot.to_csv(out / "d034_potencia_r0_por_semilla.csv", index=False)
    pot_res.to_csv(out / "d034_potencia_r0.csv", index=False)

    # ---- (3) real data: reproduction of RUN-006, then the D-034 comparisons
    R = {p.stem[5:]: pd.read_pickle(p) for p in w.glob("real_*.pkl")}
    ref = ROOT / "results" / "RUN-006"
    repro = {}
    for k in ("t", "t-REG", "t-sinGap"):
        if k in R:
            viejo = pd.read_csv(ref / f"{k}_wf_log.csv")
            nuevo = R[k]["log"].reset_index(drop=True)
            num = [c for c in viejo.columns if pd.api.types.is_numeric_dtype(viejo[c]) and c in nuevo]
            repro[k] = bool(len(viejo) == len(nuevo) and np.allclose(viejo[num].to_numpy(float),
                                                                     nuevo[num].to_numpy(float), rtol=1e-9,
                                                                     atol=1e-12, equal_nan=True))
    if "t" in R and "t-REG" in R:
        viejo = pd.read_csv(ref / "m04full_dm_multipaso.csv").set_index("segmento")
        nuevo = dm(dif_ms(R["t-REG"]["a"], R["t"]["a"], INTRADIA))
        repro["DM D-028 intradía (RUN-006)"] = bool(np.isclose(nuevo["p"], viejo.loc["intradía (10:00–15:15)", "p"],
                                                              rtol=1e-9))
    comps = [("t-REG", "t-R0"), ("t-R0", "t"), ("t-REG-sinGap", "t-sinGap"), ("t-REG", "t")]
    filas = []
    for v1, v2 in comps:
        if v1 in R and v2 in R:
            for s, ors in SEGMENTOS.items():
                d = dif_ms(R[v1]["a"], R[v2]["a"], ors)
                filas.append({"comparación": f"{v1} − {v2}", "segmento": s, **dm(d), "dias_a_favor": int((d > 0).sum())})
    real = pd.DataFrame(filas)
    real.to_csv(out / "d034_real.csv", index=False)
    extra = {}
    if "t-R0" in R:
        lg = R["t-R0"]["log"]
        r1 = lib["resumen_1step"](R["t-R0"]["b"], "u", 0.95, 0.20, 30)
        extra = {"t-R0 κ = 0 (ventanas)": int((lg["kappa"] == 0).sum()), "ventanas": len(lg),
                 "t-R0 α = |γ| (ventanas)": int(((lg["alpha"] - lg["gamma"].abs()) < 1e-6).sum()),
                 "t-R0 optimizador OK": int(lg["opt_ok"].sum()),
                 "t-R0 β mediana": float(lg["beta"].median()), "t-R0 ν mediana": float(lg["nu"].median()),
                 "t-R0 1-step hit (todas)": float(r1.loc[0, "hit_rate"]), "t-R0 1-step Kupiec p": float(r1.loc[0, "kupiec_p"]),
                 "t-R0 apertura hit": float(r1.loc[1, "hit_rate"]), "t-R0 apertura Kupiec p": float(r1.loc[1, "kupiec_p"])}
        if "t" in R:
            extra["t: GARCH(1,1) (ventanas)"] = int((R["t"]["log"]["modelo"] == "GARCH(1,1)").sum())
            b = R["t-R0"]["b"][["ts", "dia", "ls"]].merge(R["t"]["b"][["ts", "ls"]], on="ts", suffixes=("_0", "_t"))
            r = dm((b["ls_0"] - b["ls_t"]).groupby(b["dia"]).mean())
            extra["1-step DM t-R0 − t: media"], extra["1-step DM t-R0 − t: p"] = r["media"], r["p"]
        if "t-REG" in R:
            b = R["t-REG"]["b"][["ts", "dia", "ls"]].merge(R["t-R0"]["b"][["ts", "ls"]], on="ts", suffixes=("_r", "_0"))
            r = dm((b["ls_r"] - b["ls_0"]).groupby(b["dia"]).mean())
            extra["1-step DM t-REG − t-R0: media"], extra["1-step DM t-REG − t-R0: p"] = r["media"], r["p"]
    pd.Series({**{f"reproduce RUN-006: {k}": v for k, v in repro.items()}, **extra}).to_csv(out / "d034_real_extra.csv")

    pd.set_option("display.width", 220)
    print("SIZE (production DGP, intraday D-028 DM)\n", tam_res.round(4).to_string(index=False))
    print("\nGATE t-R0 (seed 601)\n", gate.round(4).to_string(index=False))
    print("\nproduction t GARCH fallback on the size DGP\n", motor.to_string(index=False))
    print("\nPOWER on the Realized EGARCH DGP\n", pot_res.round(4).to_string(index=False))
    print("\nREAL\n", real.round(5).to_string(index=False))
    print("\n", pd.Series({**{f'reproduce RUN-006: {k}': v for k, v in repro.items()}, **extra}).to_string())


def posthoc(lib, workdir, out):
    """Post-hoc diagnostics of the size study (not pre-registered; added after reading it, 2026-11-30):
    the 1-step DM on the production DGP, the opening KS of all three variants, and where in the day the
    multi-step t-REG − t-R0 gain sits."""
    dm = lib["diebold_mariano"]
    w, out = Path(workdir), Path(out)
    ks, uno, tramos = [], [], []
    for seed in sorted({int(p.stem.split("_")[1]) for p in w.glob("size_*_t.pkl")}):
        R = {v: pd.read_pickle(w / f"size_{seed}_{v}.pkl") for v in ("t", "t-REG", "t-R0")}
        for v, r_ in R.items():
            rb = lib["resumen_1step"](r_["b"], "u", 0.95, 0.20, 30)
            ks.append({"semilla": seed, "variante": v, "ks_p_todas": rb.loc[0, "ks_p"], "ks_p_apertura": rb.loc[1, "ks_p"],
                       "hit_apertura": rb.loc[1, "hit_rate"], "kupiec_p_todas": rb.loc[0, "kupiec_p"]})
        for v1, v2 in (("t-REG", "t-R0"), ("t-REG", "t"), ("t-R0", "t")):
            b = R[v1]["b"][["ts", "dia", "m", "ls"]].merge(R[v2]["b"][["ts", "ls"]], on="ts", suffixes=("_1", "_2"))
            for seg, mask in (("todas", b["m"] >= 0), ("apertura (m ≤ 30)", b["m"] <= 30), ("resto (m > 30)", b["m"] > 30)):
                d = (b["ls_1"] - b["ls_2"])[mask].groupby(b["dia"][mask]).mean()
                for n in (25, 60):
                    r = dm(d.iloc[:n])
                    uno.append({"semilla": seed, "comparación": f"{v1} − {v2}", "segmento": seg, "dias_test": n,
                                "media": r["media"], "p": r["p"], "falso_positivo": bool(r["media"] > 0 and r["p"] < 0.05)})
        m = R["t-REG"]["a"][["dia", "o", "h", "ls_cum"]].merge(R["t-R0"]["a"][["dia", "o", "h", "ls_cum"]],
                                                              on=["dia", "o", "h"], suffixes=("_r", "_0"))
        m["tramo"] = pd.cut(m["o"], [-1, 0, 89, 179, 269, 359],
                            labels=["09:30", "10:00–11:15", "11:30–12:45", "13:00–14:15", "14:30–15:15"])
        g = (m["ls_cum_r"] - m["ls_cum_0"]).groupby(m["tramo"], observed=True).mean()
        tramos.append(g.rename(seed))
    ks, uno = pd.DataFrame(ks), pd.DataFrame(uno)
    uno_res = uno.groupby(["comparación", "segmento", "dias_test"]).agg(
        falsos_positivos=("falso_positivo", "sum"), media=("media", "mean"), p_mediana=("p", "median")).reset_index()
    tr = pd.DataFrame(tramos)
    tr.loc["media"] = tr.mean()
    ks.to_csv(out / "d034_posthoc_ks.csv", index=False)
    uno.to_csv(out / "d034_posthoc_1step_por_semilla.csv", index=False)
    uno_res.to_csv(out / "d034_posthoc_1step.csv", index=False)
    tr.to_csv(out / "d034_posthoc_tramos.csv")
    print(ks.pivot(index="semilla", columns="variante", values="ks_p_apertura").round(4).to_string())
    print(uno_res.round(5).to_string(index=False))
    print(tr.round(4).to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", nargs="*", default=[])
    ap.add_argument("--workdir", required=True)
    ap.add_argument("--resumir", action="store_true")
    ap.add_argument("--posthoc", action="store_true", help="post-hoc diagnostics of the size study")
    ap.add_argument("--pow-dir", default=None)
    ap.add_argument("--out", default=str(ROOT / "results" / "RUN-006"))
    a = ap.parse_args()
    lib = cargar_lib()
    for j in a.jobs:
        job(lib, j, a.workdir)
        print(j, "listo", flush=True)
    if a.resumir:
        resumir(lib, a.workdir, a.pow_dir or a.workdir, a.out)
    if a.posthoc:
        posthoc(lib, a.workdir, a.out)
    sys.exit(0)
