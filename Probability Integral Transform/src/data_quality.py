"""G-07 — automatic data-quality check for 1-minute regular-session bars (D-022).

Pure functions, no database access: the CLI is ``scripts/check_data_quality.py`` and the notebook
calls ``chequear_calidad`` right after loading the bars.

For every NYSE session in the requested range the check expects one bar per minute from 09:30 to
the last minute before the close: 390 bars, or 210 on early-close days (13:00). Problems are
reported per day with a severity:

ERROR  SESION_AUSENTE          no bars at all for a session (unless listed as known-missing)
       BARRAS_FALTANTES        some minutes of the session have no bar
       DUPLICADOS              the same timestamp appears more than once
       OHLC_INCONSISTENTE      low > min(open, close) or high < max(open, close)
       PRECIO_INVALIDO         a missing or non-positive price
       DIA_NO_HABIL            bars on a weekend or NYSE holiday
WARN   SESION_AUSENTE_CONOCIDA a missing session listed in ``sesiones_conocidas``
       FUERA_DE_HORARIO        bars outside 09:30 → close (e.g. after 13:00 on an early-close day)
       RANGO_CERO              high == low on a bar with volume > 0
       PRINT_AISLADO           |r| > umbral % that reverts within `ventana` minutes (D-017 rule;
                               the notebook repairs these at load time)
       GAP_OVERNIGHT           |O_09:30 / C_last of the previous NYSE session − 1| > umbral_gap_pct
                               (v3.7, D-032). Computed only when the previous NYSE session has bars
       VOLUMEN_EXTREMO         bar volume > factor_volumen × the session's median bar volume, except
                               the 09:30 bar (opening auction). The vendor writes the day's
                               cumulative volume into some bars (F-019); `volumen_extremo` returns
                               the mask so the notebook can set those volumes to NaN
INFO   GAP_EVENTO_CONOCIDO     a GAP_OVERNIGHT on a date listed in `eventos_conocidos` (default
                               EVENTOS_MERCADO_CONOCIDOS): a real market event confirmed against the
                               source (v3.8, D-037). Reported so the analyst sees it; never cleaned

No check modifies the data. Prices are only repaired by the notebook's D-017 rule (isolated prints that
revert within 2 minutes), which works within the day and never touches an overnight gap.
"""
from __future__ import annotations

from datetime import date, datetime, time

import numpy as np
import pandas as pd

TZ = "America/New_York"
APERTURA = time(9, 30)

# NYSE calendar. Checked against exchange_calendars XNYS in tests/test_data_quality.py
# (exchange_calendars itself only covers sessions up to 2027-11-26).
FERIADOS_NYSE = frozenset(pd.to_datetime([
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19",
    "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
    "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18",
    "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24",
]).date)
CIERRES_TEMPRANOS = {date(2026, 11, 27): time(13, 0), date(2026, 12, 24): time(13, 0),
                     date(2027, 11, 26): time(13, 0)}
CALENDARIO_DESDE, CALENDARIO_HASTA = date(2026, 1, 1), date(2027, 12, 31)
CIERRE_NORMAL = time(16, 0)

SEVERIDAD = {"SESION_AUSENTE": "ERROR", "BARRAS_FALTANTES": "ERROR", "DUPLICADOS": "ERROR",
             "OHLC_INCONSISTENTE": "ERROR", "PRECIO_INVALIDO": "ERROR", "DIA_NO_HABIL": "ERROR",
             "SESION_AUSENTE_CONOCIDA": "WARN", "FUERA_DE_HORARIO": "WARN", "RANGO_CERO": "WARN",
             "PRINT_AISLADO": "WARN", "GAP_OVERNIGHT": "WARN", "VOLUMEN_EXTREMO": "WARN",
             "GAP_EVENTO_CONOCIDO": "INFO"}
