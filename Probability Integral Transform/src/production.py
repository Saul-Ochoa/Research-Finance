"""Production forecast (D-040): the `t-sinGap` model exactly as the walk-forward validates it, for one session
and one origin.

Fit: zero-mean EGARCH(1,1)-t (GARCH fallback, D-004) on the 2 complete sessions before the forecast session.
Opening layer: A, B on the standardized residuals of all earlier sessions (expanding, no gap covariate, D-033).
Filter: through the forecast session's bars up to the origin. Simulation: 10,000 paths with the opening factor
inside the recursion (D-013) and the 20-step Brownian bridge for high/low.

No look-ahead: the bars after the origin are dropped before the D-017 repair, so a historical origin sees what
a live run at that minute would have seen. The model has zero mean and forecasts volatility, not direction
(D-019); the median close can still differ slightly from S0, through the EGARCH asymmetry (γ) and Monte Carlo
noise."""
from datetime import datetime, time

import numpy as np
import pandas as pd

from .data import cargar_barras, minuto_del_dia, preparar_barras, retornos_sin_gaps
from .data_quality import (FACTOR_VOLUMEN, TZ, UMBRAL_GAP_PCT, chequear_calidad, es_sesion, sesiones_nyse,
                           ultima_sesion_completa)
from .models import ajustar, ajustar_apertura, desempaquetar, factor_apertura, modelo_fijo
from .simulate import innovaciones, simular_ohlc, simular_trayectorias

SPEC_PRODUCCION = {"mean": "Zero", "dist": "t", "innov": "t"}
CONFIG_PRODUCCION = dict(n_train_dias=2, horizonte=30, n_open=30, A_max=10.0, C_max=10.0, min_dias_x=5,
                         n_sim=10_000, n_sub=20)
LIMPIEZA_PRODUCCION = dict(umbral_tick_pct=5.0, ventana_tick=2, factor_volumen=FACTOR_VOLUMEN)
CUANTILES = (0.025, 0.05, 0.25, 0.5, 0.75, 0.95, 0.975)
SERIES = {"close": "Close", "high": "High (barra)", "low": "Low (barra)",
          "max_acum": "Máximo desde el origen", "min_acum": "Mínimo desde el origen"}


class ErrorProduccion(RuntimeError):
    """The forecast cannot be made with the data at hand (the message says why and what to do)."""


# ---------------------------------------------------------------- origen
def resolver_origen(df_raw, fecha="latest", hora="auto", horizonte=30, ahora=None):
    """Forecast session and origin minute.
    fecha: "latest" (last session with bars) or a date. hora: "auto" or "HH:MM" (the origin bar).
    auto = the last bar if the session is in progress (horizon cut at the close); if the session has all its bars,
    the last origin with the full horizon (historical forecast); if the session has closed (`ahora`, default now)
    but bars are missing at its end, the last bar (historical, `barras_faltantes_al_cierre` > 0). Returns a dict."""
    df_raw = df_raw.between_time("09:30", "15:59")
    fechas = np.asarray(df_raw.index.date)
    if len(fechas) == 0:
        raise ErrorProduccion("no hay barras de la sesión regular")
    d = fechas.max() if str(fecha) == "latest" else pd.Timestamp(fecha).date()
    if not (fechas == d).any():
        previas = sorted(set(fechas[fechas < d]))
        raise ErrorProduccion(f"no hay barras para {d}"
                              + (f"; la última sesión disponible antes es {previas[-1]}" if previas else ""))
    n_esp = int(sesiones_nyse(d, d)["barras_esperadas"].iloc[0])
    m_d = minuto_del_dia(df_raw.index[fechas == d])
    ultimo = int(m_d.max())
    completa = ultimo >= n_esp - 1
    ahora = pd.Timestamp.now(tz=TZ) if ahora is None else pd.Timestamp(ahora).tz_convert(TZ)
    cierre = pd.Timestamp(datetime.combine(d, datetime.min.time()), tz=TZ) + pd.Timedelta(minutes=9 * 60 + 30 + n_esp)
    cerrada = ahora >= cierre
    if hora == "auto":
        o = ultimo if not completa else n_esp - 1 - horizonte
    else:
        hh, mm = (int(v) for v in str(hora).split(":"))
        o = hh * 60 + mm - (9 * 60 + 30)
        if o not in set(m_d):
            raise ErrorProduccion(f"no hay barra a las {hora} del {d}")
    H = min(horizonte, n_esp - 1 - o)
    if H < 1:
        raise ErrorProduccion(f"el origen {hora} es la última barra de la sesión del {d}: el modelo no pronostica "
                              "a través del cierre ni del gap overnight. Use --hora con un origen anterior.")
    ts = pd.Timestamp(datetime.combine(d, datetime.min.time()), tz=TZ) + pd.Timedelta(minutes=9 * 60 + 30 + o)
    return {"fecha": d, "o": o, "ts_origen": ts, "H": H, "sesion_completa": completa,
            "en_vivo": not completa and not cerrada and o == ultimo, "barras_sesion": n_esp, "ultima_barra": ultimo,
            "barras_faltantes_al_cierre": n_esp - 1 - ultimo if cerrada and not completa else 0}


