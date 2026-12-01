"""Shadow production, nightly batch (D-042; scoring as in D-041).

After the night's ingestion, `eod_shadow` takes one finished NYSE session, forecasts it from the fixed 09:35
origin bar with the production model (D-040: the bars after the origin are dropped before anything else), scores
the forecast at h = 5, 15, 30 against the session's bars, and appends one row to the shadow log.

Layout under the output folder `out` (default results/PROD):
    reports/   {T}_{fecha}_shadow_percentiles.csv          (git-ignored)
    figures/   {T}_{fecha}_shadow_abanico.png              (git-ignored)
    logs/      eod_shadow.log: one line per event of every run   (versioned)
    shadow_log.csv: one scored forecast per ticker and session   (versioned)
Manual runs of the production tool write {T}_{fecha}_{HHMM}_* files to the same reports/ and figures/."""
import subprocess
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from .data import ROOT, cargar_barras, preparar_barras
from .data_quality import CALENDARIO_HASTA, TZ, es_sesion, sesiones_nyse, ultima_sesion_completa
from .production import (LIMPIEZA_PRODUCCION, ErrorProduccion, grafico_abanico, pronosticar,
                         tabla_percentiles)

SHADOW_INICIO = date(2026, 12, 1)    # first shadow session (D-042)
HORA_ORIGEN_SHADOW = "09:35"         # fixed origin bar (D-042)
HORIZONTES_SHADOW = (5, 15, 30)
SERIES_SHADOW = ("close", "high", "low")
CUANTILES_SHADOW = {"p2_5": 0.025, "p5": 0.05, "p50": 0.5, "p95": 0.95, "p97_5": 0.975}
META_SHADOW = 60                     # rows of the pre-registered reading (D-041)


class ErrorShadow(RuntimeError):
    """The session cannot be forecast and scored yet (the message says why)."""


# ---------------------------------------------------------------- files and log
def rutas(out=None):
    out = ROOT / "results" / "PROD" if out is None else Path(out)
    r = {"out": out, "figures": out / "figures", "reports": out / "reports", "logs": out / "logs",
         "shadow_log": out / "shadow_log.csv", "corridas": out / "logs" / "eod_shadow.log"}
    for k in ("figures", "reports", "logs"):
        r[k].mkdir(parents=True, exist_ok=True)
    return r


def ahora_ny(ahora=None):
    return pd.Timestamp.now(tz=TZ) if ahora is None else pd.Timestamp(ahora).tz_convert(TZ)


def registrar(out, nivel, mensaje, ahora=None):
    """Prints `[nivel] mensaje` and appends it, with the New York time, to logs/eod_shadow.log."""
    linea = f"[{nivel}] {mensaje}"
    print(linea, flush=True)
    with open(rutas(out)["corridas"], "a", encoding="utf-8") as f:
        f.write(f"{ahora_ny(ahora):%Y-%m-%d %H:%M:%S} NY {linea}\n")
    return linea


def version_codigo():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, timeout=10).stdout.strip() or "desconocida"
    except Exception:                                            # noqa: BLE001 — git missing is not fatal
        return "desconocida"


def leer_shadow_log(ruta):
    return (pd.read_csv(ruta, dtype={"fecha": str, "ticker": str, "version": str}) if Path(ruta).exists()
            else pd.DataFrame())                                 # str: a commit such as 2351e13 is not a number


# ---------------------------------------------------------------- scoring
def fila_shadow(meta, sims, sesion, ahora):
    """The shadow-log row of one forecast. `sesion`: the day's bars after the D-017 repair (index NY time).
    Returns None if a scored bar (origin or h ≤ H) is not in the data."""
    ts0 = pd.Timestamp(meta["ts_origen"]).tz_convert(TZ)
    if ts0 not in sesion.index:
        return None
    fila = {"fecha": meta["fecha"], "ticker": meta["ticker"], "ts_origen": meta["ts_origen"],
            "ts_pronostico": meta["ts_pronostico"], "ts_evaluacion": ahora.isoformat(), "S0": meta["S0"],
            "S0_base": float(sesion.loc[ts0, "close"]), "modelo": meta["modelo"],
            "nu": meta["params"].get("nu", np.nan), "A": meta["A"], "B": meta["B"], "sigma_1": meta["sigma_1"],
            "n_sim": meta["n_sim"], "seed": meta["seed"], "version": meta["version"]}
    fila["revision_S0"] = bool(abs(fila["S0_base"] - fila["S0"]) > 1e-9)
    for h in HORIZONTES_SHADOW:
        if h > meta["H"]:
            continue
        ts = ts0 + pd.Timedelta(minutes=h)
        if ts not in sesion.index:
            return None
        for s in SERIES_SHADOW:
            x = sims[f"{s}_h{h:02d}"]
            v = float(sesion.loc[ts, s])
            pre = f"h{h:02d}_{s}_"
            q = {k: float(np.quantile(x, c)) for k, c in CUANTILES_SHADOW.items()}
            fila.update({pre + k: val for k, val in q.items()})
            fila[pre + "real"] = v
            fila[pre + "pit"] = float(np.mean(x <= v))
            fila[pre + "fuera95"] = bool(v < q["p2_5"] or v > q["p97_5"])
    return fila


