"""Shadow production (D-041): one live forecast per NYSE session, scored once the realized bars are in the
database, and the files that let the user audit both.

Layout under the output folder `out` (default results/PROD):
    reports/   {T}_{fecha}_shadow_percentiles.csv, _shadow_sims.npz, _shadow_meta.json   (git-ignored)
    figures/   {T}_{fecha}_shadow_abanico.png                                             (git-ignored)
    logs/      shadow_errors.log, cron_{fecha}.log                                         (versioned)
    shadow_log.csv                                                                         (versioned)
Manual runs of the tool (no --shadow) write {T}_{fecha}_{HHMM}_* files to the same reports/ and figures/."""
import json
import subprocess
import time as _time
from pathlib import Path

import numpy as np
import pandas as pd

from .data import ROOT, cargar_barras, preparar_barras
from .data_quality import CALENDARIO_HASTA, TZ, es_sesion, sesiones_nyse, ultima_sesion_completa
from .production import (LIMPIEZA_PRODUCCION, ErrorProduccion, grafico_abanico, pronosticar,
                         tabla_percentiles)

HORIZONTES_SHADOW = (5, 15, 30)
SERIES_SHADOW = ("close", "high", "low")
CUANTILES_SHADOW = {"p2_5": 0.025, "p5": 0.05, "p50": 0.5, "p95": 0.95, "p97_5": 0.975}
ESPERA_DATOS_MIN = 10            # retry window for today's first bars (D-041)
ESPERA_CADA_S = 60
SESIONES_PENDIENTE_ERROR = 3     # a forecast still unscored after this many sessions is an error
META_SHADOW = 60                 # rows of the pre-registered reading


class ErrorShadow(RuntimeError):
    """The shadow forecast or its scoring cannot be done (the message says why)."""


# ---------------------------------------------------------------- files and log
def rutas(out):
    out = ROOT / "results" / "PROD" if out is None else Path(out)
    r = {"out": out, "figures": out / "figures", "reports": out / "reports", "logs": out / "logs",
         "shadow_log": out / "shadow_log.csv", "errores": out / "logs" / "shadow_errors.log"}
    for k in ("figures", "reports", "logs"):
        r[k].mkdir(parents=True, exist_ok=True)
    return r


def ahora_ny(ahora=None):
    return pd.Timestamp.now(tz=TZ) if ahora is None else pd.Timestamp(ahora).tz_convert(TZ)


def registrar(out, nivel, mensaje, ahora=None):
    """Prints `[nivel] mensaje` (stdout goes to the daily cron log); ERROR and WARN lines are also appended
    to logs/shadow_errors.log with the New York time."""
    linea = f"[{nivel}] {mensaje}"
    print(linea, flush=True)
    if nivel in ("ERROR", "WARN"):
        with open(rutas(out)["errores"], "a", encoding="utf-8") as f:
            f.write(f"{ahora_ny(ahora):%Y-%m-%d %H:%M:%S} NY {linea}\n")
    return linea


def esperar_hasta_ny(hhmm, ahora=None, max_horas=3.0, dormir=_time.sleep):
    """Sleeps until HH:MM New York time if that is later today and less than `max_horas` away. The scheduled
    tasks start one hour early and wait here, so they run at the same New York time with or without US daylight
    saving (the machine's clock does not change). Returns the seconds waited."""
    a = ahora_ny(ahora)
    hh, mm = (int(v) for v in hhmm.split(":"))
    objetivo = a.normalize() + pd.Timedelta(hours=hh, minutes=mm)
    espera = (objetivo - a).total_seconds()
    if 0 < espera <= max_horas * 3600:
        print(f"[INFO] esperando hasta las {hhmm} NY ({espera / 60:.0f} min)", flush=True)
        dormir(espera)
        return espera
    return 0.0


def version_codigo():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, timeout=10).stdout.strip() or "desconocida"
    except Exception:                                            # noqa: BLE001 — git missing is not fatal
        return "desconocida"


def _base(ticker, fecha):
    return f"{ticker}_{fecha}_shadow"


def archivos_shadow(out, ticker, fecha):
    r, b = rutas(out), _base(ticker, fecha)
    return {"percentiles": r["reports"] / f"{b}_percentiles.csv", "sims": r["reports"] / f"{b}_sims.npz",
            "meta": r["reports"] / f"{b}_meta.json", "figura": r["figures"] / f"{b}_abanico.png"}