def aviso_base_atrasada(d, ahora=None):
    """With `--date latest`: a message if the database ends before the session that should have bars now
    (today's after 09:31 NY on a trading day, else the last completed one); None otherwise."""
    ahora = pd.Timestamp.now(tz=TZ) if ahora is None else pd.Timestamp(ahora).tz_convert(TZ)
    esperada = (ahora.date() if es_sesion(ahora.date()) and ahora.time() >= time(9, 31)
                else ultima_sesion_completa(ahora))
    if d < esperada:
        return (f"la base termina en {d}, pero la sesión NYSE {esperada} ya tiene barras: la ingesta va atrasada "
                "y el pronóstico no es en vivo")
    return None


# ---------------------------------------------------------------- pronóstico
def pronosticar(df_raw=None, ticker=None, fecha="latest", hora="auto", seed=42, permitir_errores=False,
                spec=SPEC_PRODUCCION, eventos_conocidos=None, ahora=None, **config):
    """Forecast of the next H ≤ 30 bars from the origin (D-040). Pass `df_raw` (raw bars as `cargar_barras`
    returns them) or `ticker` (loaded from PostgreSQL). Returns a dict with the simulated paths and what the
    simulator was given (parameters, opening layer, first-step variance), plus the data-quality report."""
    cfg = {**CONFIG_PRODUCCION, **config}
    n_train, n_open, horizonte = cfg["n_train_dias"], cfg["n_open"], cfg["horizonte"]
    if df_raw is None:
        df_raw = cargar_barras(ticker, hasta=None if str(fecha) == "latest" else fecha)
    org = resolver_origen(df_raw, fecha, hora, horizonte, ahora)
    d, ts0 = org["fecha"], org["ts_origen"]
    fechas_raw = np.asarray(df_raw.index.date)
    aviso = aviso_base_atrasada(d, ahora) if str(fecha) == "latest" else None

    # ---- G-07 on the sessions used for estimation (all sessions before d)
    previas = sorted(set(fechas_raw[fechas_raw < d]))
    if len(previas) < n_train:
        raise ErrorProduccion(f"hacen falta {n_train} sesiones completas antes del {d}; hay {len(previas)}")
    kw_dq = {} if eventos_conocidos is None else {"eventos_conocidos": eventos_conocidos}
    dq_dia, dq_inc = chequear_calidad(df_raw[fechas_raw < d], hasta=previas[-1],
                                      umbral_tick_pct=LIMPIEZA_PRODUCCION["umbral_tick_pct"],
                                      ventana_tick=LIMPIEZA_PRODUCCION["ventana_tick"],
                                      umbral_gap_pct=UMBRAL_GAP_PCT,
                                      factor_volumen=LIMPIEZA_PRODUCCION["factor_volumen"], **kw_dq)
    n_err = int((dq_inc["severidad"] == "ERROR").sum()) if len(dq_inc) else 0
    if n_err and not permitir_errores:
        raise ErrorProduccion(f"G-07 encontró {n_err} error(es) de calidad de datos en las sesiones de estimación "
                              f"(primera: {dq_inc.loc[dq_inc['severidad'] == 'ERROR'].iloc[0].to_dict()}). "
                              "Corrija la ingesta o use --permitir-errores.")

    # ---- data up to the origin only, then the same cleaning as the notebook (D-017, D-032)
    hasta_origen = df_raw[(fechas_raw < d) | ((fechas_raw == d) & (df_raw.index <= ts0))]
    df, rep_ticks, vext = preparar_barras(hasta_origen, LIMPIEZA_PRODUCCION["umbral_tick_pct"],
                                          LIMPIEZA_PRODUCCION["ventana_tick"], LIMPIEZA_PRODUCCION["factor_volumen"]
                                          if "volume" in hasta_origen else None)
    fechas = np.asarray(df.index.date)
    dias = sorted(set(fechas))
    i = dias.index(d)
    dias_tr, dias_u = dias[i - n_train:i], dias[:i]
    df_tr = df[np.isin(fechas, dias_tr)]
    if len(df_tr) < 300:
        raise ErrorProduccion(f"las sesiones de entrenamiento {dias_tr} tienen {len(df_tr)} barras (< 300)")

    # ---- fit on the 2 previous sessions, filter everything up to the origin (as `walk_forward`)
    ret_tr = retornos_sin_gaps(df_tr["close"])
    res, nombre, n_warn = ajustar(ret_tr, spec)
    params = res.params.to_numpy()
    p = desempaquetar(params, nombre, spec)
    ret_all = retornos_sin_gaps(df["close"])
    fx = modelo_fijo(ret_all, nombre, params, spec)
    sig_all = np.asarray(fx.conditional_volatility, float)
    resid_all = np.asarray(fx.resid, float)
    m_all = minuto_del_dia(ret_all.index)
    f_all = np.asarray(ret_all.index.date)
    es_u, es_tr = np.isin(f_all, dias_u), np.isin(f_all, dias_tr)
    op = ajustar_apertura(np.abs(resid_all / sig_all)[es_u], m_all[es_u], None, n_open, n_train,
                          A_max=cfg["A_max"], C_max=cfg["C_max"], min_dias_x=cfg["min_dias_x"])
    z_all = resid_all / (sig_all * factor_apertura(m_all, 0.0, op, n_open))
    z_tr = z_all[es_tr][10:]
    pool = np.sort(z_tr[np.isfinite(z_tr)])
    sigma2_1 = float(fx.forecast(horizon=1, reindex=False).variance.to_numpy()[-1, 0])
    r_prev = float(ret_all.iloc[-1])

    # ---- simulation
    H = org["H"]
    obj = org["o"] + np.arange(1, H + 1)
    f_h = factor_apertura(obj, 0.0, op, n_open)
    rng = np.random.default_rng(seed)
    e = innovaciones(spec["innov"], (H, cfg["n_sim"]), rng, p["nu"], pool)
    r_sim, s_sim = simular_trayectorias(nombre, p, sigma2_1, r_prev, f_h, e)
    S0 = float(df["close"].iloc[-1])
    ohlc = simular_ohlc(S0, r_sim / 100.0, s_sim * f_h[:, None] / 100.0, cfg["n_sub"], rng)
    ts_h = ts0 + pd.to_timedelta(np.arange(1, H + 1), unit="min")

    # ---- realized bars after the origin (historical origins only; for display and the PIT)
    sesion = df_raw.between_time("09:30", "15:59")
    real = (sesion[~sesion.index.duplicated()].reindex(ts_h)[["close", "high", "low"]]
            if org["sesion_completa"] or org["ultima_barra"] > org["o"] else None)
    return {**org, "ticker": ticker, "S0": S0, "ts_h": ts_h, "modelo": nombre, "n_warn_fit": n_warn,
            "params": dict(zip(res.params.index, params)), "A": op["A"], "B": op["B"], "f_h": f_h,
            "sigma2_1": sigma2_1, "r_prev": r_prev, "dias_train": dias_tr, "n_dias_capa": len(dias_u),
            "close": ohlc["close"], "high": ohlc["high"], "low": ohlc["low"], "real": real,
            "historia": df["close"], "dq_dia": dq_dia, "dq_inc": dq_inc, "n_errores_dq": n_err,
            "ticks_reparados": len(rep_ticks), "n_sim": cfg["n_sim"], "seed": seed, "aviso_datos": aviso}


