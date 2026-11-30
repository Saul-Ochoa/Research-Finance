"""Shared fixtures. Since G-01 (v3.8) the library lives in src/; the tests import it from there
instead of executing the notebook's former lib cell."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def lib():
    """The library namespace as a dict, as the tests used it before G-01 (lib["walk_forward"], ...)."""
    import src.lib as L
    return vars(L)