UMBRAL_GAP_PCT = 15.0          # D-032: user's threshold on the simple overnight return
# D-037: overnight moves confirmed as real market events against the source. They stay in the data;
# G-07 reports them as INFO instead of WARN. Add an entry only after checking the source.
EVENTOS_MERCADO_CONOCIDOS = {
    date(2026, 11, 23): "market-wide gap-up after the 11-19/20 sell-off; NVDA: return of Jensen Huang "
                        "as CEO (confirmed against the source by the user, 2026-11-30, F-019)",
}
FACTOR_VOLUMEN = 50.0          # D-032: × the session's median bar volume


def _fecha(x) -> date:
    return pd.Timestamp(x).date()


def sesiones_nyse(desde, hasta) -> pd.DataFrame:
    """NYSE sessions between two dates (inclusive): index = date, columns cierre (time) and
    barras_esperadas (one per minute from 09:30 to the minute before the close)."""
    desde, hasta = _fecha(desde), _fecha(hasta)
    if desde < CALENDARIO_DESDE or hasta > CALENDARIO_HASTA:
        raise ValueError(f"the built-in NYSE calendar covers {CALENDARIO_DESDE} → {CALENDARIO_HASTA}; "
                         "extend FERIADOS_NYSE / CIERRES_TEMPRANOS in src/data_quality.py "
                         "(and the copy in the notebook's lib cell)")
    dias = [d.date() for d in pd.bdate_range(desde, hasta) if d.date() not in FERIADOS_NYSE]
    cierre = [CIERRES_TEMPRANOS.get(d, CIERRE_NORMAL) for d in dias]
    esperadas = [(c.hour * 60 + c.minute) - (APERTURA.hour * 60 + APERTURA.minute) for c in cierre]
    return pd.DataFrame({"cierre": cierre, "barras_esperadas": esperadas},
                        index=pd.Index(dias, name="fecha"))


def es_sesion(d) -> bool:
    d = _fecha(d)
    return d.weekday() < 5 and d not in FERIADOS_NYSE


def ultima_sesion_completa(ahora=None, margen_min: int = 0) -> date:
    """Last NYSE session whose close (plus `margen_min`) is not after `ahora` (default: now, NY)."""
    ahora = pd.Timestamp.now(tz=TZ) if ahora is None else pd.Timestamp(ahora)
    ahora = ahora.tz_localize(TZ) if ahora.tzinfo is None else ahora.tz_convert(TZ)
    d = ahora.date()
    for _ in range(15):
        if es_sesion(d):
            cierre = CIERRES_TEMPRANOS.get(d, CIERRE_NORMAL)
            fin = pd.Timestamp(datetime.combine(d, cierre), tz=TZ) + pd.Timedelta(minutes=margen_min)
            if fin <= ahora:
                return d
        d = (pd.Timestamp(d) - pd.Timedelta(days=1)).date()
    raise RuntimeError("no completed NYSE session in the last 15 days")


def _prints_aislados(c: np.ndarray, mismo_dia: np.ndarray, umbral_pct: float, ventana: int,
                     tol: float = 0.25) -> np.ndarray:
    """Positions t with |ln(C_t/C_{t-1})| > umbral_pct (%) that revert within `ventana` minutes:
    |ln(C_{t+k}/C_{t-1})| < tol·|r_t| for some k ≤ ventana (detection only, same rule as D-017)."""
    out = []
    r = 100 * np.diff(np.log(c), prepend=np.nan)
    for t in np.flatnonzero(mismo_dia & (np.abs(r) > umbral_pct)):
        for k in range(1, ventana + 1):
            if t + k < len(c) and mismo_dia[t + 1:t + k + 1].all() \
                    and abs(100 * np.log(c[t + k] / c[t - 1])) < tol * abs(r[t]):
                out.append(t)
                break
    return np.asarray(out, dtype=int)