# ---------------------------------------------------------------- tablas
def trayectorias(pr):
    """Simulated price paths (n, H) per series, with the running max / min since the origin."""
    return {"close": pr["close"], "high": pr["high"], "low": pr["low"],
            "max_acum": np.maximum.accumulate(pr["high"], axis=1),
            "min_acum": np.minimum.accumulate(pr["low"], axis=1)}


def tabla_percentiles(pr, cuantiles=CUANTILES):
    """Long table: one row per (minute h, series) with the percentiles, the realized value (historical
    origins) and its PIT."""
    sims = trayectorias(pr)
    real = None
    if pr["real"] is not None:
        rr = pr["real"]
        real = {"close": rr["close"].to_numpy(), "high": rr["high"].to_numpy(), "low": rr["low"].to_numpy(),
                "max_acum": np.fmax.accumulate(rr["high"].to_numpy()),
                "min_acum": np.fmin.accumulate(rr["low"].to_numpy())}
    filas = []
    for serie, s in sims.items():
        q = np.quantile(s, cuantiles, axis=0)                     # (n_q, H)
        for j in range(pr["H"]):
            fila = {"h": j + 1, "hora": pr["ts_h"][j].strftime("%H:%M"), "serie": serie}
            fila.update({f"p{100 * c:g}": float(q[k, j]) for k, c in enumerate(cuantiles)})
            if real is not None:
                v = real[serie][j]
                fila["real"] = float(v)
                fila["pit"] = float(np.mean(s[:, j] <= v)) if np.isfinite(v) else np.nan
            filas.append(fila)
    return pd.DataFrame(filas)


