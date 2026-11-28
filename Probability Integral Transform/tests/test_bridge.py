"""Unit tests for the Brownian-bridge OHLC simulator in notebooks/modelo1.ipynb.

The functions live in the notebook cell tagged ``lib`` (the refactor to ``src/`` is G-01, out
of scope for Phase 0). This module executes that cell, which has no data access, and tests
``simular_ohlc``.

Run from the project root:  python -m pytest tests -q
"""
from pathlib import Path

import nbformat
import numpy as np
import pytest

NOTEBOOK = Path(__file__).resolve().parents[1] / "notebooks" / "modelo1.ipynb"


@pytest.fixture(scope="module")
def lib():
    nb = nbformat.read(NOTEBOOK, as_version=4)
    src = [c.source for c in nb.cells
           if c.cell_type == "code" and "lib" in c.metadata.get("tags", [])]
    assert len(src) == 1, "expected exactly one code cell tagged 'lib'"
    ns: dict = {}
    exec(compile(src[0], f"{NOTEBOOK.name}[lib]", "exec"), ns)
    return ns


@pytest.fixture(scope="module")
def simulated(lib):
    rng = np.random.default_rng(123)
    H, n, n_sub = 30, 2_000, 20
    retornos_min = rng.normal(0.0, 0.003, size=(H, n))
    vol = np.linspace(0.006, 0.002, H)
    out = lib["simular_ohlc"](142.75, retornos_min, vol, n_sub, rng)
    return retornos_min, out


def test_bridge_endpoints(simulated):
    retornos_min, out = simulated
    intra = out["intra"]
    assert np.allclose(intra[:, :, -1] / intra[:, :, 0], np.exp(retornos_min))
    # chaining: the open of minute t is the close of minute t-1
    assert np.allclose(intra[1:, :, 0], intra[:-1, :, -1])


def test_ohlc_consistency(simulated):
    _, out = simulated
    o, h, l, c = out["open"], out["high"], out["low"], out["close"]
    assert np.all(h >= np.maximum(o, c))
    assert np.all(l <= np.minimum(o, c))
    assert np.all(h >= l)