def _a_ny(df: pd.DataFrame) -> pd.DataFrame:
    idx = pd.DatetimeIndex(df.index)
    out = df.copy()
    out.index = idx.tz_localize(TZ) if idx.tz is None else idx.tz_convert(TZ)
    return out.sort_index(kind="stable")


def volumen_extremo(df: pd.DataFrame, factor: float = FACTOR_VOLUMEN) -> pd.Series:
    """Boolean mask (aligned with df's index, NY time): bars whose volume exceeds `factor` × the
    median bar volume of their session, except the 09:30 bar, whose opening-auction volume is
    legitimately 20–80 × the median (F-019). All False when df has no volume column."""
    if "volume" not in df:
        return pd.Series(False, index=df.index)
    idx = pd.DatetimeIndex(df.index)
    ny = idx.tz_localize(TZ) if idx.tz is None else idx.tz_convert(TZ)
    vol = pd.Series(df["volume"].to_numpy(float), index=np.arange(len(df)))
    dia = pd.Series(ny.date, index=vol.index)
    med = vol.groupby(dia).transform("median")
    apertura = (ny.hour == APERTURA.hour) & (ny.minute == APERTURA.minute)
    with np.errstate(invalid="ignore"):
        m = (vol.to_numpy() > factor * med.to_numpy()) & (med.to_numpy() > 0) & ~apertura
    return pd.Series(m, index=df.index)


def gaps_overnight(df: pd.DataFrame) -> pd.Series:
    """Simple overnight return in %, 100 · (O_first,d / C_last,d−1 − 1), per session date. NaN when
    the previous NYSE session has no bars (the gap would span a missing session)."""
    df = _a_ny(df).between_time("09:30", "15:59")
    fechas = np.array(df.index.date)
    g = df.groupby(fechas).agg(o=("open", "first"), c=("close", "last"))
    out = {}
    dias = list(g.index)
    for i, d in enumerate(dias):
        prev = (pd.Timestamp(d) - pd.Timedelta(days=1)).date()
        while not es_sesion(prev):
            prev = (pd.Timestamp(prev) - pd.Timedelta(days=1)).date()
        out[d] = 100 * (g.loc[d, "o"] / g.loc[prev, "c"] - 1) if (i and dias[i - 1] == prev) else np.nan
    return pd.Series(out, name="gap_overnight_pct", dtype=float)


