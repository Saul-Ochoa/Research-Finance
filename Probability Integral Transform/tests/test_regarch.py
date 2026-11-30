"""Unit tests for the M-04 full step in notebooks/modelo1.ipynb (D-028): the close-inclusive Parkinson
measure, the Realized EGARCH filter, MLE and simulator, the synthetic generator and the exact
multi-step log score.

Run from the project root:  python -m pytest tests -q
"""
import os
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd
import pytest
from scipy import stats

NOTEBOOK = Path(__file__).resolve().parents[1] / "notebooks" / "modelo1.ipynb"
TZ = "America/New_York"
PAR = np.array([-0.070, 0.128, -0.006, 0.987, 0.16, -0.81, 1.0, 0.99, 0.56, 0.49])   # D-028 gate DGP
NU = 8.4
APERTURA = dict(A=1.5, B=0.25, C=1.0, n_open=30)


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


def _calendario(dias, cortos=()):
    return pd.DatetimeIndex(np.concatenate([
        pd.date_range(f"{d.date()} 09:30", periods=210 if str(d.date()) in cortos else 390, freq="1min", tz=TZ)
        for d in dias]))


@pytest.fixture(scope="module")
def sint(lib):
    idx = _calendario(pd.bdate_range("2026-11-02", periods=16))
    return lib["generar_sintetico_reg"](idx, PAR, NU, APERTURA, 2.0, 3, seed=5)


def test_parkinson_cc_incluye_cierre_previo(lib):
    idx = pd.DatetimeIndex(["2026-11-24 15:58", "2026-11-24 15:59", "2026-11-25 09:30", "2026-11-25 09:31"]).tz_localize(TZ)
    df = pd.DataFrame({"open": [100.0, 102.0, 90.0, 90.0], "high": [100.5, 102.2, 90.4, 90.0],
                       "low": [99.9, 101.9, 89.8, 90.0], "close": [100.2, 102.0, 90.0, 90.0]}, index=idx)
    P = lib["parkinson_cc"](df).to_numpy()
    k = 4 * np.log(2)
    assert np.isclose(P[0], (100 * np.log(100.5 / 99.9)) ** 2 / k)           # first bar: H/L only
    assert np.isclose(P[1], (100 * np.log(102.2 / 100.2)) ** 2 / k)          # low extended to C_{t-1}
    assert np.isclose(P[2], (100 * np.log(90.4 / 89.8)) ** 2 / k)            # no overnight close
    assert np.isnan(P[3])                                                     # zero range (C_{t-1} = H = L)
    r = 100 * np.log(df["close"] / df["close"].shift())
    assert P[1] >= r.iloc[1] ** 2 / k                                         # range* ≥ |r|


def test_filtro_kappa_cero_es_arch(lib, sint):
    from arch import arch_model
    r = lib["retornos_sin_gaps"](sint["close"]).to_numpy()[:3000]
    res = arch_model(r, mean="Zero", vol="EGARCH", p=1, o=1, q=1, dist="t").fit(disp="off")
    fx = arch_model(r, mean="Zero", vol="EGARCH", p=1, o=1, q=1, dist="t").fix(res.params.to_numpy())
    par = np.r_[res.params.to_numpy()[:4], 0.0, PAR[5:]]
    h, _, _ = lib["filtro_regarch"](r, np.full(len(r), 1e-3), np.zeros(len(r)), par,
                                    lib["EGARCH"](1, 1, 1).backcast(r))
    assert np.max(np.abs(np.sqrt(h) - fx.conditional_volatility)) < 1e-9


def test_filtro_u_respeta_el_piso(lib, sint):
    """With `parkinson_cc` the filtered u_t never falls below the physical floor (range* ≥ |r|)."""
    r = lib["retornos_sin_gaps"](sint["close"])
    P = lib["parkinson_cc"](sint).reindex(r.index).to_numpy()
    g = lib["g_apertura_medida"](lib["minuto_del_dia"](r.index))
    h, u, med = lib["filtro_regarch"](r.to_numpy(), P, g, PAR, lib["EGARCH"](1, 1, 1).backcast(r.to_numpy()))
    piso = lib["piso_u"](np.log(h), r.to_numpy() / np.sqrt(h), g, PAR)
    assert med.all() and (u >= piso - 1e-9).all()
    assert 0.0 < np.mean(np.abs(u - piso) < 1e-8) < 0.10                     # the floor binds sometimes


def test_mle_recupera_kappa(lib, sint):
    r = lib["retornos_sin_gaps"](sint["close"]).iloc[:4000]
    P = lib["parkinson_cc"](sint).reindex(r.index).to_numpy()
    f = lib["ajustar_regarch"](r, P, lib["minuto_del_dia"](r.index), "t")
    q = dict(zip(f["nombres"], f["params"]))
    assert f["ok"] and q["alpha"] >= abs(q["gamma"]) - 1e-8 and 0 <= q["delta"] <= q["phi"] + 1e-8
    assert abs(q["kappa"] - PAR[4]) < 3 * f["se"]["kappa"] and f["se"]["kappa"] < 0.03
    assert f["loglik_r"] > f["loglik_arch"]                                  # the range helps the returns


