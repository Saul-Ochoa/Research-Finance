"""D-040: the production tool is the validated walk-forward model, with no look-ahead (synthetic data, no database)."""
import numpy as np
import pandas as pd
import pytest

from src.data_quality import sesiones_nyse
from src.models import nombres_params
from src.production import pronosticar, resolver_origen, tabla_percentiles, grafico_abanico
from src.synthetic import generar_sintetico_produccion
from src.walkforward import walk_forward

PARAMS = np.array([-0.065, 0.158, -0.018, 0.985, 6.0])
APERTURA = dict(A=1.5, B=0.25, C=1.0, n_open=30)
CAPA_PROD = dict(u_metodo="resid", u_ventana="expanding", x_open=None, A_max=10.0, C_max=10.0, min_dias_x=5)
SPEC_T = {"mean": "Zero", "dist": "t", "innov": "t"}


@pytest.fixture(scope="module")
def datos():
    ses = sesiones_nyse("2026-11-02", "2026-11-11")
    idx = pd.DatetimeIndex(np.concatenate([
        pd.date_range(pd.Timestamp(f"{d} 09:30", tz="America/New_York"), periods=n, freq="min")
        for d, n in ses["barras_esperadas"].items()]))
    df = generar_sintetico_produccion(idx, PARAMS, APERTURA, seed=7)
    df["volume"] = 1e6
    return df


@pytest.fixture(scope="module")
def wf(datos):
    _, b, lg = walk_forward(datos, SPEC_T, 2, 30, "15min", 100, 20, n_open=30, seed=1, solo_1step=True, **CAPA_PROD)
    return b, lg.set_index("dia")


@pytest.mark.parametrize("hora", ["09:30", "10:15", "14:07"])
@pytest.mark.parametrize("k_dia", [3, 5])              # seed 7: day 3 is fitted by EGARCH, day 5 falls back to GARCH
def test_entradas_del_simulador_iguales_al_walk_forward(datos, wf, hora, k_dia):
    b, lg = wf
    d = sorted(set(datos.index.date))[k_dia]
    pr = pronosticar(df_raw=datos, fecha=d, hora=hora, n_sim=200)
    fila = lg.loc[d]
    assert pr["modelo"] == fila["modelo"] == ("EGARCH(1,1)" if k_dia == 3 else "GARCH(1,1)")
    assert np.allclose(list(pr["params"].values()), fila[nombres_params(fila["modelo"], SPEC_T)].to_numpy(float),
                       rtol=1e-12, atol=0)
    assert pr["A"] == pytest.approx(fila["A"], rel=1e-12) and pr["B"] == pytest.approx(fila["B"], rel=1e-12)
    paso1 = b[b["ts"] == pr["ts_origen"] + pd.Timedelta(minutes=1)].iloc[0]
    assert np.sqrt(pr["sigma2_1"]) * pr["f_h"][0] == pytest.approx(paso1["sigma"], rel=1e-9)
    assert pr["f_h"][0] == pytest.approx(paso1["f"], rel=1e-12)


def test_sin_look_ahead(datos):
    d = sorted(set(datos.index.date))[5]
    ts0 = pd.Timestamp(f"{d} 11:00", tz="America/New_York")
    completo = pronosticar(df_raw=datos, fecha=d, hora="11:00", n_sim=300, seed=3)
    cortado = pronosticar(df_raw=datos[datos.index <= ts0], fecha=d, hora="11:00", n_sim=300, seed=3,
                          ahora=ts0 + pd.Timedelta(seconds=90))            # live: one minute after the 11:00 bar
    assert completo["sigma2_1"] == cortado["sigma2_1"]
    assert np.array_equal(completo["close"], cortado["close"]) and np.array_equal(completo["high"], cortado["high"])
    assert completo["real"] is not None and cortado["real"] is None      # only the full data have bars after it
    assert not cortado["sesion_completa"] and cortado["en_vivo"]


def test_resolver_origen(datos):
    d = sorted(set(datos.index.date))[-1]
    o = resolver_origen(datos, "latest", "auto")
    assert (o["fecha"], o["o"], o["H"], o["sesion_completa"]) == (d, 359, 30, True)
    ny = "America/New_York"
    corte = datos[datos.index <= pd.Timestamp(f"{d} 11:00", tz=ny)]
    vivo = resolver_origen(corte, ahora=pd.Timestamp(f"{d} 11:01:30", tz=ny))
    assert (vivo["o"], vivo["H"], vivo["en_vivo"], vivo["barras_faltantes_al_cierre"]) == (90, 30, True, 0)
    tarde = resolver_origen(corte, ahora=pd.Timestamp(f"{d} 17:00", tz=ny))   # closed, bars missing in the base
    assert (tarde["o"], tarde["en_vivo"], tarde["barras_faltantes_al_cierre"]) == (90, False, 299)
    cierre = resolver_origen(datos[datos.index <= pd.Timestamp(f"{d} 15:50", tz=ny)],
                             ahora=pd.Timestamp(f"{d} 15:51", tz=ny))
    assert (cierre["o"], cierre["H"]) == (380, 9)                       # the horizon stops at the close
    with pytest.raises(RuntimeError):
        resolver_origen(datos, d, "15:59")


def test_tabla_y_grafico(datos, tmp_path):
    d = sorted(set(datos.index.date))[4]
    pr = pronosticar(df_raw=datos, fecha=d, hora="09:45", n_sim=500)
    t = tabla_percentiles(pr)
    assert len(t) == 5 * pr["H"] and t["pit"].between(0, 1).all()
    q = t[["p2.5", "p5", "p25", "p50", "p75", "p95", "p97.5"]].to_numpy()
    assert (np.diff(q, axis=1) >= 0).all()
    alto = t[t["serie"] == "max_acum"]["p50"].to_numpy()
    assert (np.diff(alto) >= 0).all()                                   # the running max never falls
    assert grafico_abanico(pr, tmp_path / "f.png").exists()


def test_aviso_base_atrasada():
    from datetime import date
    from src.production import aviso_base_atrasada
    ny = "America/New_York"
    assert aviso_base_atrasada(date(2026, 11, 27), pd.Timestamp("2026-11-30 17:00", tz=ny))          # Monday's bars missing
    assert aviso_base_atrasada(date(2026, 11, 27), pd.Timestamp("2026-11-30 10:00", tz=ny))          # in progress
    assert aviso_base_atrasada(date(2026, 11, 27), pd.Timestamp("2026-11-30 08:00", tz=ny)) is None  # before the open
    assert aviso_base_atrasada(date(2026, 11, 27), pd.Timestamp("2026-11-28 12:00", tz=ny)) is None  # Saturday