# ---------------------------------------------------------------- the nightly run
def eod_shadow(ticker, fecha="latest", out=None, ahora=None, df_raw=None, cargar=cargar_barras, seed=42,
               n_sim=10_000, inicio=SHADOW_INICIO):
    """D-042: forecast one finished session from the 09:35 bar and score it. Returns {"estado": "cerrado" |
    "ya_evaluado" | "ok", ...}; raises ErrorShadow (after logging it) when the session cannot be done yet.
    `df_raw` / `cargar` / `ahora` / `inicio` let tests and rehearsals run it on fixed data and a fixed clock."""
    a = ahora_ny(ahora)
    if df_raw is None:
        df_raw = cargar(ticker)
    reg = df_raw.between_time("09:30", "15:59")
    fechas = np.asarray(reg.index.date)
    d = fechas.max() if str(fecha) == "latest" else pd.Timestamp(fecha).date()

    def error(msg):
        registrar(out, "ERROR", f"{ticker} {d}: {msg}", a)
        return ErrorShadow(msg)

    if not es_sesion(d):
        registrar(out, "INFO", f"Mercado cerrado: {d} no es sesión NYSE. Nada que pronosticar.", a)
        return {"estado": "cerrado", "fecha": d}
    esperada = ultima_sesion_completa(a)
    if str(fecha) == "latest" and d < esperada:
        raise error(f"la base termina en {d}, pero la sesión del {esperada} ya cerró y no está en PostgreSQL; "
                    "¿terminó la ingesta de la noche?")
    if inicio is not None and d < inicio:
        raise error(f"es anterior a la primera sesión del shadow ({inicio}, D-042).")
    n_esp = int(sesiones_nyse(d, d)["barras_esperadas"].iloc[0])
    inicio_ses = pd.Timestamp(datetime.combine(d, datetime.min.time()), tz=TZ) + pd.Timedelta(hours=9, minutes=30)
    if a < inicio_ses + pd.Timedelta(minutes=n_esp):
        raise error("la sesión aún no termina; el shadow se corre de noche, después de la ingesta (D-042).")
    log = leer_shadow_log(rutas(out)["shadow_log"])
    if len(log) and ((log["ticker"] == ticker) & (log["fecha"] == str(d))).any():
        registrar(out, "INFO", f"{ticker} {d} ya está en shadow_log.csv; no se vuelve a evaluar (D-042).", a)
        return {"estado": "ya_evaluado", "fecha": d}

    hh, mm = (int(v) for v in HORA_ORIGEN_SHADOW.split(":"))
    ts0 = inicio_ses + pd.Timedelta(hours=hh - 9, minutes=mm - 30)
    necesarias = pd.date_range(inicio_ses, ts0 + pd.Timedelta(minutes=max(HORIZONTES_SHADOW)), freq="min")
    dia = reg[fechas == d]
    faltan = necesarias.difference(dia.index)
    if len(faltan):
        raise error(f"faltan {len(faltan)} barras entre las 09:30 y las {necesarias[-1]:%H:%M} en PostgreSQL "
                    f"(la primera: {faltan[0]:%H:%M}); ¿terminó la ingesta de la noche?")
    if len(dia) < n_esp:
        registrar(out, "WARN", f"{ticker} {d}: la sesión tiene {len(dia)} de {n_esp} barras; el shadow solo usa "
                               "las de 09:30 a 10:05.", a)

    try:
        pr = pronosticar(df_raw=df_raw, ticker=ticker, fecha=d, hora=HORA_ORIGEN_SHADOW, seed=seed, n_sim=n_sim,
                         ahora=a)
    except ErrorProduccion as e:
        raise error(f"el pronóstico falló: {e}") from e

    hasta_d = df_raw[np.asarray(df_raw.index.date) <= d]
    limpio, _, _ = preparar_barras(hasta_d, LIMPIEZA_PRODUCCION["umbral_tick_pct"], LIMPIEZA_PRODUCCION["ventana_tick"],
                                   LIMPIEZA_PRODUCCION["factor_volumen"] if "volume" in hasta_d else None)
    sesion = limpio[np.asarray(limpio.index.date) == d]
    sims = {f"{s}_h{h:02d}": pr[s][:, h - 1] for s in SERIES_SHADOW for h in HORIZONTES_SHADOW if h <= pr["H"]}
    meta = {"ticker": ticker, "fecha": str(d), "ts_origen": pr["ts_origen"].isoformat(),
            "ts_pronostico": a.isoformat(), "S0": pr["S0"], "H": int(pr["H"]), "modelo": pr["modelo"],
            "params": pr["params"], "A": pr["A"], "B": pr["B"], "sigma_1": float(np.sqrt(pr["sigma2_1"])),
            "n_sim": pr["n_sim"], "seed": seed, "version": version_codigo()}
    fila = fila_shadow(meta, sims, sesion, a)
    if fila is None:                                             # cannot happen after the bar check above
        raise error("faltan barras realizadas tras la limpieza D-017.")
    fila.update({"barras_dia": int(len(dia)), "barras_esperadas": n_esp,
                 "dias_train": " ".join(str(x) for x in pr["dias_train"]), "n_dias_capa": pr["n_dias_capa"],
                 "n_errores_dq": pr["n_errores_dq"], "ticks_reparados": pr["ticks_reparados"]})
    if fila["revision_S0"]:
        registrar(out, "WARN", f"{ticker} {d}: el close de la barra de origen difiere entre el pronóstico "
                               f"({fila['S0']:.4f}) y la sesión completa ({fila['S0_base']:.4f}).", a)

    r = rutas(out)
    tabla = tabla_percentiles(pr)
    tabla.to_csv(r["reports"] / f"{ticker}_{d}_shadow_percentiles.csv", index=False)
    grafico_abanico(pr, r["figures"] / f"{ticker}_{d}_shadow_abanico.png")
    log = pd.concat([log, pd.DataFrame([fila])], ignore_index=True)
    log.sort_values(["fecha", "ticker"]).to_csv(r["shadow_log"], index=False)
    fallos = [f"h{h}/{s}" for h in HORIZONTES_SHADOW for s in SERIES_SHADOW if fila.get(f"h{h:02d}_{s}_fuera95")]
    registrar(out, "OK", f"{ticker} {d}: origen {pr['ts_origen']:%H:%M}, S0 = {pr['S0']:.2f}, {pr['modelo']}; "
                         f"fuera del IC 95 % en {len(fallos)} de 9 ({', '.join(fallos) or 'ninguno'}).", a)
    return {"estado": "ok", "fecha": d, "fila": fila, "pr": pr, "tabla": tabla}


