"""Bars: minute of day, returns without gaps, isolated-print repair (D-017), overnight gap and opening
covariate (M-03), Parkinson ranges (M-04), and the PostgreSQL loader.

Moved verbatim from the notebook's lib cell in G-01 (v3.8); see docs/decisions.md D-038."""
import os
from pathlib import Path
from urllib.parse import quote_plus

import numpy as np
import pandas as pd

from .data_quality import volumen_extremo


MIN_APERTURA = 9 * 60 + 30          # 09:30 NY en minutos desde medianoche


# Feriados NYSE 2026-2027 (para decidir si dos sesiones son consecutivas al medir el gap overnight).
# Misma tabla que src/data_quality.py (G-07), verificada contra exchange_calendars XNYS en los tests.
FERIADOS_NYSE = np.array(["2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25",
                          "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
                          "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
                          "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"],
                         dtype="datetime64[D]")


def minuto_del_dia(idx):
    """09:30 → 0, 09:31 → 1, …, 15:59 → 389."""
    idx = pd.DatetimeIndex(idx)
    return np.asarray(idx.hour * 60 + idx.minute - MIN_APERTURA, dtype=int)


def retornos_sin_gaps(serie, max_gap_min=5):
    """Retornos log ×100 eliminando saltos > max_gap_min (overnight)."""
    r = np.log(serie / serie.shift(1))
    gaps = serie.index.to_series().diff().dt.total_seconds() / 60
    return r[(gaps <= max_gap_min).to_numpy()].dropna() * 100


# ---------------------------------------------------------------- limpieza (v3.4, D-017)
def limpiar_ticks(df, umbral_pct=5.0, ventana=2, tol=0.25):
    """Prints aislados: |r_t| > umbral_pct (log-retorno % del close, dentro del día) que se revierte
    en ≤ `ventana` minutos, es decir |ln(C_{t+k} / C_{t-1})| < tol·|r_t| para algún k = 1..ventana.
    Las barras t..t+k-1 se reparan con ffill del precio anterior: ref = C_{t-1}; cualquier O/H/L/C
    de esas barras que se aleje de ref más de umbral_pct/2 pasa a ref, y H/L se recalculan como
    max/min de O, H, L, C. Devuelve (df_limpio, reporte DataFrame)."""
    df = df.copy()
    cols = ["open", "high", "low", "close"]
    c = df["close"].to_numpy(float)
    ts = df.index
    mismo_dia = np.r_[False, (ts[1:] - ts[:-1]) <= pd.Timedelta(minutes=5)]
    filas = []
    t = 1
    while t < len(df):
        if not mismo_dia[t]:
            t += 1
            continue
        r_t = 100 * np.log(c[t] / c[t - 1])
        k_rev = None
        if abs(r_t) > umbral_pct:
            for k in range(1, ventana + 1):
                if t + k < len(df) and mismo_dia[t + 1:t + k + 1].all() \
                        and abs(100 * np.log(c[t + k] / c[t - 1])) < tol * abs(r_t):
                    k_rev = k
                    break
        if k_rev is None:
            t += 1
            continue
        ref = c[t - 1]
        for j in range(t, t + k_rev):
            antes = df.iloc[j][cols].to_numpy(float)
            v = antes.copy()
            v[np.abs(100 * np.log(v / ref)) > umbral_pct / 2] = ref
            v[1], v[2] = v.max(), v.min()
            df.iloc[j, [df.columns.get_loc(cc) for cc in cols]] = v
            c[j] = v[3]
            filas.append({"ts": ts[j], "r_pct": r_t, "revierte_en_min": k_rev, "ref": ref,
                          **{f"{cc}_antes": a for cc, a in zip(cols, antes)},
                          **{f"{cc}_despues": b for cc, b in zip(cols, v)}})
        t += k_rev
    return df, pd.DataFrame(filas)


# ---------------------------------------------------------------- información de apertura (M-03)
def gap_overnight(df_reg):
    """g_d = 100·ln(O_{09:30, d} / C_{15:59, d-1}) en %, uno por día. NaN en el primer día y cuando
    la sesión anterior en los datos no es la sesión hábil previa (faltan sesiones en la base)."""
    g_ = df_reg.groupby(df_reg.index.date)
    o, c = g_["open"].first(), g_["close"].last()
    dias = np.array([np.datetime64(d, "D") for d in o.index])
    g = 100 * np.log(o / c.shift(1))
    consecutivo = np.r_[False, np.busday_count(dias[:-1], dias[1:], holidays=FERIADOS_NYSE) == 1]
    g[~consecutivo] = np.nan
    return g


