"""Unit tests for the M-04 base in notebooks/modelo1.ipynb (D-023): the Parkinson measure, the
own EGARCH-X filter and MLE, the log score and the Diebold-Mariano test.

Run from the project root:  python -m pytest tests -q
"""
import os
import warnings
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd
import pytest
from scipy import stats

NOTEBOOK = Path(__file__).resolve().parents[1] / "notebooks" / "modelo1.ipynb"


@pytest.fixture(scope="module")
def lib():
    alt = os.environ.get("PIT_LIB_FILE")          # desarrollo: ejecutar un .py en lugar del notebook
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
def serie_arch(lib):
    """3,000 returns from arch's own EGARCH(1,1,1)-t simulator, with fake bar ranges."""
    from arch.univariate import EGARCH, StudentsT, ZeroMean
    mod = ZeroMean(volatility=EGARCH(1, 1, 1), distribution=StudentsT(seed=np.random.RandomState(3)))
    sim = mod.simulate(np.array([-0.065, 0.158, -0.018, 0.985, 6.0]), 3000, burn=500)
    r = sim["data"].to_numpy()
    rng = np.random.default_rng(4)
    P = (np.abs(r) + rng.exponential(0.05, len(r))) ** 2 / lib["CUATRO_LN2"]
    return r, P


def test_parkinson(lib):
    df = pd.DataFrame({"high": [101.0, 100.0, 100.5], "low": [100.0, 100.0, 99.5]})
    P = lib["parkinson"](df).to_numpy()
    assert np.isclose(P[0], (100 * np.log(1.01)) ** 2 / (4 * np.log(2)))
    assert np.isnan(P[1])                                       # zero range → NaN
    assert P[2] > P[0]


def test_filtro_delta_cero_es_arch(lib, serie_arch):
    """With δ = 0 the own filter reproduces arch's EGARCH σ_t to 1e-9 (D-023)."""
    from arch import arch_model
    r, P = serie_arch
    res = arch_model(r, mean="Zero", vol="EGARCH", p=1, o=1, q=1, dist="t").fit(disp="off")
    fx = arch_model(r, mean="Zero", vol="EGARCH", p=1, o=1, q=1, dist="t").fix(res.params.to_numpy())
    s2 = lib["filtro_egarch_x"](r, P, np.r_[res.params.to_numpy()[:4], 0.0],
                                lib["EGARCH"](1, 1, 1).backcast(r))
    assert np.max(np.abs(np.sqrt(s2) - fx.conditional_volatility)) < 1e-9
    ll = lib["loglik_obs"](r, s2, "t", res.params.iloc[-1]).sum()
    assert abs(ll - res.loglikelihood) < 1e-6


def test_filtro_rango_cero_es_neutro(lib, serie_arch):
    """x_t = 0 when P_t is NaN: a NaN range gives the same σ as a range equal to σ²_t."""
    r, P = serie_arch
    vol = np.array([-0.05, 0.1, -0.02, 0.97, 0.15])
    bc = lib["EGARCH"](1, 1, 1).backcast(r)
    s2 = lib["filtro_egarch_x"](r, P, vol, bc)
    P2 = P.copy()
    P2[100] = np.nan
    s2b = lib["filtro_egarch_x"](r, P2, vol, bc)
    P3 = P.copy()
    P3[100] = s2b[100]                                         # ln(P/σ²) = 0
    s2c = lib["filtro_egarch_x"](r, P3, vol, bc)
    assert np.allclose(s2b, s2c) and not np.allclose(s2b[101:], s2[101:])


def test_mle_delta_cero_iguala_a_arch(lib, serie_arch):
    r, P = serie_arch
    from arch import arch_model
    res = arch_model(r, mean="Zero", vol="EGARCH", p=1, o=1, q=1, dist="t").fit(disp="off")
    assert res.params["alpha[1]"] >= abs(res.params["gamma[1]"])   # the constraint does not bind
    f0 = lib["ajustar_egarch_x"](r, P, "t", usa_x=False)
    assert f0["params"][4] == 0.0 and f0["loglik"] >= res.loglikelihood - 1e-3


def test_mle_recupera_delta(lib):
    """Long series from the δ DGP (`generar_sintetico_x`): the MLE recovers δ and respects the
    constraints α ≥ |γ|, δ ≥ 0, |β − δ| < 1."""
    idx = pd.DatetimeIndex(np.concatenate([
        pd.date_range(f"{d.date()} 09:30", periods=390, freq="1min", tz="America/New_York")
        for d in pd.bdate_range("2026-11-02", periods=10)]))
    vol = np.array([-0.028, 0.02, -0.01, 0.983, 0.13])
    df = lib["generar_sintetico_x"](idx, vol, 10.0, dict(A=0.0, B=0.25, C=0.0, n_open=30), seed=7)
    r = lib["retornos_sin_gaps"](df["close"])
    P = lib["parkinson"](df).reindex(r.index)
    f = lib["ajustar_egarch_x"](r, P, "t", usa_x=True)
    om, a, g, b, d, nu = f["params"]
    assert a >= abs(g) - 1e-8 and 0 <= d <= 1.5 and abs(b - d) < 1
    assert abs(d - 0.13) < 3 * f["se"]["delta"] and f["se"]["delta"] < 0.06
    f0 = lib["ajustar_egarch_x"](r, P, "t", usa_x=False)
    assert 2 * (f["loglik"] - f0["loglik"]) > 3.84             # LR test detects δ ≠ 0


def test_walk_forward_vol_x_solo_1step(lib):
    with pytest.raises(ValueError):
        lib["walk_forward"](pd.DataFrame(), {"mean": "Zero", "dist": "t", "innov": "t"},
                            motor="propio", vol_x="parkinson", solo_1step=False)
    with pytest.raises(ValueError):
        lib["walk_forward"](pd.DataFrame(), {"mean": "Zero", "dist": "t", "innov": "t"},
                            motor="arch", vol_x="parkinson", solo_1step=True)


def test_log_score(lib):
    r = np.array([-0.3, 0.0, 0.12])
    sig, nu = np.array([0.1, 0.2, 0.05]), 7.0
    k = np.sqrt(nu / (nu - 2))
    esperado = stats.t.logpdf(r / sig * k, nu) + np.log(k / sig)
    assert np.allclose(lib["log_score"](r, 0.0, sig, "t", nu), esperado)
    grid = np.linspace(-3, 3, 200001)                          # integra a 1
    dens = np.exp(lib["log_score"](grid, 0.0, 0.2, "t", nu))
    assert abs(np.trapezoid(dens, grid) - 1) < 1e-4
    assert np.allclose(lib["log_score"](r, 0.0, sig, "normal"), stats.norm.logpdf(r, 0, sig))
    assert np.isnan(lib["log_score"](r, 0.0, sig, "fhs")).all()


def test_diebold_mariano(lib):
    rng = np.random.default_rng(0)
    nulo = [lib["diebold_mariano"](rng.normal(0, 1, 22))["p"] for _ in range(2000)]
    assert 0.03 < np.mean(np.array(nulo) < 0.05) < 0.08       # size ≈ 5 % with n = 22
    alt = lib["diebold_mariano"](rng.normal(1.0, 1, 22))
    assert alt["p"] < 0.01 and alt["DM"] > 0 and alt["lag"] == 2
