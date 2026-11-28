"""Post-hoc sensitivity of the M-04 result of RUN-005 (F-015). NOT part of the D-023 decision rule.

Recomputes the 1-step walk-forward of `t` (production) and `t-PK` with the notebook's lib cell on
the RUN-005 data, checks that the D-023 statistic is reproduced, and reports how much the result
depends on single days (leave-one-day-out) and on the two largest days.

RUN-005 used the database before the 2026-10-28/29 back-fill (D-026). The script therefore takes
the bars up to 2026-11-25 and drops those two sessions, which gives exactly the RUN-005 sample.

Run from the project root:  python scripts/m04_sensibilidad_run005.py
Output: results/RUN-005/m04_ls_por_dia.csv, m04_sensibilidad.csv
"""
import os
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
OUT = ROOT / "results" / "RUN-005"
nb = nbformat.read(ROOT / "notebooks" / "modelo1.ipynb", as_version=4)
lib = {}
exec(compile([c.source for c in nb.cells if "lib" in c.metadata.get("tags", [])][0], "lib", "exec"), lib)

load_dotenv(ROOT / ".env")
url = (f"postgresql+psycopg2://{os.getenv('DB_USER')}:{quote_plus(os.getenv('DB_PASS', ''))}"
       f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}")
with create_engine(url).connect() as conn:
    df = pd.read_sql(text("""SELECT bar_time_utc, open, high, low, close, volume FROM public.stock_bars_1m
                             WHERE symbol = 'NVDA' AND market_session = 'REGULAR' ORDER BY bar_time_utc"""), conn)
df["bar_time_utc"] = pd.to_datetime(df["bar_time_utc"], utc=True)
df = df.set_index("bar_time_utc").sort_index()
df.index = df.index.tz_convert("America/New_York")
df = df.between_time("09:30", "15:59").dropna(subset=["close"])
fechas = pd.Series(df.index.date, index=df.index).astype(str)
df = df[(fechas <= "2026-11-25") & ~fechas.isin(["2026-10-28", "2026-10-29"])]
df, _ = lib["limpiar_ticks"](df, 5.0, 2)
assert len(df) == 9360

SPEC_T = {"mean": "Zero", "dist": "t", "innov": "t"}
CAPA = dict(u_metodo="resid", u_ventana="expanding", x_open="gap", A_max=10.0, C_max=10.0, min_dias_x=5)
kw = dict(n_train_dias=2, horizonte=30, origin_freq="15min", n_sim=10, n_sub=2, n_open=30, seed=42,
          solo_1step=True, **CAPA)
_, b_t, _ = lib["walk_forward"](df, SPEC_T, **kw)
_, b_pk, _ = lib["walk_forward"](df, SPEC_T, motor="propio", vol_x="parkinson", **kw)
m = b_pk[["ts", "dia", "m", "ls"]].merge(b_t[["ts", "ls"]], on="ts", suffixes=("_pk", "_t"))
d = (m["ls_pk"] - m["ls_t"]).groupby(m["dia"]).mean()
d_open = (m["ls_pk"] - m["ls_t"])[m["m"] <= 30].groupby(m.loc[m["m"] <= 30, "dia"]).mean()
pd.DataFrame({"todas": d, "apertura": d_open}).to_csv(OUT / "m04_ls_por_dia.csv")

base = lib["diebold_mariano"](d)
print(f"D-023 statistic reproduced: mean {base['media']:+.5f}, DM {base['DM']:.3f}, p {base['p']:.4f}")
filas = [{"caso": "todos los días (D-023)", **base}]
loo = [lib["diebold_mariano"](d.drop(k)) for k in d.index]
peor = int(np.argmax([r["p"] for r in loo]))
filas.append({"caso": f"sin {d.index[peor]} (peor leave-one-out)", **loo[peor]})
top2 = d.nlargest(2).index
filas.append({"caso": f"sin los 2 días mayores ({', '.join(map(str, top2))})", **lib["diebold_mariano"](d.drop(top2))})
filas.append({"caso": "signo: días a favor de t-PK", "n": len(d), "media": float((d > 0).mean()),
              "DM": np.nan, "p": float(__import__("scipy").stats.binomtest(int((d > 0).sum()), len(d)).pvalue),
              "lag": np.nan})
tab = pd.DataFrame(filas)
tab.to_csv(OUT / "m04_sensibilidad.csv", index=False)
print(tab.round(5).to_string(index=False))
print(f"leave-one-out p range: {min(r['p'] for r in loo):.4f} – {max(r['p'] for r in loo):.4f}; "
      f"p < 0.05 in {sum(r['p'] < 0.05 for r in loo)}/{len(loo)}")
