"""Reduced synthetic gate (G-04, D-024): the full pipeline on data simulated from the model it
assumes must give uniform PITs. No database access, about a minute.

The notebook's section 4 runs the full gate (real calendar, 10,000 paths) on every run and stops the
pipeline if it fails. This file runs a smaller version so a change to the lib cell can be checked
without the data: 10 synthetic sessions, 1,000 paths, origins every 60 minutes, and thresholds at
1 % instead of 5 % so that a change in the random-number stream alone does not flip the result.

Run from the project root:  python -m pytest tests -q
"""
import os
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd
import pytest

NOTEBOOK = Path(__file__).resolve().parents[1] / "notebooks" / "modelo1.ipynb"
SPEC_T = {"mean": "Zero", "dist": "t", "innov": "t"}
CAPA = dict(u_metodo="resid", u_ventana="expanding", x_open="gap", A_max=10.0, C_max=10.0, min_dias_x=5)
APERTURA = dict(A=1.5, B=0.25, C=1.0, n_open=30)
P_MIN = 0.01


@pytest.fixture(scope="module")
def lib():
    alt = os.environ.get("PIT_LIB_FILE")
    if alt:
        src = [Path(alt).read_text(encoding="utf-8")]
    else:
        nb = nbformat.read(NOTEBOOK, as_version=4)
        src = [c.source for c in nb.cells
               if c.cell_type == "code" and "lib" in c.metadata.get("tags", [])]
    assert len(src) == 1, "expected exactly one code cell tagged 'lib'"
    ns: dict = {}
    exec(compile(src[0], f"{NOTEBOOK.name}[lib]", "exec"), ns)
    return ns


@pytest.fixture(scope="module")
def calendario():
    return pd.DatetimeIndex(np.concatenate([
        pd.date_range(f"{d.date()} 09:30", periods=390, freq="1min", tz="America/New_York")
        for d in pd.bdate_range("2026-11-02", periods=10)]))


def test_gate_produccion_t(lib, calendario):
    """Production spec (zero-mean EGARCH-t, expanding opening layer with the gap): 1-step and
    cumulative close/high/low PITs are uniform on data from the same model."""
    df = lib["generar_sintetico"](calendario, np.array([-0.065, 0.158, -0.018, 0.985, 6.0]), mean="Zero",
                                  dist="t", n_sub=20, seed=11, sigma_overnight_pct=2.0, gap_df=3,
                                  apertura=APERTURA)
    a, b, lg = lib["walk_forward"](df, SPEC_T, 2, 30, "60min", 1000, 20, n_open=30, seed=11, **CAPA)
    assert (lg["estado"] == "ok").all() and len(b) == 8 * 389
    rb = lib["resumen_1step"](b, "u", 0.95, 0.2, 30)
    assert rb.loc[0, "ks_p"] > P_MIN and rb.loc[0, "kupiec_p"] > P_MIN
    for col in ("u_close", "u_high", "u_low"):
        assert lib["resumen_por_horizonte"](a, col, 0.95, 0.2)["ks_p_holm"].min() > P_MIN, col
    assert np.isfinite(b["ls"]).all()


def test_gate_m04_parkinson(lib, calendario):
    """M-04 (D-023): on the δ DGP the EGARCH-X fit gives uniform 1-step PITs and recovers δ; the
    log score beats the production model, which ignores the range."""
    vol = np.array([-0.028, 0.02, -0.01, 0.983, 0.13])
    df = lib["generar_sintetico_x"](calendario, vol, 10.0, APERTURA, 2.0, 3, 20, seed=12)
    _, b, lg = lib["walk_forward"](df, SPEC_T, 2, 30, "60min", 1000, 20, n_open=30, seed=12,
                                   motor="propio", vol_x="parkinson", solo_1step=True, **CAPA)
    rb = lib["resumen_1step"](b, "u", 0.95, 0.2, 30)
    assert rb.loc[0, "ks_p"] > P_MIN and rb.loc[0, "kupiec_p"] > P_MIN
    assert 0.05 < lg["delta"].median() < 0.30
    assert ((lg["alpha"] >= lg["gamma"].abs() - 1e-8) & (lg["delta"] >= 0)).all()
    _, bt, _ = lib["walk_forward"](df, SPEC_T, 2, 30, "60min", 1000, 20, n_open=30, seed=12,
                                   solo_1step=True, **CAPA)
    m = b[["ts", "dia", "ls"]].merge(bt[["ts", "ls"]], on="ts", suffixes=("_pk", "_t"))
    assert (m["ls_pk"] - m["ls_t"]).groupby(m["dia"]).mean().mean() > 0


def test_gate_m04_realized_egarch(lib, calendario):
    """M-04 full (D-028): on the Realized EGARCH DGP the t-REG fit gives uniform 1-step and cumulative
    close PITs, recovers κ, and its multi-step log score at h = 1 is the 1-step log score."""
    par = np.array([-0.070, 0.128, -0.006, 0.987, 0.16, -0.81, 1.0, 0.99, 0.56, 0.49])
    df = lib["generar_sintetico_reg"](calendario, par, 8.4, APERTURA, 2.0, 3, seed=13)
    a, b, lg = lib["walk_forward"](df, SPEC_T, 2, 30, "60min", 1000, 20, n_open=30, seed=13,
                                   motor="regarch", **CAPA)
    assert (lg["estado"] == "ok").all() and lg["opt_ok"].all()
    rb = lib["resumen_1step"](b, "u", 0.95, 0.2, 30)
    assert rb.loc[0, "ks_p"] > P_MIN and rb.loc[0, "kupiec_p"] > P_MIN
    assert lib["resumen_por_horizonte"](a, "u_close", 0.95, 0.2)["ks_p_holm"].min() > P_MIN
    assert 0.08 < lg["kappa"].median() < 0.32
    uno = a[a["h"] == 1].assign(ts=lambda x: x["origen"] + pd.Timedelta("1min")).merge(b[["ts", "ls"]], on="ts")
    assert len(uno) == (a["h"] == 1).sum() and np.allclose(uno["ls_cum"], uno["ls"], atol=1e-10)
