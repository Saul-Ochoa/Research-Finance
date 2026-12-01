"""D-039: the multi-seed stop rule of the gate."""
import pandas as pd
from scipy.stats import binom

from src.gate import CHEQUEOS_D039, MAX_RECHAZOS_D039, SEMILLAS_D039, regla_multisemilla


def test_constantes_pre_registradas():
    assert SEMILLAS_D039 == tuple(range(2001, 2011)) and MAX_RECHAZOS_D039 == 2
    assert binom.sf(MAX_RECHAZOS_D039, len(SEMILLAS_D039), 0.05) < 0.012        # false stop per check at nominal size


def test_regla_cuenta_rechazos_por_variante_y_chequeo():
    ap, todas = CHEQUEOS_D039
    filas = [{"semilla": s, "variante": "t", ap: 0.01 if s < 2003 else 0.5, todas: 0.01 if s < 2004 else 0.5}
             for s in SEMILLAS_D039]
    filas += [{"semilla": s, "variante": "FHS", ap: 0.049, todas: 0.05} for s in SEMILLAS_D039]
    r = regla_multisemilla(pd.DataFrame(filas)).set_index(["variante", "chequeo"])
    assert r.loc[("t", ap), "rechazos"] == 2 and r.loc[("t", ap), "pasa"]                 # 2 of 10: passes
    assert r.loc[("t", todas), "rechazos"] == 3 and not r.loc[("t", todas), "pasa"]       # 3 of 10: stops
    assert r.loc[("FHS", ap), "rechazos"] == 10 and not r.loc[("FHS", ap), "pasa"]
    assert r.loc[("FHS", todas), "rechazos"] == 0                                        # p = 0.05 is not < 0.05