def resumen_horizontes(tabla, horizontes=(5, 15, 30)):
    """Rows of `tabla_percentiles` at the requested horizons (those within the forecast)."""
    return tabla[tabla["h"].isin(horizontes)].reset_index(drop=True)


# ---------------------------------------------------------------- figura
def grafico_abanico(pr, ruta, n_historia=90):
    """Recent closes and the fan of the next H minutes: 50 / 90 / 95 % bands of the close, the bar's 95 %
    high/low bounds, the median and (historical origins) the realized closes. Saves a PNG at `ruta`."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    azul, tinta, gris = "#257de0", "#222222", "#8a8a8a"
    hist = pr["historia"].iloc[-(n_historia + 1):]
    x_hist = np.arange(-len(hist) + 1, 1)
    x_f = np.r_[0, np.arange(1, pr["H"] + 1)]
    S0 = pr["S0"]
    qc = np.quantile(pr["close"], [0.025, 0.05, 0.25, 0.5, 0.75, 0.95, 0.975], axis=0)
    hi975 = np.quantile(pr["high"], 0.975, axis=0)
    lo025 = np.quantile(pr["low"], 0.025, axis=0)
    con0 = lambda v: np.r_[S0, v]                                   # noqa: E731  — the fan starts at S0

    fig, ax = plt.subplots(figsize=(11, 5.2))
    ax.plot(x_hist, hist.to_numpy(), color=tinta, lw=1.6, label="Close observado")
    for (lo, hi), a, lab in (((0, 6), 0.14, "Close 95 %"), ((1, 5), 0.22, "Close 90 %"), ((2, 4), 0.32, "Close 50 %")):
        ax.fill_between(x_f, con0(qc[lo]), con0(qc[hi]), color=azul, alpha=a, lw=0, label=lab)
    ax.plot(x_f, con0(qc[3]), color=azul, lw=2, label="Mediana")
    ax.plot(x_f[1:], hi975, color=azul, lw=1, ls=":", label="High / Low de la barra, 95 %")
    ax.plot(x_f[1:], lo025, color=azul, lw=1, ls=":")
    if pr["real"] is not None:
        ax.plot(x_f, np.r_[S0, pr["real"]["close"].to_numpy()], color=tinta, lw=1.2, ls="--", marker="o",
                ms=3, label="Close realizado")
    saltos = np.flatnonzero(np.diff(np.asarray(hist.index.date).astype("datetime64[D]")).astype(int) != 0)
    for s in saltos:
        ax.axvline(x_hist[s] + 0.5, color=gris, lw=0.8)
        ax.text(x_hist[s] + 1, ax.get_ylim()[1], " sesión nueva", color=gris, fontsize=8, va="top")
    ax.axvline(0, color=gris, lw=0.8, ls="--")
    pos = np.r_[x_hist[::30], x_f[x_f > 0][9::10]] if len(x_hist) else x_f
    etiquetas = [(hist.index[list(x_hist).index(v)] if v <= 0 else pr["ts_h"][v - 1]).strftime("%H:%M") for v in pos]
    ax.set_xticks(pos, etiquetas)
    ax.set_ylabel("USD")
    modo = "en vivo" if pr["en_vivo"] else "histórico"
    ax.set_title(f"{pr['ticker'] or ''} {pr['fecha']} — origen {pr['ts_origen']:%H:%M} ({modo}), S0 = {S0:.2f} · "
                 f"t-sinGap, {pr['n_sim']:,} trayectorias", loc="left")
    ax.grid(alpha=0.25)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    ax.legend(frameon=False, fontsize=8, ncol=2, loc="upper left")
    fig.tight_layout()
    fig.savefig(ruta, dpi=130)
    plt.close(fig)
    return ruta
