"""Unit tests for the v3.3 path simulator (`simular_trayectorias`) in notebooks/modelo1.ipynb.

The simulator re-implements arch's variance recursion so that it can (a) draw FHS innovations from
de-seasonalised residuals and (b) feed the U-shape-scaled shock back into the recursion. The test
pins it to arch: a simulated path appended to the data and filtered by arch with the same fixed
parameters must give back exactly the simulated σ_t and innovations.

Run from the project root:  python -m pytest tests -q
"""
import os
from pathlib import Path

import nbformat
import numpy as np
import pandas as pd
import pytest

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


CASOS = {
    "AR(1)-EGARCH-t": ({"mean": "AR", "dist": "t", "innov": "t"}, "EGARCH(1,1)",
                       [-0.003, -0.02, -0.065, 0.158, -0.018, 0.985, 6.0]),
    "AR(1)-GARCH-normal": ({"mean": "AR", "dist": "normal", "innov": "normal"}, "GARCH(1,1)",
                           [0.001, 0.03, 0.0004, 0.08, 0.90]),
}


@pytest.mark.parametrize("caso", list(CASOS))
def test_simulador_reproduce_filtro_arch(lib, caso):
    spec, nombre, params = CASOS[caso]
    rng = np.random.default_rng(7)
    T0, H, n = 600, 25, 4
    y = pd.Series(rng.standard_t(6, T0) * 0.1)            # historia arbitraria (en %)
    fx = lib["modelo_fijo"](y, nombre, params, spec)
    p = lib["desempaquetar"](params, nombre, spec)
    # estado al origen: σ²_{T0} del filtro (pronóstico 1-step desde T0-1) y último retorno
    fc = fx.forecast(horizon=1, reindex=False)
    sigma2_1 = float(fc.variance.values[-1, 0])
    f_h = np.linspace(2.5, 1.0, H)                         # U-shape ≠ 1: el shock crudo es f·e
    e = lib["innovaciones"](spec["innov"], (H, n), rng, p["nu"])
    r, sig = lib["simular_trayectorias"](nombre, p, sigma2_1, float(y.iloc[-1]), f_h, e)
    for j in range(n):
        yj = pd.Series(np.concatenate([y.to_numpy(), r[:, j]]))
        fj = lib["modelo_fijo"](yj, nombre, params, spec)
        cv = np.asarray(fj.conditional_volatility)[T0:]
        res = np.asarray(fj.resid)[T0:]
        assert np.allclose(cv, sig[:, j], rtol=1e-9, atol=1e-12)
        assert np.allclose(res, sig[:, j] * f_h * e[:, j], rtol=1e-9, atol=1e-12)


def test_innovaciones_estandarizadas(lib):
    rng = np.random.default_rng(11)
    e = lib["innovaciones"]("t", (400_000,), rng, nu=6.0)
    assert abs(e.mean()) < 0.01 and abs(e.var() - 1.0) < 0.03
    u = lib["cdf_innov"](e, "t", nu=6.0)                    # PIT con la CDF correcta → uniforme
    assert abs(np.mean(u < 0.025) - 0.025) < 0.002 and abs(np.mean(u > 0.975) - 0.025) < 0.002
