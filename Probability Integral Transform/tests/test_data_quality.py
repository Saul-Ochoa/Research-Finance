"""Unit tests for G-07, the data-quality check in src/data_quality.py (D-022).

Run from the project root:  python -m pytest tests -q
"""
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import data_quality as dq  # noqa: E402

TZ = "America/New_York"


def _barras(dias, n_por_dia=None, seed=0, S=100.0):
    """Bars every minute from 09:30, 390 per day (or n_por_dia[d]), small random walk."""
    rng = np.random.default_rng(seed)
    n_por_dia = n_por_dia or {}
    idx = pd.DatetimeIndex(np.concatenate([
        pd.date_range(f"{d} 09:30", periods=n_por_dia.get(d, 390), freq="1min", tz=TZ) for d in dias]))
    c = S * np.exp(np.cumsum(rng.normal(0, 0.0005, len(idx))))
    o = np.r_[c[0], c[:-1]]
    return pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.0002, "low": np.minimum(o, c) * 0.9998,
                         "close": c, "volume": 1000.0}, index=idx)


def _codigos(inc):
    return set(inc["codigo"])


def test_calendario_coincide_con_xnys():
    xc = pytest.importorskip("exchange_calendars")
    s = xc.get_calendar("XNYS").schedule.loc["2026-01-01":"2027-11-26"]
    nuestro = dq.sesiones_nyse("2026-01-01", "2027-11-26")
    assert list(nuestro.index) == [d.date() for d in s.index]
    minutos = ((s["close"] - s["open"]).dt.total_seconds() // 60).astype(int).to_numpy()
    assert (nuestro["barras_esperadas"].to_numpy() == minutos).all()


def test_calendario_cierres_tempranos_y_feriados():
    cal = dq.sesiones_nyse("2026-11-23", "2026-12-31")
    assert date(2026, 11, 26) not in cal.index and date(2026, 12, 25) not in cal.index
    assert cal.loc[date(2026, 11, 27), "barras_esperadas"] == 210
    assert cal.loc[date(2026, 12, 24), "barras_esperadas"] == 210
    assert cal.loc[date(2026, 11, 25), "barras_esperadas"] == 390
    with pytest.raises(ValueError):
        dq.sesiones_nyse("2027-12-01", "2028-01-10")


def test_dias_completos_ok():
    df = _barras(["2026-11-23", "2026-11-24", "2026-11-25"])
    por_dia, inc = dq.chequear_calidad(df)
    assert inc.empty and (por_dia["estado"] == "OK").all()
    assert (por_dia["barras"] == 390).all()


def test_sesion_ausente_es_error_salvo_conocida():
    df = _barras(["2026-10-27", "2026-10-30"])
    _, inc = dq.chequear_calidad(df)
    aus = inc[inc["codigo"] == "SESION_AUSENTE"]
    assert set(aus["fecha"]) == {date(2026, 10, 28), date(2026, 10, 29)}
    assert (aus["severidad"] == "ERROR").all()
    por_dia, inc2 = dq.chequear_calidad(df, sesiones_conocidas=["2026-10-28", "2026-10-29"])
    assert _codigos(inc2) == {"SESION_AUSENTE_CONOCIDA"} and (inc2["severidad"] == "WARN").all()
    assert por_dia.loc[date(2026, 10, 28), "estado"] == "WARN"


def test_ultima_sesion_ausente_se_detecta_con_hasta():
    df = _barras(["2026-11-23", "2026-11-24"])
    _, inc = dq.chequear_calidad(df, hasta="2026-11-25")
    assert inc.loc[inc["codigo"] == "SESION_AUSENTE", "fecha"].tolist() == [date(2026, 11, 25)]


def test_barras_faltantes():
    df = _barras(["2026-11-24"])
    df = df.drop(df.index[100:114])                      # 11:10–11:23
    por_dia, inc = dq.chequear_calidad(df)
    fila = por_dia.loc[date(2026, 11, 24)]
    assert fila["faltantes"] == 14 and fila["primera_faltante"] == "11:10" and fila["estado"] == "ERROR"
    assert inc.loc[0, "codigo"] == "BARRAS_FALTANTES" and inc.loc[0, "n"] == 14


def test_cierre_temprano():
    ok = _barras(["2026-11-27"], {"2026-11-27": 210})
    por_dia, inc = dq.chequear_calidad(ok)
    assert inc.empty and por_dia.loc[date(2026, 11, 27), "esperadas"] == 210
    largo = _barras(["2026-11-27"])                        # 390 bars on a 13:00 close
    _, inc = dq.chequear_calidad(largo)
    assert _codigos(inc) == {"FUERA_DE_HORARIO"} and inc.loc[0, "n"] == 180
    corto = _barras(["2026-11-27"], {"2026-11-27": 196})  # feed stopped at 12:45
    _, inc = dq.chequear_calidad(corto)
    assert _codigos(inc) == {"BARRAS_FALTANTES"} and inc.loc[0, "n"] == 14


def test_duplicados_ohlc_precio_y_feriado():
    df = _barras(["2026-11-24"])
    df = pd.concat([df, df.iloc[[50]]])                   # duplicated timestamp
    df.iloc[10, df.columns.get_loc("low")] = df.iloc[10]["high"] * 1.01   # low > high
    df.iloc[20, df.columns.get_loc("close")] = np.nan
    fer = _barras(["2026-11-26"], seed=1)                 # Thanksgiving
    _, inc = dq.chequear_calidad(pd.concat([df, fer]))
    assert {"DUPLICADOS", "OHLC_INCONSISTENTE", "PRECIO_INVALIDO", "DIA_NO_HABIL"} <= _codigos(inc)
    assert (inc.loc[inc["codigo"].isin(["DUPLICADOS", "DIA_NO_HABIL"]), "severidad"] == "ERROR").all()


def test_rango_cero_y_print_aislado():
    df = _barras(["2026-11-10"])
    t = 200
    ref = df["close"].iloc[t - 1]
    df.iloc[t, df.columns.get_loc("close")] = ref * 1.063      # +6.1 %, reverts in 1 minute
    df.iloc[t, df.columns.get_loc("high")] = ref * 1.063
    df.iloc[300, [df.columns.get_loc(k) for k in ("open", "high", "low", "close")]] = 101.0
    por_dia, inc = dq.chequear_calidad(df)
    assert _codigos(inc) == {"RANGO_CERO", "PRINT_AISLADO"} and (inc["severidad"] == "WARN").all()
    assert inc.loc[inc["codigo"] == "PRINT_AISLADO", "detalle"].iloc[0] == "at 12:50"
    assert por_dia.loc[date(2026, 11, 10), "estado"] == "WARN"


def test_ultima_sesion_completa():
    f = dq.ultima_sesion_completa
    assert f(pd.Timestamp("2026-11-27 12:00", tz=TZ)) == date(2026, 11, 25)     # early close not reached
    assert f(pd.Timestamp("2026-11-27 13:00", tz=TZ)) == date(2026, 11, 27)
    assert f(pd.Timestamp("2026-11-27 13:10", tz=TZ), margen_min=30) == date(2026, 11, 25)
    assert f(pd.Timestamp("2026-11-28 10:00", tz=TZ)) == date(2026, 11, 27)     # Saturday
    assert f(pd.Timestamp("2026-11-30 15:59", tz=TZ)) == date(2026, 11, 27)
    assert f(pd.Timestamp("2026-11-30 16:00", tz=TZ)) == date(2026, 11, 30)


def _escalar_dia(df, dia, k):
    df = df.copy()
    sel = df.index.date == pd.Timestamp(dia).date()
    df.loc[sel, ["open", "high", "low", "close"]] *= k
    return df


def test_gap_overnight():
    base = _barras(["2026-11-20", "2026-11-23", "2026-11-24"])
    gr = _escalar_dia(_escalar_dia(base, "2026-11-23", 1.20), "2026-11-24", 1.20)   # +20 % over the weekend
    por_dia, inc = dq.chequear_calidad(gr, eventos_conocidos={})     # generic path, no event registry
    g = inc[inc["codigo"] == "GAP_OVERNIGHT"]
    assert g["fecha"].tolist() == [date(2026, 11, 23)] and (g["severidad"] == "WARN").all()
    assert por_dia.loc[date(2026, 11, 23), "gap_overnight_pct"] == pytest.approx(20.0, abs=0.2)
    assert np.isnan(por_dia.loc[date(2026, 11, 20), "gap_overnight_pct"])            # no previous session
    chico = _escalar_dia(_escalar_dia(base, "2026-11-23", 0.86), "2026-11-24", 0.86)  # −14 %: below 15 %
    _, inc = dq.chequear_calidad(chico)
    assert "GAP_OVERNIGHT" not in _codigos(inc)
    _, inc = dq.chequear_calidad(chico, umbral_gap_pct=10.0, eventos_conocidos={})
    assert "GAP_OVERNIGHT" in _codigos(inc)


def test_gap_overnight_no_cruza_sesion_ausente():
    df = _escalar_dia(_barras(["2026-10-27", "2026-10-30"]), "2026-10-30", 1.5)
    por_dia, inc = dq.chequear_calidad(df)
    assert "GAP_OVERNIGHT" not in _codigos(inc) and "SESION_AUSENTE" in _codigos(inc)
    assert np.isnan(por_dia.loc[date(2026, 10, 30), "gap_overnight_pct"])
    assert dq.gaps_overnight(df).isna().all()


def test_volumen_extremo():
    df = _barras(["2026-11-24", "2026-11-25"])
    df.iloc[90, df.columns.get_loc("volume")] = 1000.0 * 60       # 11:00, 60 × the median
    df.iloc[100, df.columns.get_loc("volume")] = 1000.0 * 40      # 40 ×: below the factor
    df.iloc[390, df.columns.get_loc("volume")] = 1000.0 * 500     # 09:30 of 11-25: opening auction, exempt
    m = dq.volumen_extremo(df)
    assert m.sum() == 1 and m.iloc[90]
    por_dia, inc = dq.chequear_calidad(df)
    v = inc[inc["codigo"] == "VOLUMEN_EXTREMO"]
    assert v["fecha"].tolist() == [date(2026, 11, 24)] and v["n"].tolist() == [1]
    assert "at 11:00" in v["detalle"].iloc[0] and (v["severidad"] == "WARN").all()
    assert por_dia.loc[date(2026, 11, 25), "volumen_extremo"] == 0
    assert dq.volumen_extremo(df.drop(columns="volume")).sum() == 0


def test_gap_evento_conocido_es_info_y_no_toca_los_datos():
    base = _barras(["2026-11-20", "2026-11-23", "2026-11-24"])
    gr = _escalar_dia(_escalar_dia(base, "2026-11-23", 1.33), "2026-11-24", 1.33)
    antes = gr.copy()
    por_dia, inc = dq.chequear_calidad(gr)                          # 2026-11-23 is in the registry
    g = inc[inc["fecha"] == date(2026, 11, 23)]
    assert g["codigo"].tolist() == ["GAP_EVENTO_CONOCIDO"] and g["severidad"].tolist() == ["INFO"]
    assert por_dia.loc[date(2026, 11, 23), "estado"] == "OK"
    pd.testing.assert_frame_equal(gr, antes)                        # G-07 never modifies the data
    _, inc = dq.chequear_calidad(gr, eventos_conocidos={})           # without the registry: WARN
    assert inc.loc[inc["fecha"] == date(2026, 11, 23), "codigo"].tolist() == ["GAP_OVERNIGHT"]


def test_limpieza_no_toca_un_gap_overnight_real():
    """D-037: the D-017 repair works within the day; a +33 % overnight gap stays in the prices."""
    from src.data import limpiar_ticks
    base = _barras(["2026-11-20", "2026-11-23"])
    gr = _escalar_dia(base, "2026-11-23", 1.33)
    limpio, reporte = limpiar_ticks(gr, 5.0, 2)
    assert reporte.empty
    pd.testing.assert_frame_equal(limpio[["open", "high", "low", "close"]], gr[["open", "high", "low", "close"]])