def solo_barras_cerradas(df_raw, ahora):
    """Bars whose minute has ended at `ahora`: a bar stamped t covers [t, t + 1 min)."""
    return df_raw[df_raw.index + pd.Timedelta(minutes=1) <= ahora_ny(ahora)]


# ---------------------------------------------------------------- forecast (09:35 NY)
def pronostico_shadow(ticker, out=None, ahora=None, df_raw=None, seed=42, n_sim=10_000, cargar=cargar_barras,
                      espera_min=ESPERA_DATOS_MIN, cada_s=ESPERA_CADA_S, dormir=_time.sleep):
    """D-041 live forecast for today's session. Returns {"estado": "cerrado" | "ya_existe" | "ok", ...}.
    Raises ErrorShadow (after logging it) when there are no bars of today or the forecast cannot be made.
    `df_raw` / `cargar` / `ahora` / `dormir` let tests and rehearsals run it on fixed data and a fixed clock."""
    a0 = ahora_ny(ahora)
    d = a0.date()
    if not es_sesion(d):
        registrar(out, "INFO", f"Mercado cerrado: {d} no es sesión NYSE. Sin pronóstico shadow.", a0)
        return {"estado": "cerrado", "fecha": d}
    arch = archivos_shadow(out, ticker, d)
    if arch["meta"].exists():
        registrar(out, "INFO", f"ya existe el pronóstico shadow de {ticker} {d}; no se reemplaza (D-041).", a0)
        return {"estado": "ya_existe", "fecha": d, "archivos": arch}

    t_ini = _time.monotonic()
    intento = 0
    while True:
        a = a0 if ahora is not None else ahora_ny()
        datos = solo_barras_cerradas(df_raw if df_raw is not None else cargar(ticker), a)
        hoy = datos.between_time("09:30", "15:59")
        hoy = hoy[np.asarray(hoy.index.date) == d]
        if len(hoy) or ahora is not None or (_time.monotonic() - t_ini) >= espera_min * 60:
            break
        intento += 1
        print(f"[INFO] la base aún no tiene barras de {ticker} {d}; reintento {intento} en {cada_s} s", flush=True)
        dormir(cada_s)
    if not len(hoy):
        registrar(out, "ERROR", f"{ticker} {d}: la base PostgreSQL no tiene barras cerradas de la sesión de hoy a "
                                f"las {a:%H:%M} NY (tras {(_time.monotonic() - t_ini) / 60:.0f} min de espera). "
                                "Sin pronóstico shadow hoy; "
                                "revise la ingesta.", a)
        raise ErrorShadow(f"sin barras de {d}")
    try:
        pr = pronosticar(df_raw=datos, ticker=ticker, fecha=d, hora="auto", seed=seed, ahora=a, n_sim=n_sim)
    except ErrorProduccion as e:
        registrar(out, "ERROR", f"{ticker} {d}: el pronóstico shadow falló: {e}", a)
        raise ErrorShadow(str(e)) from e
    if not pr["en_vivo"]:
        registrar(out, "ERROR", f"{ticker} {d}: la sesión ya no está en curso a las {a:%H:%M} NY (origen "
                                f"{pr['ts_origen']:%H:%M}); un pronóstico shadow tiene que ser en vivo.", a)
        raise ErrorShadow("no en vivo")

    tabla_percentiles(pr).to_csv(arch["percentiles"], index=False)
    sims = {f"{s}_h{h:02d}": pr[s][:, h - 1] for s in SERIES_SHADOW for h in HORIZONTES_SHADOW if h <= pr["H"]}
    np.savez_compressed(arch["sims"], **sims)
    meta = {"ticker": ticker, "fecha": str(d), "ts_origen": pr["ts_origen"].isoformat(),
            "ts_pronostico": a.isoformat(), "retraso_origen_s": round((a - pr["ts_origen"]).total_seconds() - 60, 1),
            "S0": pr["S0"], "H": int(pr["H"]), "modelo": pr["modelo"], "params": pr["params"], "A": pr["A"],
            "B": pr["B"], "sigma_1": float(np.sqrt(pr["sigma2_1"])), "dias_train": [str(x) for x in pr["dias_train"]],
            "n_dias_capa": pr["n_dias_capa"], "n_sim": pr["n_sim"], "seed": seed,
            "n_errores_dq": pr["n_errores_dq"], "ticks_reparados": pr["ticks_reparados"],
            "barras_hoy": int(len(hoy)), "version": version_codigo()}
    arch["meta"].write_text(json.dumps(meta, indent=1, default=float), encoding="utf-8")
    grafico_abanico(pr, arch["figura"])
    registrar(out, "OK", f"pronóstico shadow {ticker} {d}, origen {pr['ts_origen']:%H:%M}, S0 = {pr['S0']:.2f}, "
                         f"{pr['modelo']}, retraso del origen {meta['retraso_origen_s']:.0f} s", a)
    return {"estado": "ok", "fecha": d, "pr": pr, "meta": meta, "archivos": arch}