def chequear_calidad(df: pd.DataFrame, desde=None, hasta=None, sesiones_conocidas=(),
                     umbral_tick_pct: float = 5.0, ventana_tick: int = 2,
                     umbral_gap_pct: float = UMBRAL_GAP_PCT, factor_volumen: float = FACTOR_VOLUMEN,
                     eventos_conocidos=None):
    """Data-quality check of 1-minute regular-session bars.

    df: index = bar start time (tz-aware, converted to New York), columns open/high/low/close and
        optionally volume. One ticker.
    desde / hasta: date range to check (default: first / last date in df). Sessions in the range
        with no bars are reported, so pass `hasta` = the last completed session to catch a feed
        that stopped.
    sesiones_conocidas: dates of sessions known to be missing (reported as WARN, not ERROR).
    Returns (por_dia, incidencias):
      por_dia     one row per session in the range (plus any non-session day with bars):
                  barras, esperadas, faltantes, primera_faltante, fuera_de_horario, duplicados,
                  ohlc_inconsistente, precio_invalido, rango_cero, prints_aislados,
                  gap_overnight_pct, volumen_extremo, estado (OK / WARN / ERROR) and motivo.
      incidencias one row per problem: fecha, severidad, codigo, n, detalle.
    """
    idx = pd.DatetimeIndex(df.index)
    idx = idx.tz_localize(TZ) if idx.tz is None else idx.tz_convert(TZ)
    df = df.copy()
    df.index = idx
    df = df.sort_index(kind="stable")
    fechas = np.array(df.index.date)
    desde = _fecha(desde) if desde is not None else (fechas.min() if len(df) else None)
    hasta = _fecha(hasta) if hasta is not None else (fechas.max() if len(df) else None)
    if desde is None:
        raise ValueError("empty frame and no date range given")
    conocidas = {_fecha(d) for d in sesiones_conocidas}
    eventos = {_fecha(k): v for k, v in (EVENTOS_MERCADO_CONOCIDOS if eventos_conocidos is None
                                          else eventos_conocidos).items()}
    cal = sesiones_nyse(desde, hasta)
    gap = gaps_overnight(df[fechas <= hasta]) if len(df) else pd.Series(dtype=float)  # the day before `desde` counts
    en_rango = (fechas >= desde) & (fechas <= hasta)
    df, fechas = df[en_rango], fechas[en_rango]
    vext = volumen_extremo(df, factor_volumen).to_numpy() if len(df) else np.array([], bool)

    o, h, lo, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    vol = df["volume"].to_numpy(float) if "volume" in df else np.ones(len(df))
    invalido = ~np.isfinite(np.c_[o, h, lo, c]).all(axis=1) | (np.c_[o, h, lo, c] <= 0).any(axis=1)
    with np.errstate(invalid="ignore"):
        ohlc_mal = ~invalido & ((lo > np.minimum(o, c) + 1e-9) | (h < np.maximum(o, c) - 1e-9)
                                | (lo > h + 1e-9))
        rango_cero = ~invalido & (h == lo) & (vol > 0)
    dup = df.index.duplicated(keep="first")
    ts = df.index
    mismo_dia = np.r_[False, (ts[1:] - ts[:-1]) <= pd.Timedelta(minutes=5)] if len(ts) else np.array([], bool)
    c_ok = np.where(invalido, np.nan, c)
    prints = np.zeros(len(df), bool)
    if len(df) > 1:
        prints[_prints_aislados(c_ok, mismo_dia & ~dup, umbral_tick_pct, ventana_tick)] = True

    filas, inc = [], []

    def anota(d, codigo, n, detalle):
        inc.append({"fecha": d, "severidad": SEVERIDAD[codigo], "codigo": codigo, "n": int(n),
                    "detalle": detalle})

    dias = sorted(set(cal.index) | set(fechas))
    for d in dias:
        sel = fechas == d
        habil = d in cal.index
        esperadas = int(cal.loc[d, "barras_esperadas"]) if habil else 0
        cierre = cal.loc[d, "cierre"] if habil else CIERRE_NORMAL
        t_d = ts[sel]
        unicos = t_d[~dup[sel]]
        inicio = pd.Timestamp(datetime.combine(d, APERTURA), tz=TZ)
        grilla = pd.date_range(inicio, periods=esperadas, freq="1min") if habil else pd.DatetimeIndex([], tz=TZ)
        dentro = unicos.isin(grilla)
        faltan = grilla[~grilla.isin(unicos)]
        fila = {"fecha": d, "sesion": habil, "cierre": cierre.strftime("%H:%M") if habil else "",
                "barras": int(sel.sum()), "esperadas": esperadas, "faltantes": len(faltan),
                "primera_faltante": faltan[0].strftime("%H:%M") if len(faltan) else "",
                "fuera_de_horario": int((~dentro).sum()), "duplicados": int(dup[sel].sum()),
                "ohlc_inconsistente": int(ohlc_mal[sel].sum()), "precio_invalido": int(invalido[sel].sum()),
                "rango_cero": int(rango_cero[sel].sum()), "prints_aislados": int(prints[sel].sum()),
                "gap_overnight_pct": float(gap.get(d, np.nan)), "volumen_extremo": int(vext[sel].sum())}
        if not habil:
            anota(d, "DIA_NO_HABIL", sel.sum(), f"{sel.sum()} bars on a non-session day")
        elif sel.sum() == 0:
            if d in conocidas:
                anota(d, "SESION_AUSENTE_CONOCIDA", esperadas, "no bars (known-missing session)")
            else:
                anota(d, "SESION_AUSENTE", esperadas, f"no bars (expected {esperadas})")
        elif len(faltan):
            muestra = ", ".join(f.strftime("%H:%M") for f in faltan[:5]) + (" …" if len(faltan) > 5 else "")
            anota(d, "BARRAS_FALTANTES", len(faltan), f"{len(faltan)} of {esperadas} minutes missing: {muestra}")
        if fila["fuera_de_horario"]:
            anota(d, "FUERA_DE_HORARIO", fila["fuera_de_horario"],
                  f"bars outside 09:30–{cierre.strftime('%H:%M')}: "
                  + ", ".join(t.strftime("%H:%M") for t in unicos[~dentro][:5]))
        for col, codigo in (("duplicados", "DUPLICADOS"), ("ohlc_inconsistente", "OHLC_INCONSISTENTE"),
                            ("precio_invalido", "PRECIO_INVALIDO")):
            if fila[col]:
                anota(d, codigo, fila[col], f"{fila[col]} bars")
        if fila["rango_cero"]:
            anota(d, "RANGO_CERO", fila["rango_cero"], "high == low with volume > 0 at "
                  + ", ".join(t.strftime("%H:%M") for t in t_d[rango_cero[sel]][:5]))
        if fila["prints_aislados"]:
            anota(d, "PRINT_AISLADO", fila["prints_aislados"], "at "
                  + ", ".join(t.strftime("%H:%M") for t in t_d[prints[sel]][:5]))
        if np.isfinite(fila["gap_overnight_pct"]) and abs(fila["gap_overnight_pct"]) > umbral_gap_pct:
            if d in eventos:
                anota(d, "GAP_EVENTO_CONOCIDO", 1, f"overnight return {fila['gap_overnight_pct']:+.2f} % "
                      f"(|gap| > {umbral_gap_pct:g} %): known market event, kept as is: {eventos[d]}")
            else:
                anota(d, "GAP_OVERNIGHT", 1, f"overnight return {fila['gap_overnight_pct']:+.2f} % "
                      f"(|gap| > {umbral_gap_pct:g} %): check splits, bad closing prints and the source")
        if fila["volumen_extremo"]:
            v_d = df["volume"].to_numpy(float)[sel][vext[sel]]
            anota(d, "VOLUMEN_EXTREMO", fila["volumen_extremo"],
                  f"volume > {factor_volumen:g}× the session median (max {v_d.max() / 1e6:.1f} M) at "
                  + ", ".join(t.strftime("%H:%M") for t in t_d[vext[sel]][:5])
                  + (" …" if fila["volumen_extremo"] > 5 else ""))
        sev = {i["severidad"] for i in inc if i["fecha"] == d}
        fila["estado"] = "ERROR" if "ERROR" in sev else "WARN" if "WARN" in sev else "OK"
        fila["motivo"] = "; ".join(i["codigo"] for i in inc if i["fecha"] == d)
        filas.append(fila)
    incid = pd.DataFrame(inc, columns=["fecha", "severidad", "codigo", "n", "detalle"])
    return pd.DataFrame(filas).set_index("fecha"), incid


def resumen_texto(ticker: str, por_dia: pd.DataFrame, incid: pd.DataFrame) -> str:
    """One-paragraph summary for logs and notebook output."""
    n_ses = int(por_dia["sesion"].sum())
    n = por_dia["estado"].value_counts().reindex(["OK", "WARN", "ERROR"], fill_value=0)
    cab = (f"{ticker}: {n_ses} sessions {por_dia.index.min()} → {por_dia.index.max()} | "
           f"OK {n['OK']} · WARN {n['WARN']} · ERROR {n['ERROR']}")
    lineas = [f"  [{r.severidad}] {r.fecha} {r.codigo}: {r.detalle}" for r in incid.itertuples()]
    return "\n".join([cab] + lineas)