# ---------------------------------------------------------------- health
def estado_shadow(out=None, ahora=None, ticker="NVDA", inicio=SHADOW_INICIO, inicio_run007="2026-10-21",
                  sesiones_run007=62):
    """What check_shadow_health.py prints: rows, sessions without a row, the way to 60, RUN-007."""
    r = rutas(out)
    a = ahora_ny(ahora)
    ultima = ultima_sesion_completa(a)
    log = leer_shadow_log(r["shadow_log"])
    log = log[log["ticker"] == ticker] if len(log) else log
    hechas = set(log["fecha"]) if len(log) else set()
    pasadas = [str(s) for s in sesiones_nyse(inicio, ultima).index] if ultima >= inicio else []
    corridas = (r["corridas"].read_text(encoding="utf-8").splitlines() if r["corridas"].exists() else [])
    calendario = sesiones_nyse(inicio, CALENDARIO_HASTA).index
    e = {"hoy": a.date(), "ultima_sesion": ultima, "sesiones_pasadas": len(pasadas),
         "faltantes": [s for s in pasadas if s not in hechas], "filas": len(log),
         "faltan": max(META_SHADOW - len(log), 0),
         "fecha_meta": str(calendario[META_SHADOW - 1]) if len(calendario) >= META_SHADOW else None,
         "ultima_evaluada": max(hechas) if hechas else None, "ultimo_registro": corridas[-1] if corridas else None,
         "sesiones_run007": len(sesiones_nyse(inicio_run007, ultima)), "sesiones_run007_meta": sesiones_run007}
    if len(log):
        cols = [c for c in log.columns if c.endswith("fuera95")]
        e["tasa_fuera95"] = float(log[cols].astype(bool).to_numpy().mean())
    return e