# ---------------------------------------------------------------- scoring (16:05 NY)
def _leer_log(ruta):
    return (pd.read_csv(ruta, dtype={"fecha": str, "ticker": str, "version": str}) if ruta.exists()
            else pd.DataFrame())                                 # str: a commit such as 2351e13 is not a number


def pronosticos_shadow(out=None):
    """Metadata of every saved shadow forecast, sorted by date."""
    metas = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(rutas(out)["reports"].glob("*_shadow_meta.json"))]
    return sorted(metas, key=lambda m: (m["fecha"], m["ticker"]))


def fila_shadow(meta, sims, sesion, ahora):
    """The shadow-log row of one forecast. `sesion`: the day's bars after the D-017 repair (index NY time).
    Returns None if a scored bar (origin or h ≤ H) is not in the data yet."""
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


def evaluar_pendientes(out=None, ahora=None, cargar=cargar_barras):
    """Scores every shadow forecast that has no row in shadow_log.csv yet, with the realized bars now in the
    database. Returns {"nuevas": [...], "pendientes": [...], "errores": [...]} (dates)."""
    r = rutas(out)
    a = ahora_ny(ahora)
    log = _leer_log(r["shadow_log"])
    hechos = set(zip(log["ticker"], log["fecha"])) if len(log) else set()
    res = {"nuevas": [], "pendientes": [], "errores": []}
    cache = {}
    for meta in pronosticos_shadow(out):
        clave = (meta["ticker"], meta["fecha"])
        if clave in hechos:
            continue
        d = pd.Timestamp(meta["fecha"]).date()
        if meta["ticker"] not in cache:
            cache[meta["ticker"]] = cargar(meta["ticker"])
        datos = solo_barras_cerradas(cache[meta["ticker"]], a)
        datos = datos[np.asarray(datos.index.date) <= d]
        limpio, _, _ = preparar_barras(datos, LIMPIEZA_PRODUCCION["umbral_tick_pct"],
                                       LIMPIEZA_PRODUCCION["ventana_tick"],
                                       LIMPIEZA_PRODUCCION["factor_volumen"] if "volume" in datos else None)
        sesion = limpio[np.asarray(limpio.index.date) == d]
        with np.load(archivos_shadow(out, *clave)["sims"]) as z:
            fila = fila_shadow(meta, {k: z[k] for k in z.files}, sesion, a)
        if fila is None:
            n_ses = len(sesiones_nyse(d, a.date())) - 1          # sessions since the forecast's
            if n_ses >= SESIONES_PENDIENTE_ERROR:
                registrar(out, "ERROR", f"{clave[0]} {d}: tras {n_ses} sesiones la base todavía no tiene las barras "
                                        "realizadas del pronóstico shadow; revise la ingesta.", a)
                res["errores"].append(d)
            else:
                registrar(out, "INFO", f"{clave[0]} {d}: faltan barras realizadas en la base; queda pendiente.", a)
                res["pendientes"].append(d)
            continue
        if fila["revision_S0"]:
            registrar(out, "WARN", f"{clave[0]} {d}: el close de la barra de origen cambió en la base "
                                   f"({fila['S0']:.4f} → {fila['S0_base']:.4f}); ¿la ingesta insertó una barra en curso?", a)
        log = pd.concat([log, pd.DataFrame([fila])], ignore_index=True)
        res["nuevas"].append(d)
        fallos = [f"h{h}/{s}" for h in HORIZONTES_SHADOW for s in SERIES_SHADOW if fila.get(f"h{h:02d}_{s}_fuera95")]
        registrar(out, "OK", f"{clave[0]} {d} evaluado: fuera del IC 95 % en {len(fallos)} de 9 "
                             f"({', '.join(fallos) or 'ninguno'}).", a)
    if res["nuevas"]:
        log.sort_values(["fecha", "ticker"]).to_csv(r["shadow_log"], index=False)
    return res


