"""D-041: shadow forecast, end-of-day scoring, monitoring (synthetic data, fixed clock, no database)."""
import numpy as np
import pandas as pd
import pytest

from src.data_quality import sesiones_nyse
from src.production import pronosticar
from src.shadow import (ErrorShadow, cierre_del_dia, esperar_hasta_ny, estado_shadow, evaluar_pendientes,
                        pronostico_shadow, rutas)
from src.synthetic import generar_sintetico_produccion

PARAMS = np.array([-0.065, 0.158, -0.018, 0.985, 6.0])
APERTURA = dict(A=1.5, B=0.25, C=1.0, n_open=30)
NY = "America/New_York"
N_SIM = 400


def ts(s):
    return pd.Timestamp(s, tz=NY)


@pytest.fixture(scope="module")
def datos():
    ses = sesiones_nyse("2026-11-02", "2026-11-11")
    idx = pd.DatetimeIndex(np.concatenate([
        pd.date_range(pd.Timestamp(f"{d} 09:30", tz=NY), periods=n, freq="min")
        for d, n in ses["barras_esperadas"].items()]))
    df = generar_sintetico_produccion(idx, PARAMS, APERTURA, seed=11)
    df["volume"] = 1e6
    return df


def errores(out):
    p = rutas(out)["errores"]
    return p.read_text(encoding="utf-8") if p.exists() else ""


def test_mercado_cerrado(tmp_path, datos):
    for dia in ("2026-11-26 09:35:30", "2026-11-28 09:35:30"):          # Thanksgiving, Saturday
        assert pronostico_shadow("NVDA", tmp_path, ahora=ts(dia), df_raw=datos)["estado"] == "cerrado"
        assert cierre_del_dia("NVDA", tmp_path, ahora=ts(dia.replace("09:35:30", "16:05")),
                              cargar=lambda t: datos) == 0
    assert not list(rutas(tmp_path)["reports"].iterdir()) and errores(tmp_path) == ""


def test_sin_barras_de_hoy(tmp_path, datos):
    ayer = datos[datos.index < ts("2026-11-10 00:00")]
    with pytest.raises(ErrorShadow):
        pronostico_shadow("NVDA", tmp_path, ahora=ts("2026-11-10 09:35:30"), df_raw=ayer, n_sim=N_SIM)
    assert "[ERROR]" in errores(tmp_path) and "no tiene barras cerradas" in errores(tmp_path)
    assert cierre_del_dia("NVDA", tmp_path, ahora=ts("2026-11-10 16:05"), cargar=lambda t: datos) == 1
    assert "no existe el pronóstico shadow de hoy" in errores(tmp_path)


