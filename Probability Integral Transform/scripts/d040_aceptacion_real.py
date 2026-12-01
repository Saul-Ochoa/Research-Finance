"""D-040 acceptance on real data: for every test day of RUN-006, the production tool at the 09:30 origin gets the
same model, parameters and opening layer (A, B) as the `t-sinGap` walk-forward of RUN-006, and the first-step
factor f1. Output: results/D040-produccion/aceptacion_run006.csv.

    python scripts/d040_aceptacion_real.py
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data import cargar_barras  # noqa: E402
from src.models import nombres_params  # noqa: E402
from src.production import SPEC_PRODUCCION, pronosticar  # noqa: E402

log = pd.read_csv(ROOT / "results" / "RUN-006" / "t-sinGap_wf_log.csv", parse_dates=["dia"])
df_raw = cargar_barras("NVDA", hasta="2026-11-27")
filas = []
for r in log.itertuples(index=False):
    d = r.dia.date()
    pr = pronosticar(df_raw=df_raw[df_raw.index.date <= d], fecha=d, hora="09:30", n_sim=10)
    nombres = nombres_params(r.modelo, SPEC_PRODUCCION)
    ref = np.array([getattr(r, k) for k in nombres], float)
    filas.append({"dia": d, "modelo_run006": r.modelo, "modelo_prod": pr["modelo"],
                  "max_dif_rel_params": float(np.max(np.abs(np.array(list(pr["params"].values())) - ref) / np.abs(ref))),
                  "dif_rel_A": abs(pr["A"] - r.A) / abs(r.A), "dif_rel_B": abs(pr["B"] - r.B) / abs(r.B),
                  "dif_rel_f1": abs(pr["f_h"][0] - r.f1) / r.f1})
t = pd.DataFrame(filas)
out = ROOT / "results" / "D040-produccion"
out.mkdir(parents=True, exist_ok=True)
t.to_csv(out / "aceptacion_run006.csv", index=False)
pd.set_option("display.width", 200)
print(t.to_string(index=False, float_format=lambda v: f"{v:.1e}"))
print(f"\nmodelo igual en {int((t.modelo_run006 == t.modelo_prod).sum())}/{len(t)} días; "
      f"máx. dif. relativa: parámetros {t.max_dif_rel_params.max():.1e}, A {t.dif_rel_A.max():.1e}, "
      f"B {t.dif_rel_B.max():.1e}, f1 {t.dif_rel_f1.max():.1e}")