def cierre_del_dia(ticker, out=None, ahora=None, cargar=cargar_barras):
    """The 16:05 job (D-041): market-closed check, today's forecast check, then scoring of everything pending.
    Returns the exit code (0 ok / closed, 1 if an ERROR was logged)."""
    a = ahora_ny(ahora)
    d = a.date()
    if not es_sesion(d):
        registrar(out, "INFO", f"Mercado cerrado: {d} no es sesión NYSE. Nada que evaluar.", a)
        return 0
    codigo = 0
    if not archivos_shadow(out, ticker, d)["percentiles"].exists():
        registrar(out, "ERROR", f"{ticker} {d}: no existe el pronóstico shadow de hoy (run_production.py --shadow "
                                "falló o no se ejecutó).", a)
        codigo = 1
    res = evaluar_pendientes(out, a, cargar)
    if res["errores"]:
        codigo = 1
    if not res["nuevas"] and not res["pendientes"] and not res["errores"] and codigo == 0:
        registrar(out, "INFO", "no hay pronósticos pendientes de evaluar.", a)
    return codigo


# ---------------------------------------------------------------- health
def estado_shadow(out=None, ahora=None, inicio_run007="2026-10-21", sesiones_run007=62):
    """What check_shadow_health.py prints: last successful forecast, errors, rows and the way to 60."""
    r = rutas(out)
    a = ahora_ny(ahora)
    hoy = a.date()
    metas = pronosticos_shadow(out)
    log = _leer_log(r["shadow_log"])
    ultimo = pd.Timestamp(metas[-1]["fecha"]).date() if metas else None
    errores = (r["errores"].read_text(encoding="utf-8").splitlines() if r["errores"].exists() else [])
    errores = [x for x in errores if "[ERROR]" in x]
    hace7 = (a - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
    n = len(log)
    hechos = set(zip(log["ticker"], log["fecha"])) if n else set()
    hoy_hecho = any(m["fecha"] == str(hoy) for m in metas)
    hoy_cuenta = es_sesion(hoy) and not hoy_hecho and a.time() < pd.Timestamp("16:00").time()
    desde = hoy if hoy_cuenta else hoy + pd.Timedelta(days=1)    # today counts while its forecast can be made
    futuras = sesiones_nyse(desde, CALENDARIO_HASTA).index   # the built-in calendar ends 2027-12-31
    pendientes = [m["fecha"] for m in metas if (m["ticker"], m["fecha"]) not in hechos]
    faltan_pron = META_SHADOW - n - len(pendientes)         # forecasts still to be made, one per future session
    corridas = len(sesiones_nyse(inicio_run007, ultima_sesion_completa(a)))   # completed sessions only
    out_ = {"hoy": hoy, "ultimo": ultimo,
            "dias_desde_ultimo": None if ultimo is None else (hoy - ultimo).days,
            "sesiones_desde_ultimo": None if ultimo is None else len(sesiones_nyse(ultimo, hoy)) - 1,
            "n_pronosticos": len(metas), "pendientes": pendientes,
            "n_errores": len(errores), "errores_7d": [x for x in errores if x[:10] >= hace7], "ultimos_errores": errores[-3:],
            "filas": n, "faltan": max(META_SHADOW - n, 0),
            "fecha_meta": (None if faltan_pron <= 0 else str(futuras[faltan_pron - 1]) if faltan_pron <= len(futuras)
                           else f"después de {CALENDARIO_HASTA}"),
            "sesiones_run007": corridas, "sesiones_run007_meta": sesiones_run007}
    if n:
        cols = [c for c in log.columns if c.endswith("fuera95")]
        out_["tasa_fuera95"] = float(log[cols].astype(bool).to_numpy().mean())
    return out_