def covariable_apertura(df_reg, tipo):
    """Covariable del día para la capa de apertura, conocida a las 09:30 (origen del pronóstico).
    'gap'   → x_d = ln(1 + |g_d|), g_d = gap overnight en % (principal, M-03)
    'rango' → x_d = ln(1 + 100·ln(H/L) de la barra 09:30)  (solo sensibilidad)
    None    → sin covariable. Devuelve Series indexada por fecha (o None)."""
    if tipo is None:
        return None
    if tipo == "gap":
        return np.log1p(gap_overnight(df_reg).abs())
    if tipo == "rango":
        b = df_reg[minuto_del_dia(df_reg.index) == 0]
        return pd.Series(np.log1p(100 * np.log(b["high"] / b["low"])).to_numpy(), index=b.index.date)
    raise ValueError(tipo)


# ---------------------------------------------------------------- M-04: rango de Parkinson (v3.5, D-023)
CUATRO_LN2 = 4.0 * np.log(2.0)


def parkinson(df_reg):
    """Varianza de Parkinson de cada barra en %² (la escala de r²): P_t = (100·ln(H_t/L_t))² / (4 ln 2).
    Barras con H = L (rango cero) → NaN: no tienen log y el filtro las trata como "sin información"
    (x_t = 0). Devuelve Series con el índice de df_reg."""
    rango = 100.0 * np.log(df_reg["high"].to_numpy(float) / df_reg["low"].to_numpy(float))
    P = rango ** 2 / CUATRO_LN2
    P[~(rango > 0)] = np.nan
    return pd.Series(P, index=df_reg.index)


def parkinson_cc(df_reg):
    """[v3.6] Parkinson del rango ampliado con el cierre previo del mismo día: H* = max(H_t, C_{t-1}),
    L* = min(L_t, C_{t-1}). Así el rango cubre el mismo intervalo que el retorno close-to-close
    (rango* ≥ |r_t| siempre); el de `parkinson` no ve el salto entre el cierre previo y el open (F-018).
    La primera barra del día usa solo H/L. Rango cero → NaN, como `parkinson`."""
    f = pd.Series(df_reg.index.date, index=df_reg.index)
    pc = df_reg["close"].shift(1).where(f.eq(f.shift(1)))
    H = np.fmax(df_reg["high"].to_numpy(float), pc.to_numpy(float))
    Lw = np.fmin(df_reg["low"].to_numpy(float), pc.to_numpy(float))
    rango = 100.0 * np.log(H / Lw)
    P = rango ** 2 / CUATRO_LN2
    P[~(rango > 0)] = np.nan
    return pd.Series(P, index=df_reg.index)


# ---------------------------------------------------------------- carga (G-01, v3.8)
ROOT = Path(__file__).resolve().parents[1]


def url_db():
    """SQLAlchemy URL from .env (DB_USER, DB_PASS, DB_HOST, DB_PORT, DB_NAME). Never printed (D-018)."""
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    return (f"postgresql+psycopg2://{os.getenv('DB_USER')}:{quote_plus(os.getenv('DB_PASS', ''))}"
            f"@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/{os.getenv('DB_NAME')}")


def cargar_barras(ticker, hasta=None):
    """Regular-session 1-minute bars of one ticker from `public.stock_bars_1m` (D-001), index in New York
    time, sorted, up to the date `hasta` (inclusive) if given. Raw: no session-hours filter, no repair, so
    that G-07 sees the data as stored."""
    from sqlalchemy import create_engine, text
    query = text("""
    SELECT bar_time_utc, open, high, low, close, volume
    FROM public.stock_bars_1m
    WHERE symbol = :symbol AND market_session = 'REGULAR'
    ORDER BY bar_time_utc
""")
    with create_engine(url_db(), pool_pre_ping=True).connect() as conn:
        df_raw = pd.read_sql(query, conn, params={"symbol": ticker})
    if df_raw.empty:
        raise RuntimeError(f"no data for {ticker} in stock_bars_1m (market_session='REGULAR')")
    df_raw["bar_time_utc"] = pd.to_datetime(df_raw["bar_time_utc"], utc=True)
    df_raw = df_raw.set_index("bar_time_utc").sort_index()
    df_raw.index = df_raw.index.tz_convert("America/New_York")
    if hasta is not None:
        df_raw = df_raw[df_raw.index.date <= pd.Timestamp(hasta).date()]
    return df_raw


def preparar_barras(df_raw, umbral_tick_pct=5.0, ventana_tick=2, factor_volumen=None):
    """After G-07: session hours 09:30–15:59, rows with a close, extreme volumes → NaN (D-032; skipped when
    `factor_volumen` is None) and the isolated-print repair (D-017).
    Returns (df, reporte_ticks, mascara_volumen_extremo)."""
    df_raw = df_raw.between_time("09:30", "15:59").dropna(subset=["close"])
    vext = (volumen_extremo(df_raw, factor_volumen).to_numpy() if factor_volumen
            else np.zeros(len(df_raw), dtype=bool))
    if vext.any():
        df_raw = df_raw.copy()
        df_raw.loc[vext, "volume"] = np.nan
    df, reporte = limpiar_ticks(df_raw, umbral_tick_pct, ventana_tick)
    return df, reporte, vext