def test_flujo_completo(tmp_path, datos):
    ahora = ts("2026-11-10 09:35:30")
    res = pronostico_shadow("NVDA", tmp_path, ahora=ahora, df_raw=datos, n_sim=N_SIM)
    assert res["estado"] == "ok" and res["pr"]["en_vivo"]
    assert res["pr"]["ts_origen"] == ts("2026-11-10 09:34")             # the 09:35 bar has not closed yet
    assert all(p.exists() for p in res["archivos"].values())
    ref = pronosticar(df_raw=datos[datos.index <= ts("2026-11-10 09:34")], fecha="2026-11-10", hora="auto",
                      ahora=ahora, n_sim=N_SIM)
    assert res["pr"]["sigma2_1"] == ref["sigma2_1"] and np.array_equal(res["pr"]["close"], ref["close"])
    assert pronostico_shadow("NVDA", tmp_path, ahora=ahora, df_raw=datos)["estado"] == "ya_existe"

    assert cierre_del_dia("NVDA", tmp_path, ahora=ts("2026-11-10 16:05"), cargar=lambda t: datos) == 0
    log = pd.read_csv(rutas(tmp_path)["shadow_log"])
    assert len(log) == 1 and not log["revision_S0"].iloc[0]
    pits = log[[c for c in log.columns if c.endswith("_pit")]].to_numpy()
    assert pits.shape == (1, 9) and ((pits >= 0) & (pits <= 1)).all()
    t = pd.read_csv(res["archivos"]["percentiles"])
    p50 = t[(t["h"] == 5) & (t["serie"] == "close")]["p50"].iloc[0]
    assert log["h05_close_p50"].iloc[0] == pytest.approx(p50, rel=1e-12)
    real = datos.loc[ts("2026-11-10 10:04"), "close"]
    assert log["h30_close_real"].iloc[0] == pytest.approx(real)

    import src.shadow as sh
    log.assign(version="2351e13").to_csv(rutas(tmp_path)["shadow_log"], index=False)   # looks like a number
    assert cierre_del_dia("NVDA", tmp_path, ahora=ts("2026-11-10 16:10"), cargar=lambda t: datos) == 0
    assert len(pd.read_csv(rutas(tmp_path)["shadow_log"])) == 1          # no duplicate row
    assert sh._leer_log(rutas(tmp_path)["shadow_log"])["version"].iloc[0] == "2351e13"
    e = estado_shadow(tmp_path, ahora=ts("2026-11-10 17:00"))
    assert (e["ultimo"].isoformat(), e["sesiones_desde_ultimo"], e["filas"], e["faltan"], e["pendientes"]) == \
        ("2026-11-10", 0, 1, 59, [])
    assert e["fecha_meta"] == str(sesiones_nyse("2026-11-11", "2027-12-31").index[58])
    assert errores(tmp_path) == ""


def test_pendiente_y_error(tmp_path, datos):
    pronostico_shadow("NVDA", tmp_path, ahora=ts("2026-11-09 09:35:30"), df_raw=datos, n_sim=N_SIM)
    corto = datos[datos.index <= ts("2026-11-09 09:50")]                 # the database stops at 09:50
    res = evaluar_pendientes(tmp_path, ahora=ts("2026-11-09 16:05"), cargar=lambda t: corto)
    assert res["pendientes"] and not res["nuevas"] and errores(tmp_path) == ""
    res = evaluar_pendientes(tmp_path, ahora=ts("2026-11-12 16:05"), cargar=lambda t: corto)   # 3 sessions later
    assert res["errores"] and "[ERROR]" in errores(tmp_path)
    assert not rutas(tmp_path)["shadow_log"].exists()


def test_revision_S0(tmp_path, datos):
    pronostico_shadow("NVDA", tmp_path, ahora=ts("2026-11-10 09:35:30"), df_raw=datos, n_sim=N_SIM)
    revisado = datos.copy()
    revisado.loc[ts("2026-11-10 09:34"), "close"] *= 1.0005                # the stored origin bar changed later
    evaluar_pendientes(tmp_path, ahora=ts("2026-11-10 16:05"), cargar=lambda t: revisado)
    assert pd.read_csv(rutas(tmp_path)["shadow_log"])["revision_S0"].iloc[0]
    assert "[WARN]" in errores(tmp_path)


def test_estado_sin_pronosticos(tmp_path):
    e = estado_shadow(tmp_path, ahora=ts("2026-12-01 01:00"))
    assert (e["ultimo"], e["filas"], e["faltan"], e["n_errores"]) == (None, 0, 60, 0)
    assert e["fecha_meta"] == "2027-02-26" and e["sesiones_run007"] == 28     # today counts; 11-30 is the last done
    assert estado_shadow(tmp_path, ahora=ts("2027-11-01 12:00"))["fecha_meta"].startswith("después de")


def test_esperar_hasta_ny():
    dormido = []
    assert esperar_hasta_ny("09:35", ts("2026-12-01 08:35"), dormir=dormido.append) == 3600   # winter: 1 h early
    assert esperar_hasta_ny("09:35", ts("2026-12-01 09:40"), dormir=dormido.append) == 0      # late: run now
    assert esperar_hasta_ny("09:35", ts("2026-12-01 05:00"), dormir=dormido.append) == 0      # > 3 h: no wait
    assert dormido == [3600]
