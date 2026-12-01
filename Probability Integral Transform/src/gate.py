"""G-04 gate, multi-seed 1-step checks (D-039).

The gate's production DGP (aligned, D-035) is drawn with several fixed seeds on the notebook's calendar; each
seed is fitted by the gate's production variants with the 1-step walk-forward only (the 1-step PIT is exact, so
no Monte Carlo is needed). The stop rule counts, per variant and check, the seeds whose KS rejects."""
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from .evaluate import resumen_1step
from .synthetic import generar_sintetico_produccion
from .walkforward import walk_forward

SEMILLAS_D039 = tuple(range(2001, 2011))     # fixed before any run (D-039)
MAX_RECHAZOS_D039 = 2                        # the gate fails with 3 or more rejecting seeds out of 10
ALPHA_KS_D039 = 0.05
CHEQUEOS_D039 = {"KS 1-step (apertura)": 1, "KS 1-step (todas)": 0}   # check → row of `resumen_1step`


def chequeo_1step_semilla(index, seed, variantes, params, apertura, sigma_gap=2.0, gap_df=3, n_sub=20,
                          n_train_dias=2, horizonte=30, n_open=30, alpha_ci=0.95, fail_threshold=0.20):
    """One seed: aligned production DGP on `index`, 1-step walk-forward of every variant.
    variantes: {name: dict(spec=..., **walk_forward kwargs)}. Returns a list of rows (dicts)."""
    dfs = generar_sintetico_produccion(index, params, apertura, sigma_gap, gap_df, n_sub, seed=seed)
    filas = []
    for nombre, cfg in variantes.items():
        cfg = dict(cfg)
        spec = cfg.pop("spec")
        _, b, lg = walk_forward(dfs, spec, n_train_dias, horizonte, "15min", 1000, n_sub, n_open=n_open,
                                seed=seed, solo_1step=True, **cfg)
        rb = resumen_1step(b, "u", alpha_ci, fail_threshold, n_open)
        fila = {"semilla": seed, "variante": nombre, "dias_ok": int((lg["estado"] == "ok").sum()),
                "hit_apertura": float(rb.loc[1, "hit_rate"]), "hit_todas": float(rb.loc[0, "hit_rate"])}
        fila.update({chequeo: float(rb.loc[seg, "ks_p"]) for chequeo, seg in CHEQUEOS_D039.items()})
        filas.append(fila)
    return filas


def _chequeo_kw(kw):
    return chequeo_1step_semilla(**kw)


def gate_multisemilla(index, variantes, params, apertura, semillas=SEMILLAS_D039, n_jobs=1, **kw):
    """Runs `chequeo_1step_semilla` for every seed (in parallel processes when n_jobs > 1).
    Returns one row per (seed, variant), sorted."""
    tareas = [dict(index=index, seed=s, variantes=variantes, params=params, apertura=apertura, **kw)
              for s in semillas]
    if n_jobs > 1:
        with ProcessPoolExecutor(max_workers=n_jobs) as ex:
            res = list(ex.map(_chequeo_kw, tareas))
    else:
        res = [_chequeo_kw(t) for t in tareas]
    return (pd.DataFrame([f for filas in res for f in filas])
            .sort_values(["variante", "semilla"]).reset_index(drop=True))


def regla_multisemilla(tabla, max_rechazos=MAX_RECHAZOS_D039, alpha=ALPHA_KS_D039):
    """D-039: per variant and check, the number of seeds with KS p < alpha; passes if ≤ max_rechazos."""
    filas = []
    for variante, g in tabla.groupby("variante", sort=False):
        for chequeo in CHEQUEOS_D039:
            n_rech = int((g[chequeo] < alpha).sum())
            filas.append({"variante": variante, "chequeo": chequeo, "semillas": len(g), "rechazos": n_rech,
                          "p_mediana": float(g[chequeo].median()), "pasa": n_rech <= max_rechazos})
    return pd.DataFrame(filas)
