"""Walk-forward (D-008a cumulative + D-008b 1-step): one fit per test day, filter, opening layer,
simulation and PIT / log-score rows.

Moved verbatim from the notebook's lib cell in G-01 (v3.8); see docs/decisions.md D-038."""
import numpy as np
import pandas as pd
from arch.univariate import EGARCH
from scipy import stats
from scipy.stats import norm

from .data import covariable_apertura, minuto_del_dia, parkinson, parkinson_cc, retornos_sin_gaps
from .models import (
    MEAN_K, NOMBRES_REG, NOMBRES_X, SPEC_PHASE0, ajustar, ajustar_apertura, ajustar_egarch_x,
    ajustar_regarch, calibrar_u_shape, calibrar_u_shape_param, desempaquetar, factor_apertura,
    filtro_egarch_x, filtro_regarch, g_apertura_medida, modelo_fijo, nombres_params)
from .simulate import innovaciones, simular_ohlc, simular_regarch, simular_trayectorias
from .evaluate import cdf_innov, log_score, log_score_mezcla, pit_empirico


# ---------------------------------------------------------------- walk-forward
def walk_forward(df_reg, spec=SPEC_PHASE0, n_train_dias=2, horizonte=30, origin_freq="15min",
                 n_sim=10_000, n_sub=20, u_metodo="resid", n_open=30, params_oracle=None, seed=42,
                 u_ventana="rolling", x_open=None, A_max=3.0, C_max=3.0, min_dias_x=5,
                 motor="arch", vol_x=None, solo_1step=False, origenes=None, sin_rango=False):
    """Walk-forward v3.7. Ajusta una vez por día de test (con los n_train_dias previos), filtra μ_t y
    σ_t hacia adelante con parámetros fijos (arch .fix()) y simula con `simular_trayectorias`.

    u_metodo: "resid" (capa de apertura paramétrica sobre residuos estandarizados — principal) ·
              "param" (2 parámetros sobre |r| crudos del training) · "libre" (v3.2) · None.
    u_ventana (solo "resid"): "rolling" = residuos de los n_train_dias del training (v3.3) ·
              "expanding" = residuos de TODOS los días anteriores al de test, filtrados con los
              parámetros de la ventana actual (v3.4, D-016).
    x_open (solo "resid"): covariable de apertura por día (`covariable_apertura`: "gap" = M-03,
              "rango", None). Entra en la amplitud: f_d(m) = 1 + (A + C·x_d)·exp(-B·(m-1)).
              Si x_d del día de test es NaN se usa la mediana del pool.
    motor (v3.5, M-04): "arch" = producción (arch, EGARCH con fallback a GARCH, D-004) ·
              "propio" = `ajustar_egarch_x` + `filtro_egarch_x` (siempre EGARCH, media cero).
              "regarch" (v3.6, M-04 full) = `ajustar_regarch` + `filtro_regarch` (Realized EGARCH
              con `parkinson_cc`); simula varios pasos con `simular_regarch` (D-028).
    vol_x (solo motor "propio"): "parkinson" = δ libre (EGARCH-X) · None = δ = 0 (control).
    sin_rango (v3.7, solo motor "regarch"): control `t-R0` de D-034 (κ = 0, varianza estimada solo con los
              retornos; ver `ajustar_regarch`).
    origenes (v3.6): minutos de origen de D-008a (por defecto 0, paso, … < 390 − horizonte); el gate de
              potencia de D-028 usa solo los orígenes de la regla.
    solo_1step: omite D-008a (sin simulación). Obligatorio con vol_x: simular varios pasos necesita
              rangos futuros, y el rango del bridge no es el rango observado (ver D-023).
    Devuelve (wf_a, wf_b, log):
      wf_a — D-008a: retorno acumulado ln(P_{o+h}/P_o), h=1..horizonte, orígenes cada origin_freq;
             PIT de close/high/low y log score multi-paso `ls_cum` (`log_score_mezcla`, v3.6).
      wf_b — D-008b: retorno 1-step en cada minuto; PIT exacto F((r - μ) / (σ f)) y log score `ls`.
      log  — una fila por día de test con estado, modelo, parámetros y capa de apertura.
    """
    if vol_x is not None and (motor != "propio" or not solo_1step):
        raise ValueError("vol_x requiere motor='propio' y solo_1step=True (D-023)")
    if motor in ("propio", "regarch") and spec["mean"] != "Zero":
        raise ValueError("los motores propios son de media cero (D-014)")
    if sin_rango and motor != "regarch":
        raise ValueError("sin_rango solo aplica al motor 'regarch' (D-034)")
    if motor == "regarch" and spec["dist"] != "t":
        raise ValueError("el Realized EGARCH se ajusta con t (D-028)")
    innov = spec["innov"]
    PK = parkinson(df_reg) if motor == "propio" else (parkinson_cc(df_reg) if motor == "regarch" else None)
    paso = int(pd.Timedelta(origin_freq).total_seconds() // 60)
    origenes = (np.arange(0, 390 - horizonte, paso) if origenes is None     # o + horizonte ≤ 389
                else np.asarray(origenes, int))
    hh = np.arange(1, horizonte + 1)
    days = sorted(set(df_reg.index.date))
    fechas = df_reg.index.date
    X = covariable_apertura(df_reg, x_open) if u_metodo == "resid" else None
    rng = np.random.default_rng(seed)
    filas_a, filas_b, log = [], [], []
    for i in range(n_train_dias, len(days)):
        d = days[i]
        dias_tr = days[i - n_train_dias:i]
        dias_u = days[:i] if (u_metodo == "resid" and u_ventana == "expanding") else dias_tr
        df_tr = df_reg[np.isin(fechas, dias_tr)]
        df_te = df_reg[fechas == d]
        df_hist = df_reg[np.isin(fechas, list(dias_u) + [d])]     # filtro: pool U-shape ∪ test
        ent = {"dia": d, "estado": "ok", "modelo": None, "n_warn": 0}
        if len(df_tr) < 300 or len(df_te) < horizonte + 1:
            ent["estado"] = "datos insuficientes"
            log.append(ent)
            continue
        ret_tr = retornos_sin_gaps(df_tr["close"])
        try:
            if motor == "propio":
                fx_ = ajustar_egarch_x(ret_tr, PK.reindex(ret_tr.index), spec["dist"],
                                       usa_x=vol_x is not None)
                nombre, nw, params = fx_["nombre"], fx_["n_warn"], fx_["params"]
                ent.update(loglik=fx_["loglik"], loglik_arch=fx_["loglik_arch"], opt_ok=fx_["ok"],
                           **{f"se_{k}": v for k, v in fx_["se"].items()})
            elif motor == "regarch":
                fx_ = ajustar_regarch(ret_tr, PK.reindex(ret_tr.index).to_numpy(),
                                      minuto_del_dia(ret_tr.index), spec["dist"], n_open, sin_rango)
                nombre, nw, params = fx_["nombre"], fx_["n_warn"], fx_["params"]
                ent.update(loglik=fx_["loglik"], loglik_r=fx_["loglik_r"], loglik_x=fx_["loglik_x"],
                           loglik_arch=fx_["loglik_arch"], opt_ok=fx_["ok"], frac_medido=fx_["frac_medido"],
                           **{f"se_{k}": v for k, v in fx_["se"].items()})
            elif params_oracle is None:
                res, nombre, nw = ajustar(ret_tr, spec)
                params = res.params.to_numpy()
                k_m = MEAN_K[spec["mean"]]
                ent.update(loglik=float(res.loglikelihood),
                           **{f"pval_{nm}": float(pv) for nm, pv in
                              zip(nombres_params(nombre, spec)[:k_m], res.pvalues.to_numpy()[:k_m])})
            else:
                nombre, nw = "EGARCH(1,1) [oráculo]", 0
                params = np.asarray(params_oracle, dtype=float)
        except Exception as e:
            ent["estado"] = f"fit falló: {type(e).__name__}"
            log.append(ent)
            continue
        ret_all = retornos_sin_gaps(df_hist["close"])
        if motor == "propio":
            p = {"c": 0.0, "phi": 0.0, "vol": params[:4], "delta": float(params[4]),
                 "nu": float(params[5]) if spec["dist"] == "t" else None}
            s2_ = filtro_egarch_x(ret_all.to_numpy(), PK.reindex(ret_all.index).to_numpy(),
                                  params[:5], EGARCH(1, 1, 1).backcast(ret_all.to_numpy()))
            sig_all = np.sqrt(s2_)
            resid_all = ret_all.to_numpy(float)
        elif motor == "regarch":
            p = {"c": 0.0, "phi": 0.0, "vol": params[:10], "nu": float(params[10])}
            h_, _, _ = filtro_regarch(ret_all.to_numpy(), PK.reindex(ret_all.index).to_numpy(),
                                      g_apertura_medida(minuto_del_dia(ret_all.index), n_open), params[:10],
                                      EGARCH(1, 1, 1).backcast(ret_all.to_numpy()))
            sig_all = np.sqrt(h_)
            resid_all = ret_all.to_numpy(float)
        else:
            p = desempaquetar(params, nombre, spec)
            fx = modelo_fijo(ret_all, nombre, params, spec)
            sig_all = np.asarray(fx.conditional_volatility, dtype=float)
            resid_all = np.asarray(fx.resid, dtype=float)
        m_all = minuto_del_dia(ret_all.index)
        f_all = ret_all.index.date
        es_te = f_all == d
        es_tr = np.isin(f_all, dias_tr)
        es_u = np.isin(f_all, dias_u)
        x_all = X.reindex(f_all).to_numpy(float) if X is not None else np.zeros(len(f_all))

        if u_metodo == "resid":                 # solo residuos de días anteriores (sin look-ahead)
            op = ajustar_apertura(np.abs(resid_all / sig_all)[es_u], m_all[es_u],
                                  x_all[es_u] if X is not None else None, n_open, n_train_dias,
                                  A_max=A_max, C_max=C_max, min_dias_x=min_dias_x)
            x_pool = x_all[es_u & (m_all == 1)]
            x_fill = float(np.nanmedian(x_pool)) if np.isfinite(x_pool).any() else 0.0
            x_all = np.where(es_te & ~np.isfinite(x_all), x_fill, x_all)
        elif u_metodo == "param":
            f_, nd_, A_, B_ = calibrar_u_shape_param(df_tr, horizonte=n_open)
            op = {"tabla": f_, "A": A_, "B": B_, "C": np.nan, "n_def": nd_}
        elif u_metodo == "libre":
            f_, nd_ = calibrar_u_shape(df_tr, horizonte=n_open)
            op = {"tabla": f_, "A": np.nan, "B": np.nan, "C": np.nan, "n_def": nd_}
        else:
            op = {"tabla": np.ones(n_open), "A": np.nan, "B": np.nan, "C": np.nan, "n_def": 0}
        x_d = float(x_all[es_te][0]) if es_te.any() else np.nan
        f_te_1 = factor_apertura(np.arange(1, n_open + 1), x_d, op, n_open)   # factor del día de test
        sigma_c = float(ret_tr.std())                       # benchmark E-05a (pct)
        z_all = resid_all / (sig_all * factor_apertura(m_all, x_all, op, n_open))
        z_tr = z_all[es_tr][10:]
        pool = np.sort(z_tr[np.isfinite(z_tr)])             # FHS: residuos del training
        ent.update(modelo=nombre, n_warn=nw, sigma_const=sigma_c, u_default=op["n_def"],
                   A=op["A"], B=op["B"], C=op.get("C", np.nan), x_dia=x_d,
                   n_dias_u=len(dias_u), n_dias_x=op.get("n_dias_x", 0),
                   z_train_std=float(pool.std()), z_train_kurt=float(stats.kurtosis(pool)),
                   **dict(zip(NOMBRES_X + ["nu"] if motor == "propio" else
                              NOMBRES_REG + ["nu"] if motor == "regarch" else nombres_params(nombre, spec),
                              params)),
                   **{f"f{j + 1}": v for j, v in enumerate(f_te_1[:5])})

        # ---------------- D-008b: 1-step, origen cada minuto (I-02b)
        r_te = ret_all.to_numpy()[es_te]
        m_te = m_all[es_te]
        sig_te = sig_all[es_te] * factor_apertura(m_te, x_d, op, n_open)
        mu_te = r_te - resid_all[es_te]
        filas_b.append(pd.DataFrame({
            "dia": d, "ts": ret_all.index[es_te], "m": m_te, "real": r_te,
            "mu": mu_te, "sigma": sig_te,
            "f": factor_apertura(m_te, x_d, op, n_open), "x": x_d,
            "u": cdf_innov(z_all[es_te], innov, p["nu"], pool),
            "ls": log_score(r_te, mu_te, sig_te, innov, p["nu"]),
            "u_bench": norm.cdf(r_te / sigma_c)}))
        if solo_1step:
            log.append(ent)
            continue

        # ---------------- D-008a: acumulado, orígenes cada origin_freq (I-02a, I-05)
        pos_de_ts = pd.Series(np.arange(len(ret_all)), index=ret_all.index)
        m_bar = minuto_del_dia(df_te.index)
        close_m = pd.Series(df_te["close"].to_numpy(), index=m_bar)
        high_m = pd.Series(df_te["high"].to_numpy(), index=m_bar)
        low_m = pd.Series(df_te["low"].to_numpy(), index=m_bar)
        ts_m = pd.Series(df_te.index, index=m_bar)
        for o in origenes:
            obj = o + hh
            if o not in close_m.index or not np.isin(obj, close_m.index).all():
                continue
            ts_1 = ts_m.loc[o + 1]
            if ts_1 not in pos_de_ts.index:                 # el primer paso cruza un gap
                continue
            pos = int(pos_de_ts.loc[ts_1])
            f_h = factor_apertura(obj, x_d, op, n_open)
            e = innovaciones(innov, (horizonte, n_sim), rng, p["nu"], pool)
            if motor == "regarch":
                eps_u = rng.standard_normal((horizonte, n_sim))
                r_sim, s_sim = simular_regarch(params, 2.0 * np.log(sig_all[pos]), f_h,
                                               g_apertura_medida(obj, n_open), e, eps_u)
            else:
                r_sim, s_sim = simular_trayectorias(nombre, p, sig_all[pos] ** 2,
                                                    ret_all.iloc[pos - 1], f_h, e)
            esc = s_sim * f_h[:, None]                                           # escala del paso h (%)
            loc = np.cumsum(r_sim, axis=0) - esc * e                             # R_{h-1} + μ_h (%)
            ret_steps = r_sim / 100.0                                            # (H, n)
            vol_steps = s_sim * f_h[:, None] / 100.0                             # σ × f — I-03
            S0 = float(close_m.loc[o])
            ohlc = simular_ohlc(S0, ret_steps, vol_steps, n_sub, rng)
            cum_sim = np.cumsum(ret_steps, axis=0).T                             # I-02a
            r_cum = np.log(close_m.loc[obj].to_numpy() / S0)
            filas_a.append(pd.DataFrame({
                "dia": d, "origen": ts_m.loc[o], "o": o, "h": hh, "m": obj, "real_cum": r_cum,
                "u_close": pit_empirico(cum_sim, r_cum),
                "u_high": pit_empirico(ohlc["high"], high_m.loc[obj].to_numpy()),
                "u_low": pit_empirico(ohlc["low"], low_m.loc[obj].to_numpy()),
                "ls_cum": log_score_mezcla(100.0 * r_cum, loc, esc, innov, p["nu"]),
                "u_bench": norm.cdf(r_cum / (sigma_c / 100.0 * np.sqrt(hh)))}))
            del ohlc, loc, esc
        log.append(ent)
    wf_a = pd.concat(filas_a, ignore_index=True) if filas_a else pd.DataFrame()
    wf_b = pd.concat(filas_b, ignore_index=True) if filas_b else pd.DataFrame()
    return wf_a, wf_b, pd.DataFrame(log)
