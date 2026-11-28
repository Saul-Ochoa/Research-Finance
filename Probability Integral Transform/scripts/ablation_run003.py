"""RUN-003 ablation: separates the effect of the AR(1) mean, the U-shape estimator and the v3.3
simulator from the effect of fat tails (F-011).

Uses the library cell (tag `lib`) of notebooks/archive/modelo1_v3.3.ipynb (the RUN-003 notebook), so
the code is exactly the one that produced RUN-003.
Same data, seed, N_SIM and walk-forward settings as the notebook's section 6.

Run from the project root:  python scripts/ablation_run003.py
Output: results/RUN-003/ablation.csv (+ ablation_<config>_1step.csv / _close.csv)
"""
import os
import time
import warnings
from pathlib import Path
from urllib.parse import quote_plus

import nbformat
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "RUN-003"

nb = nbformat.read(ROOT / "notebooks" / "archive" / "modelo1_v3.3.ipynb", as_version=4)
lib = {}
exec(compile([c.source for c in nb.cells if "lib" in c.metadata.get("tags", [])][0], "lib", "exec"), lib)

load_dotenv(ROOT / ".env")
url = (f"postgresql+psycopg2://{os.getenv('DB_USER')}:{quote_plus(os.getenv('DB_PASS', ''))}"
       f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}")
with create_engine(url).connect() as conn:
    df = pd.read_sql(text("""SELECT bar_time_utc, open, high, low, close FROM public.stock_bars_1m
                             WHERE symbol = 'NVDA' AND market_session = 'REGULAR' ORDER BY bar_time_utc"""), conn)
df["bar_time_utc"] = pd.to_datetime(df["bar_time_utc"], utc=True)
df = df.set_index("bar_time_utc").sort_index()
df.index = df.index.tz_convert("America/New_York")
df = df.between_time("09:30", "15:59").dropna(subset=["close"])

CONFIGS = {   # nombre: (spec, u_metodo)
    "Zero-Normal-libre": ({"mean": "Zero", "dist": "normal", "innov": "normal"}, "libre"),
    "Zero-Normal-resid": ({"mean": "Zero", "dist": "normal", "innov": "normal"}, "resid"),
    "Zero-t-resid":      ({"mean": "Zero", "dist": "t", "innov": "t"}, "resid"),
}
filas = {}
for nombre, (spec, um) in CONFIGS.items():
    t0 = time.time()
    a, b, lg = lib["walk_forward"](df, spec, 2, 30, "15min", 10_000, 20, u_metodo=um, n_open=30, seed=42)
    r1 = lib["resumen_1step"](b, "u").set_index("segmento")
    rc = lib["resumen_por_horizonte"](a, "u_close")
    r1.to_csv(OUT / f"ablation_{nombre}_1step.csv"); rc.to_csv(OUT / f"ablation_{nombre}_close.csv", index=False)
    f = {}
    for seg, tag in zip(r1.index, ("1s", "1s_open", "1s_rest")):
        f.update({f"{tag}_hit": r1.loc[seg, "hit_rate"], f"{tag}_lo": r1.loc[seg, "hit_lo"],
                  f"{tag}_hi": r1.loc[seg, "hit_hi"], f"{tag}_ks_D": r1.loc[seg, "ks_D"],
                  f"{tag}_ks_p": r1.loc[seg, "ks_p"], f"{tag}_kupiec_p": r1.loc[seg, "kupiec_p"]})
    f.update({"close_hit_medio": rc["hit_rate"].mean(), "close_lo_medio": rc["hit_lo"].mean(),
              "close_hi_medio": rc["hit_hi"].mean(), "close_ks_D_medio": rc["ks_D"].mean(),
              "close_kupiec_holm_rech": int((rc["kupiec_p_holm"] < 0.05).sum()),
              "close_ks_holm_rech": int((rc["ks_p_holm"] < 0.05).sum()),
              "close_pit_medio": a["u_close"].mean()})
    filas[nombre] = f
    print(f"{nombre}: {len(a)} / {len(b)} obs, {time.time() - t0:.0f}s")
tab = pd.DataFrame(filas)
tab.to_csv(OUT / "ablation.csv")
print(tab.round(4).to_string())
