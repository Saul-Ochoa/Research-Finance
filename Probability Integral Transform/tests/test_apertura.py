"""Unit tests for the v3.4 additions in notebooks/modelo1.ipynb: bad-tick cleaning (D-017), the
overnight gap (M-03) and the opening layer f_d(m) = 1 + (A + C·x_d)·exp(-B(m-1)) (D-015, D-016).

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


def _barras(dias, seed=0, S=100.0):
    """390 barras/día (09:30–15:59 NY) con un paseo aleatorio pequeño."""
    rng = np.random.default_rng(seed)
    idx = pd.DatetimeIndex(np.concatenate([
        pd.date_range(f"{d} 09:30", f"{d} 15:59", freq="1min", tz="America/New_York") for d in dias]))
    c = S * np.exp(np.cumsum(rng.normal(0, 0.0005, len(idx))))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.0002, "low": np.minimum(o, c) * 0.9998,
                         "close": c, "volume": 1.0}, index=idx)


def test_limpiar_ticks_repara_print_aislado(lib):
    df = _barras(["2026-11-10"])
    t = 200
    ref = df["close"].iloc[t - 1]
    df.iloc[t, df.columns.get_loc("close")] = ref * 1.063        # +6.1 %, se revierte en 1 minuto
    df.iloc[t, df.columns.get_loc("high")] = ref * 1.063
    limpio, rep = lib["limpiar_ticks"](df, 5.0, 2)
    assert len(rep) == 1 and rep.loc[0, "revierte_en_min"] == 1
    assert limpio["close"].iloc[t] == pytest.approx(ref) and limpio["high"].iloc[t] < ref * 1.01
    assert lib["limpiar_ticks"](limpio, 5.0, 2)[1].empty          # idempotente
    otras = np.r_[0:t, t + 1:len(df)]
    pd.testing.assert_frame_equal(limpio.iloc[otras], df.iloc[otras])   # nada más cambia


def test_limpiar_ticks_no_toca_saltos_persistentes(lib):
    df = _barras(["2026-11-10"])
    df.iloc[200:, df.columns.get_loc("close")] *= 1.08              # salto real: no se revierte
    assert lib["limpiar_ticks"](df, 5.0, 2)[1].empty


def test_gap_overnight_y_sesiones_ausentes(lib):
    dias = ["2026-10-26", "2026-10-27", "2026-10-30", "2026-11-25", "2026-11-27"]   # faltan 28-29; 26-nov feriado
    df = _barras(dias)
    g = lib["gap_overnight"](df)
    assert np.isnan(g.iloc[0]) and np.isfinite(g.iloc[1])
    assert np.isnan(g.iloc[2])                    # 10-27 → 10-30 no es la sesión previa
    assert np.isfinite(g.iloc[4])                 # 11-25 → 11-27: Thanksgiving no cuenta
    o = df.groupby(df.index.date)["open"].first(); c = df.groupby(df.index.date)["close"].last()
    assert g.iloc[1] == pytest.approx(100 * np.log(o.iloc[1] / c.iloc[0]))


def test_ajustar_apertura_recupera_parametros(lib):
    rng = np.random.default_rng(3)
    n_dias, A, B, C = 40, 1.5, 0.25, 1.0
    x_d = np.log1p(np.abs(2.0 * rng.standard_t(3, n_dias)))
    m = np.tile(np.arange(1, 390), n_dias)
    x = np.repeat(x_d, 389)
    f = lib["factor_apertura"](m, x, {"A": A, "B": B, "C": C}, 30)
    z = f * rng.standard_normal(len(m))
    op = lib["ajustar_apertura"](np.abs(z), m, x, 30, 2, A_max=10.0, C_max=10.0)
    # |z| / mean|z|: la media global incluye la apertura → A, C salen algo sesgados hacia abajo
    assert op["n_def"] == 0 and op["n_dias_x"] == n_dias
    assert abs(op["A"] - A) < 0.5 and abs(op["B"] - B) < 0.1 and abs(op["C"] - C) < 0.5
    sin_x = lib["ajustar_apertura"](np.abs(z), m, None, 30, 2, A_max=10.0)
    assert sin_x["C"] == 0.0
    pocos = lib["ajustar_apertura"](np.abs(z[:389 * 4]), m[:389 * 4], x[:389 * 4], 30, 2, min_dias_x=5)
    assert pocos["C"] == 0.0 and pocos["n_dias_x"] == 4           # < 5 días con gap → C no se estima


def test_factor_apertura_default_y_fuera_de_ventana(lib):
    op_nan = {"A": np.nan, "B": np.nan, "C": np.nan}
    m = np.arange(0, 40)
    f = lib["factor_apertura"](m, 0.0, op_nan, 30)
    assert np.allclose(f[1:31], np.clip(lib["u_shape_default"](30), 1, 4)) and f[0] == 1 and np.all(f[31:] == 1)
    f2 = lib["factor_apertura"](m, 2.0, {"A": 1.0, "B": 0.5, "C": 0.5}, 30)
    assert f2[1] == pytest.approx(3.0) and np.all(f2[31:] == 1) and f2[0] == 1