def test_simulador_un_paso(lib):
    """simular_regarch against the recursion written out by hand for one step."""
    rng = np.random.default_rng(1)
    e, eps = rng.standard_normal((2, 5)), rng.standard_normal((2, 5))
    f_h, g_h = np.array([1.8, 1.0]), np.array([1.0, 0.0])
    r, sig = lib["simular_regarch"](PAR, np.log(0.01), f_h, g_h, e, eps)
    w, a, gm, b, k, xi, ph, dl, lam, su = PAR
    z = f_h[0] * e[0]
    lnh = np.log(0.01)
    piso = lnh + np.log(z ** 2) - np.log(4 * np.log(2)) - xi - ph * lnh - dl * np.log1p(z ** 2) - lam
    ln_h2 = w + b * lnh + a * (np.abs(z) - np.sqrt(2 / np.pi)) + gm * z + k * np.maximum(su * eps[0], piso)
    assert np.allclose(sig[0], 0.1) and np.allclose(r[0], 0.1 * z)
    assert np.allclose(sig[1], np.exp(ln_h2 / 2)) and np.allclose(r[1], sig[1] * e[1])


def test_log_score_mezcla(lib):
    nu = 7.0
    y = np.array([-0.3, 0.05, 0.2])
    loc, esc = np.zeros((3, 50)), np.full((3, 50), 0.1)
    assert np.allclose(lib["log_score_mezcla"](y, loc, esc, "t", nu), lib["log_score"](y, 0.0, 0.1, "t", nu))
    rng = np.random.default_rng(2)
    grid = np.linspace(-4, 4, 40001)
    loc, esc = rng.normal(0, 0.3, (1, 200)), rng.uniform(0.05, 0.3, (1, 200))
    dens = np.exp(lib["log_score_mezcla"](grid, np.repeat(loc, len(grid), 0), np.repeat(esc, len(grid), 0), "t", nu))
    assert abs(np.trapezoid(dens, grid) - 1) < 1e-4
    assert np.isnan(lib["log_score_mezcla"](y, loc[:, :3].repeat(3, 0), esc[:, :3].repeat(3, 0), "fhs")).all()


def test_cierre_temprano(lib):
    """The generators accept an early-close day and walk_forward drops the origins after the close."""
    idx = _calendario(pd.bdate_range("2026-11-16", periods=4), cortos=("2026-11-19",))
    dfs = lib["generar_sintetico_reg"](idx, PAR, NU, APERTURA, seed=3)
    dfp = lib["generar_sintetico"](idx, np.array([-0.065, 0.158, -0.018, 0.985, 6.0]), mean="Zero", dist="t",
                                   seed=3, apertura=APERTURA, gap_df=3, sigma_overnight_pct=2.0)
    assert len(dfs) == len(dfp) == 3 * 390 + 210
    a, b, lg = lib["walk_forward"](dfp, {"mean": "Zero", "dist": "t", "innov": "t"}, 2, 30, "60min", 200, 5,
                                   n_open=30, seed=3, u_metodo="resid", u_ventana="expanding", x_open="gap",
                                   A_max=10.0, C_max=10.0, min_dias_x=5)
    corto = a[a["dia"] == pd.Timestamp("2026-11-19").date()]
    assert (lg["estado"] == "ok").all() and corto["m"].max() <= 209 and corto["o"].max() == 120
    assert len(b[b["dia"] == pd.Timestamp("2026-11-19").date()]) == 209
    assert np.isfinite(a["ls_cum"]).all()


def test_kappa_fijo_cero_es_el_egarch_sin_rango(lib, sint):
    """t-R0 (D-034): κ = 0 and the variance estimated from the returns alone. Here the α ≥ |γ|
    constraint does not bind, so the fit equals arch's EGARCH-t; the free t-REG fit nests it."""
    r = lib["retornos_sin_gaps"](sint["close"]).iloc[:4000]
    P = lib["parkinson_cc"](sint).reindex(r.index).to_numpy()
    m = lib["minuto_del_dia"](r.index)
    f0 = lib["ajustar_regarch"](r, P, m, "t", sin_rango=True)
    f1 = lib["ajustar_regarch"](r, P, m, "t")
    q0 = dict(zip(f0["nombres"], f0["params"]))
    assert f0["ok"] and q0["kappa"] == 0.0 and np.isnan(f0["se"]["kappa"]) and np.isfinite(f0["se"]["beta"])
    assert np.isnan(f0["se"]["phi"]) and 0 <= q0["delta"] <= q0["phi"]
    assert abs(f0["loglik_r"] - f0["loglik_arch"]) < 0.05
    assert f1["loglik"] >= f0["loglik"] - 1e-6
    with pytest.raises(ValueError):
        lib["walk_forward"](sint, {"mean": "Zero", "dist": "t", "innov": "t"}, sin_rango=True)
