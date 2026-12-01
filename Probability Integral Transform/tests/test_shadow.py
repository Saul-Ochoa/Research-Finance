"""D-042: nightly shadow run (forecast from 09:35 and scoring) and its monitor (synthetic data, fixed clock)."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from src.data_quality import sesiones_nyse
from src.production import pronosticar
from src.shadow import ErrorShadow, eod_shadow, estado_shadow, leer_shadow_log, rutas
from src.synthetic import generar_sintetico_produccion

PARAMS = np.array([-0.065, 0.158, -0.018, 0.985, 6.0])
APERTURA = dict(A=1.5, B=0.25, C=1.0, n_open=30)
NY = "America/New_York"
N_SIM = 400
NOCHE = "20:00"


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


def eod(out, datos, fecha, noche=None, **kw):
    noche = noche or ts(f"{fecha} {NOCHE}")
    return eod_shadow("NVDA", fecha, out=out, ahora=noche, df_raw=datos, n_sim=N_SIM, inicio=kw.pop("inicio", None),
                      **kw)


def registro(out):
    p = rutas(out)["corridas"]
    return p.read_text(encoding="utf-8") if p.exists() else ""


def test_mercado_cerrado(tmp_path, datos):
    assert eod(tmp_path, datos, "2026-11-26")["estado"] == "cerrado"          # Thanksgiving
    assert "[INFO] Mercado cerrado" in registro(tmp_path) and not rutas(tmp_path)["shadow_log"].exists()


def test_rechazos(tmp_path, datos):
    with pytest.raises(ErrorShadow):                                          # before the first shadow session
        eod(tmp_path, datos, "2026-11-10", inicio=date(2026, 12, 1))
    with pytest.raises(ErrorShadow):                                          # the session has not closed
        eod(tmp_path, datos, "2026-11-10", noche=ts("2026-11-10 12:00"))
    sin_barra = datos.drop(ts("2026-11-10 09:50"))
    with pytest.raises(ErrorShadow, match="faltan 1 barras"):                 # ingestion incomplete
        eod(tmp_path, sin_barra, "2026-11-10")
    with pytest.raises(ErrorShadow, match="ya cerró y no está en PostgreSQL"):   # latest, tonight's load missing
        eod(tmp_path, datos, "latest", noche=ts("2026-11-12 20:00"))
    assert registro(tmp_path).count("[ERROR]") == 4 and not rutas(tmp_path)["shadow_log"].exists()


def test_flujo_y_sin_look_ahead(tmp_path, datos):
    res = eod(tmp_path, datos, "2026-11-10")
    assert res["estado"] == "ok" and res["pr"]["ts_origen"] == ts("2026-11-10 09:35")
    ref = pronosticar(df_raw=datos[datos.index <= ts("2026-11-10 09:35")], fecha="2026-11-10", hora="09:35",
                      n_sim=N_SIM)
    assert res["pr"]["sigma2_1"] == ref["sigma2_1"] and np.array_equal(res["pr"]["close"], ref["close"])
    f = res["fila"]
    assert f["h30_close_real"] == pytest.approx(datos.loc[ts("2026-11-10 10:05"), "close"])
    assert all(0 <= f[f"h{h:02d}_{s}_pit"] <= 1 for h in (5, 15, 30) for s in ("close", "high", "low"))
    assert not f["revision_S0"] and (f["barras_dia"], f["barras_esperadas"]) == (390, 390)
    t = pd.read_csv(rutas(tmp_path)["reports"] / "NVDA_2026-11-10_shadow_percentiles.csv")
    assert f["h05_close_p50"] == pytest.approx(t[(t["h"] == 5) & (t["serie"] == "close")]["p50"].iloc[0], rel=1e-12)
    assert (rutas(tmp_path)["figures"] / "NVDA_2026-11-10_shadow_abanico.png").exists()

    otro = datos.copy()                                                        # the rest of the day changes ...
    tarde = otro.index > ts("2026-11-10 09:35")
    otro.loc[tarde, ["open", "high", "low", "close"]] *= 1.01
    res2 = eod(tmp_path / "b", otro, "2026-11-10")
    assert np.array_equal(res2["pr"]["close"], res["pr"]["close"])            # ... the forecast does not

    assert eod(tmp_path, datos, "2026-11-10")["estado"] == "ya_evaluado"      # the first row stands
    log = leer_shadow_log(rutas(tmp_path)["shadow_log"])
    log.assign(version="2351e13").to_csv(rutas(tmp_path)["shadow_log"], index=False)   # a commit like a number
    assert eod(tmp_path, datos, "latest", noche=ts("2026-11-11 20:00"))["fecha"] == date(2026, 11, 11)
    log = leer_shadow_log(rutas(tmp_path)["shadow_log"])
    assert list(log["fecha"]) == ["2026-11-10", "2026-11-11"] and log["version"].iloc[0] == "2351e13"


def test_monitor(tmp_path, datos):
    eod(tmp_path, datos, "2026-11-09")
    eod(tmp_path, datos, "2026-11-11")
    e = estado_shadow(tmp_path, ahora=ts("2026-11-12 20:00"), inicio=date(2026, 11, 9))
    assert e["faltantes"] == ["2026-11-10", "2026-11-12"] and e["filas"] == 2 and e["faltan"] == 58
    assert e["ultima_evaluada"] == "2026-11-11" and "[OK]" in e["ultimo_registro"]
    vacio = estado_shadow(tmp_path / "x", ahora=ts("2026-12-01 12:00"))
    assert (vacio["sesiones_pasadas"], vacio["filas"], vacio["fecha_meta"], vacio["sesiones_run007"]) == \
        (0, 0, "2027-02-26", 28)
    assert estado_shadow(tmp_path / "x", ahora=ts("2026-12-01 20:00"))["faltantes"] == ["2026-12-01"]
