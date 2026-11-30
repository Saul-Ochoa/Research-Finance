"""Volatility models: the arch EGARCH/GARCH wrappers (D-004, D-014), the parametric opening layer
(D-012, D-015, D-016), the Parkinson EGARCH-X (D-023) and the Realized EGARCH (D-028, D-034).

Moved verbatim from the notebook's lib cell in G-01 (v3.8); see docs/decisions.md D-038."""
import warnings

import numpy as np
import pandas as pd
from arch import arch_model
from arch.univariate import EGARCH
from scipy.optimize import least_squares

from .data import CUATRO_LN2, minuto_del_dia


SQRT2_OV_PI = np.sqrt(2.0 / np.pi)  # E|e| gaussiano: constante de la recursión EGARCH de arch


# Especificación del modelo (M-02). mean ∈ {Zero, Constant, AR}; dist = distribución del FIT;
# innov = de dónde salen las innovaciones al simular / evaluar el PIT:
#   "normal" → N(0,1) · "t" → t estandarizada (ν estimado) · "fhs" → bootstrap de los residuos
#   estandarizados del training (Filtered Historical Simulation, fit por QML gaussiano)
SPEC_PHASE0 = {"mean": "Zero", "dist": "normal", "innov": "normal"}


MEAN_K = {"Zero": 0, "Constant": 1, "AR": 2}


# ---------------------------------------------------------------- U-shape (I-01, I-03, R-08)
def u_shape_default(horizonte):
    """Default dinámico: linspace(2.0, 1.0) en los primeros min(horizonte, 10) minutos, 1.0 después."""
    f = np.ones(horizonte)
    k = min(horizonte, 10)
    f[:k] = np.linspace(2.0, 1.0, k)
    return f


def _abs_ret_por_minuto(df_reg):
    close = df_reg["close"]
    gaps = close.index.to_series().diff().dt.total_seconds() / 60
    abs_ret = (np.log(close / close.shift(1)).abs() * 100)[(gaps <= 5).to_numpy()].dropna()
    return abs_ret, minuto_del_dia(abs_ret.index)


def calibrar_u_shape(df_reg, horizonte=30, min_dias=2):
    """[v3.2, 'libre'] Factor de VOLATILIDAD σ_m/σ̄ (= mean|r|_m / mean|r|), un valor por minuto.

    Devuelve (factores, n_minutos_con_default). len(factores) == horizonte siempre.
    """
    default = u_shape_default(horizonte)
    abs_ret, m = _abs_ret_por_minuto(df_reg)
    if len(abs_ret) < 100:
        return np.clip(default, 1.0, 4.0), horizonte
    overall = abs_ret.mean()
    sel = np.isin(m, np.arange(1, horizonte + 1))
    g = (pd.DataFrame({"m": m[sel], "v": abs_ret.to_numpy()[sel]})
         .groupby("m")["v"].agg(["mean", "count"]))
    g = g[g["count"] >= min_dias]
    f = default.copy()
    f[g.index.to_numpy() - 1] = g["mean"].to_numpy() / overall
    return np.clip(f, 1.0, 4.0), horizonte - len(g)


def u_shape_param(A, B, horizonte):
    """f(m) = 1 + A·exp(-B·(m-1)), m = 1..horizonte."""
    return 1.0 + A * np.exp(-B * (np.arange(1, horizonte + 1) - 1))


def ajustar_apertura(abs_z, m, x=None, horizonte=30, min_dias=2, A_max=3.0, B_bounds=(0.01, 3.0),
                     C_max=3.0, min_dias_x=5):
    """[v3.4] Capa de apertura f_d(m) = 1 + (A + C·x_d)·exp(-B·(m-1)), m = 1..horizonte (f = 1 después).
    LS de |z_{d,m}| / mean|z| (media sobre TODOS los minutos del pool) con todas las obs día×minuto.
    x: covariable por observación (la del día, `covariable_apertura`) o None → C = 0 (= D-012).
    C ∈ [0, C_max] (un gap mayor no puede bajar la varianza) y solo se estima si el pool tiene
    ≥ min_dias_x días con x finito; si no, C = 0 y A, B se ajustan con todos los días.
    Devuelve dict(A, B, C, n_def, n_dias_x); sin datos suficientes → default (A = B = C = nan)."""
    out = {"A": np.nan, "B": np.nan, "C": np.nan, "n_def": horizonte, "n_dias_x": 0}
    abs_z, m = np.asarray(abs_z, float), np.asarray(m, int)
    x = np.full(len(m), np.nan) if x is None else np.asarray(x, float)
    ok = np.isfinite(abs_z)
    abs_z, m, x = abs_z[ok], m[ok], x[ok]
    sel = np.isin(m, np.arange(1, horizonte + 1))
    # el ajuste paramétrico no necesita todos los minutos cubiertos (p. ej. el AR(1) descarta el
    # primer retorno del training): basta con ≥ 90 % de las min_dias × horizonte obs. esperadas
    if len(abs_z) < 100 or (m > horizonte).sum() < 50 or sel.sum() < 0.9 * min_dias * horizonte:
        return out
    n_dias_x = int(np.isfinite(x[sel & (m == m[sel].min())]).sum())   # días con x (1 obs/día en el 1er minuto)
    usa_x = n_dias_x >= min_dias_x
    if usa_x:
        sel = sel & np.isfinite(x)
    y = abs_z[sel] / abs_z.mean()
    mm = m[sel] - 1.0
    if usa_x:
        xx = x[sel]
        sol = least_squares(lambda th: 1.0 + (th[0] + th[2] * xx) * np.exp(-th[1] * mm) - y,
                            x0=[min(1.0, A_max / 2), 0.2, 0.0], max_nfev=5000,
                            bounds=([0.0, B_bounds[0], 0.0], [A_max, B_bounds[1], C_max]))
    else:                                   # 2 parámetros: idéntico a v3.3 (D-012)
        sol = least_squares(lambda th: 1.0 + th[0] * np.exp(-th[1] * mm) - y, x0=[1.0, 0.2],
                            bounds=([0.0, B_bounds[0]], [A_max, B_bounds[1]]))
    if not sol.success:
        return out
    A, B = map(float, sol.x[:2])
    return {"A": A, "B": B, "C": float(sol.x[2]) if usa_x else 0.0, "n_def": 0, "n_dias_x": n_dias_x}


def factor_apertura(m, x, op, horizonte):
    """Factor de vol f_d(m) por observación. op: dict de `ajustar_apertura` (paramétrico) o
    {'tabla': f} (libre / default / sin U-shape). x: covariable del día de cada obs (o escalar)."""
    m = np.asarray(m, dtype=int)
    if "tabla" in op or not np.isfinite(op["A"]):
        return factor_por_minuto(m, op.get("tabla", np.clip(u_shape_default(horizonte), 1.0, 4.0)))
    x = np.nan_to_num(np.broadcast_to(np.asarray(x, float), m.shape), nan=0.0)
    out = np.ones(m.shape)
    ok = (m >= 1) & (m <= horizonte)
    out[ok] = 1.0 + (op["A"] + op["C"] * x[ok]) * np.exp(-op["B"] * (m[ok] - 1))
    return out


def _ajustar_decaimiento(abs_x, m, horizonte, min_dias, A_max, B_bounds):
    """[v3.3] Caso C = 0 de `ajustar_apertura`: f(m) = 1 + A·exp(-B·(m-1)). Devuelve (f, n_def, A, B)."""
    op = ajustar_apertura(abs_x, m, None, horizonte, min_dias, A_max, B_bounds)
    if not np.isfinite(op["A"]):
        return np.clip(u_shape_default(horizonte), 1.0, 4.0), horizonte, np.nan, np.nan
    return u_shape_param(op["A"], op["B"], horizonte), 0, op["A"], op["B"]


def calibrar_u_shape_param(df_reg, horizonte=30, min_dias=2, A_max=3.0, B_bounds=(0.01, 3.0)):
    """[v3.3, R-08, sensibilidad] U-shape paramétrico f(m) = 1 + A·exp(-B·(m-1)) sobre |r| crudos:
    mismo objetivo que `calibrar_u_shape` (mean|r|_m / mean|r|), 2 parámetros en vez de 30.
    A ∈ [0, A_max] ⇒ f ∈ [1, 1 + A_max] (= el clip [1, 4] de D-005).
    Devuelve (factores, n_minutos_con_default, A, B). Sin datos suficientes → default (A = B = nan)."""
    abs_ret, m = _abs_ret_por_minuto(df_reg)
    return _ajustar_decaimiento(abs_ret.to_numpy(), m, horizonte, min_dias, A_max, B_bounds)


def calibrar_u_shape_resid(z, m, horizonte=30, min_dias=2, A_max=3.0, B_bounds=(0.01, 3.0)):
    """[v3.3, R-08, principal] Mismo decaimiento de 2 parámetros, pero sobre los residuos
    estandarizados del filtro z = ε/σ del TRAINING: estima la estacionalidad que el filtro GARCH
    NO absorbe. Sobre |r| crudos el factor cuenta dos veces la apertura, porque σ_t ya sube con
    los shocks grandes de 09:31-09:40 (ver F-010)."""
    return _ajustar_decaimiento(np.abs(np.asarray(z, float)), m, horizonte, min_dias, A_max, B_bounds)


def factor_por_minuto(m, f):
    """Factor de vol para minutos-del-día m: f[m-1] si 1 ≤ m ≤ len(f), si no 1.0 (solo apertura)."""
    m = np.asarray(m, dtype=int)
    out = np.ones(m.shape)
    ok = (m >= 1) & (m <= len(f))
    out[ok] = np.asarray(f)[m[ok] - 1]
    return out


# ---------------------------------------------------------------- modelo (M-02)
def _spec(nombre):
    if nombre.startswith("EGARCH"):
        return dict(vol="EGARCH", p=1, o=1, q=1)
    return dict(vol="GARCH", p=1, o=0, q=1)


def _arch_kw(spec):
    kw = dict(mean=spec["mean"], dist=spec["dist"])
    if spec["mean"] == "AR":
        kw["lags"] = 1
    return kw


def nombres_params(nombre, spec):
    """Nombres posicionales (arch llama al lag AR '<serie>[1]')."""
    media = ["mu", "phi"][:MEAN_K[spec["mean"]]]
    vol = ["omega", "alpha", "gamma", "beta"] if nombre.startswith("EGARCH") else ["omega", "alpha", "beta"]
    return media + vol + (["nu"] if spec["dist"] == "t" else [])


def desempaquetar(params, nombre, spec):
    """params (posicionales, orden de arch) → dict(c, phi, vol, nu)."""
    p = np.asarray(params, dtype=float)
    k = MEAN_K[spec["mean"]]
    nv = 4 if nombre.startswith("EGARCH") else 3
    return {"c": p[0] if k >= 1 else 0.0, "phi": p[1] if k == 2 else 0.0,
            "vol": p[k:k + nv], "nu": float(p[k + nv]) if spec["dist"] == "t" else None}


def ajustar(returns, spec=SPEC_PHASE0, forzar_egarch=False):
    """EGARCH(1,1) con fallback a GARCH(1,1) (regla de signo de D-004), media y distribución según
    `spec`. Devuelve (res, nombre, n_warnings_capturados)."""
    kw = _arch_kw(spec)
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            r = arch_model(returns, **kw, **_spec("EGARCH")).fit(disp="off", cov_type="robust")
            pr = desempaquetar(r.params, "EGARCH", spec)["vol"]
            a, g = float(pr[1]), float(pr[2])
            if np.isfinite(a) and np.isfinite(g) and a > 0 and g < 0:
                return r, "EGARCH(1,1)", len(w)
            if forzar_egarch:
                return r, "EGARCH(1,1) [forzado]", len(w)
        except Exception:
            if forzar_egarch:
                raise
        r = arch_model(returns, **kw, **_spec("GARCH")).fit(disp="off", cov_type="robust")
        return r, "GARCH(1,1)", len(w)


def modelo_fijo(returns, nombre, params, spec=SPEC_PHASE0):
    """Modelo con parámetros fijos (sin re-estimar) para filtrar μ_t y σ_t hacia adelante."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return arch_model(returns, **_arch_kw(spec), **_spec(nombre)).fix(np.asarray(params, float))


LNSIGMA2_MAX = float(np.log(np.finfo(float).max) - 0.1)      # el mismo tope que arch


LNSIGMA2_MIN = -46.0                                          # σ² ≈ 1e-20 %²: piso numérico del optimizador


NOMBRES_X = ["omega", "alpha", "gamma", "beta", "delta"]


def filtro_egarch_x(r, P, vol, backcast):
    """[v3.5, M-04] Filtro EGARCH-X(1,1,1) de media cero con el rango de Parkinson:

        ln σ²_t = ω + α(|e_{t-1}| − √(2/π)) + γ·e_{t-1} + β·ln σ²_{t-1} + δ·x_{t-1}
        e_t = r_t / σ_t,   x_t = ln(P_t / σ²_t)

    x_t es el rango de la barra t relativo a la varianza que el filtro esperaba: es estacionario aunque
    σ²_t no lo sea, así que la persistencia sigue siendo β. P_t = NaN (rango cero) → x_t = 0.
    vol = (ω, α, γ, β, δ). Con δ = 0 es la recursión de arch (`egarch_recursion`, t = 0:
    ln σ²_0 = ω + β·backcast) sin sus var_bounds (solo un piso numérico, ln σ² ≥ −46, que el optimizador
    puede tocar en regiones absurdas); tests/test_realized.py lo fija a 1e-9.
    r y P alineados (P_t = rango de la barra cuyo close define r_t). Devuelve σ² (n,)."""
    from math import exp, log, sqrt, isfinite
    w, a, g, b, d = (float(v) for v in vol)
    rr = np.asarray(r, float).tolist()
    lp = np.log(np.asarray(P, float)).tolist()
    n = len(rr)
    s2 = np.empty(n)
    ln_s2 = w + b * float(backcast)
    for t in range(n):
        if t:
            ln_s2 = w + a * (abs_e - SQRT2_OV_PI) + g * e + b * ln_s2 + d * x
        if ln_s2 > LNSIGMA2_MAX:
            ln_s2 = LNSIGMA2_MAX
        elif ln_s2 < LNSIGMA2_MIN:
            ln_s2 = LNSIGMA2_MIN
        v = exp(ln_s2)
        s2[t] = v
        e = rr[t] / sqrt(v)
        abs_e = abs(e)
        x = lp[t] - ln_s2 if isfinite(lp[t]) else 0.0
    return s2


def loglik_obs(r, s2, dist, nu=None):
    """Log-verosimilitud por observación con media cero (misma fórmula que arch Normal / StudentsT)."""
    r, s2 = np.asarray(r, float), np.asarray(s2, float)
    if dist == "t":
        from scipy.special import gammaln
        c = gammaln((nu + 1) / 2) - gammaln(nu / 2) - 0.5 * np.log(np.pi * (nu - 2))
        return c - 0.5 * np.log(s2) - (nu + 1) / 2 * np.log1p(r ** 2 / (s2 * (nu - 2)))
    return -0.5 * (np.log(2 * np.pi) + np.log(s2) + r ** 2 / s2)


def ajustar_egarch_x(returns, P, dist="t", usa_x=True):
    """[v3.5, M-04] MLE propio del EGARCH-X(1,1,1) de media cero (δ libre) o del EGARCH(1,1,1) (δ = 0,
    control con el mismo optimizador). Siempre EGARCH: no hay fallback a GARCH. En su lugar, la
    restricción α ≥ |γ| (impacto de noticias α|e| + γe ≥ 0 en ambas direcciones). Sin ella, el MLE con
    el rango elige α < 0, y entonces un shock grande baja σ, lo que agranda |e| y vuelve a bajar σ: el
    filtro colapsa fuera de la ventana de estimación (encontrado en el gate sintético, D-023).
    Y δ ∈ [0, 1.5] con β − δ > −1: el filtro es ln σ²_{t+1} = … + (β − δ)·ln σ²_t + δ·ln P_t, así que
    con δ < 0 el coeficiente efectivo β − δ pasa de 1 y σ diverge (también visto en el gate). δ ≥ 0
    es además la condición económica: un rango mayor no puede bajar la varianza (como C ≥ 0, D-015).
    Arranques: el fit de arch (EGARCH, misma dist) proyectado a α ≥ |γ|, con δ = 0 y, con δ libre,
    otro con la mitad de α pasada a δ. SLSQP sobre −loglik medio. Errores estándar robustos
    (sandwich) numéricos; no son válidos para un parámetro sobre la restricción.
    Devuelve dict(params (ω, α, γ, β, δ[, ν]), nombres, loglik, se, nombre, n_warn, ok)."""
    from scipy.optimize import minimize
    from statsmodels.tools.numdiff import approx_hess3
    r = np.asarray(returns, float)
    P = np.asarray(P, float)
    bc = EGARCH(1, 1, 1).backcast(r)
    k_t = dist == "t"
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        base = arch_model(r, mean="Zero", vol="EGARCH", p=1, o=1, q=1, dist=dist).fit(disp="off")
    b0 = np.asarray(base.params, float)                       # ω, α, γ, β[, ν]
    nu0 = [float(b0[4])] if k_t else []

    def full(th):                                            # θ libre → (ω, α, γ, β, δ[, ν])
        return np.r_[th[:4], th[4] if usa_x else 0.0, th[-1] if k_t else []]

    def ll_vec(th):
        q = full(th)
        s2 = filtro_egarch_x(r, P, q[:5], bc)
        with np.errstate(all="ignore"):                      # regiones absurdas → no finito → 1e6
            return loglik_obs(r, s2, dist, q[5] if k_t else None)

    def obj(th):
        v = ll_vec(th)
        return -v.mean() if np.all(np.isfinite(v)) else 1e6

    lim = [(-10, 10), (0, 3), (-1, 1), (-0.9999, 0.9999)] + ([(0, 1.5)] if usa_x else []) \
        + ([(2.05, 200)] if k_t else [])
    restr = [{"type": "ineq", "fun": lambda th: th[1] - th[2]},       # α ≥ γ
             {"type": "ineq", "fun": lambda th: th[1] + th[2]}]       # α ≥ −γ
    if usa_x:                                                         # |β − δ| < 1 (con δ ≥ 0, β < 1)
        restr.append({"type": "ineq", "fun": lambda th: th[3] - th[4] + 0.9999})
    a0 = max(float(b0[1]), abs(float(b0[2])))
    starts = [np.r_[b0[0], a0, b0[2], b0[3], [0.0] if usa_x else [], nu0]]
    if usa_x:
        starts.append(np.r_[b0[0], max(a0 / 2, abs(b0[2])), b0[2], b0[3], max(a0 / 2, 0.05), nu0])
    best = None
    for s in starts:
        s = np.clip(s, [lo for lo, _ in lim], [hi for _, hi in lim])
        sol = minimize(obj, s, method="SLSQP", bounds=lim, constraints=restr,
                       options={"maxiter": 1000, "ftol": 1e-10})
        if best is None or sol.fun < best.fun:
            best = sol
    th = best.x
    names = NOMBRES_X[:4] + (["delta"] if usa_x else []) + (["nu"] if k_t else [])
    try:                                                     # sandwich: H⁻¹ (S'S) H⁻¹
        Hm = approx_hess3(th, lambda t_: ll_vec(t_).sum())
        hstep = 1e-5 * np.maximum(np.abs(th), 1e-2)
        S = np.column_stack([(ll_vec(th + np.eye(len(th))[j] * hstep[j])
                              - ll_vec(th - np.eye(len(th))[j] * hstep[j])) / (2 * hstep[j])
                             for j in range(len(th))])
        Hi = np.linalg.inv(Hm)
        se = np.sqrt(np.clip(np.diag(Hi @ (S.T @ S) @ Hi), 0, np.inf))
    except Exception:
        se = np.full(len(th), np.nan)
    return {"params": full(th), "nombres": names, "loglik": float(-best.fun * len(r)),
            "loglik_arch": float(base.loglikelihood), "se": dict(zip(names, se)),
            "nombre": "EGARCH-X(1,1)" if usa_x else "EGARCH(1,1) [propio]",
            "n_warn": len(w), "ok": bool(best.success)}


# ---------------------------------------------------------------- M-04 full: Realized EGARCH (v3.6, D-028)
NOMBRES_REG = ["omega", "alpha", "gamma", "beta", "kappa", "xi", "phi", "delta", "lam", "sigma_u"]


B_MEDIDA = 0.30          # decaimiento fijo del término de apertura de la ecuación de medida (= B mediano de RUN-005)


def g_apertura_medida(m, n_open=30, B=B_MEDIDA):
    """Forma fija del exceso de rango de la apertura en la ecuación de medida: exp(−B(m−1)) en 1..n_open."""
    m = np.asarray(m, float)
    return np.where((m >= 1) & (m <= n_open), np.exp(-B * (m - 1)), 0.0)


def filtro_regarch(r, P, g, par, backcast):
    """[v3.6, M-04 full] Filtro del Realized EGARCH(1,1) de media cero (Hansen & Huang 2016, con la
    función de medida en logaritmos):

        r_t = √h_t · e_t
        ln h_t = ω + β ln h_{t-1} + α(|e_{t-1}| − √(2/π)) + γ e_{t-1} + κ u_{t-1}          (varianza)
        ln P_t = ξ + φ ln h_t + δ ln(1 + e_t²) + λ g(m_t) + u_t,   u_t ~ N(0, σ_u²)      (medida)

    e_t es el shock crudo (con la estacionalidad de la apertura, como en el filtro de producción) y P_t
    el rango de Parkinson de la barra t. P_t = NaN (rango cero) → u_t = 0 (sin información) y la barra
    no entra en la verosimilitud de la medida. Con κ = 0 la parte de varianza es exactamente el EGARCH
    de arch. par = (ω, α, γ, β, κ, ξ, φ, δ, λ, σ_u). Devuelve (h (n,), u (n,), medido (n,) bool)."""
    from math import exp, log, sqrt, isfinite, log1p
    w, a, gm, b, k, xi, ph, dl, lam = (float(v) for v in par[:9])
    rr = np.asarray(r, float).tolist()
    lp = np.log(np.asarray(P, float)).tolist()
    gg = np.asarray(g, float).tolist()
    n = len(rr)
    h = np.empty(n)
    uu = np.zeros(n)
    ln_h = w + b * float(backcast)
    e = abs_e = u = 0.0
    for t in range(n):
        if t:
            ln_h = w + b * ln_h + a * (abs_e - SQRT2_OV_PI) + gm * e + k * u
        if ln_h > LNSIGMA2_MAX:
            ln_h = LNSIGMA2_MAX
        elif ln_h < LNSIGMA2_MIN:
            ln_h = LNSIGMA2_MIN
        v = exp(ln_h)
        h[t] = v
        e = rr[t] / sqrt(v)
        abs_e = abs(e)
        if isfinite(lp[t]):
            u = lp[t] - xi - ph * ln_h - dl * log1p(e * e) - lam * gg[t]
        else:
            u = 0.0
        uu[t] = u
    return h, uu, np.isfinite(np.asarray(lp))


def loglik_regarch(r, h, u, medido, nu, sigma_u, dist="t"):
    """(ℓ_r por obs, ℓ_x por obs) — la de la medida es 0 en las barras sin rango."""
    lr = loglik_obs(r, h, dist, nu)
    lx = np.where(medido, -0.5 * (np.log(2 * np.pi) + 2 * np.log(sigma_u) + (u / sigma_u) ** 2), 0.0)
    return lr, lx


def ajustar_regarch(returns, P, m, dist="t", n_open=30, sin_rango=False):
    """[v3.6, M-04 full] MLE conjunto (retornos + medida) del Realized EGARCH de `filtro_regarch`.
    Restricciones (D-028):
      α ≥ |γ|          impacto de noticias del retorno ≥ 0 en las trayectorias simuladas (D-023)
      κ ∈ [0, 1.5]     una sorpresa de rango mayor no baja la varianza (como δ ≥ 0 en D-023)
      0 ≤ δ ≤ φ        con el rango observado, si h → 0 entonces u → +∞ y κu devuelve h hacia arriba:
                       el filtro no puede colapsar (el modo de falla del EGARCH-X sin restricciones)
      β − κφ > −1      persistencia efectiva del filtro con el rango observado
    En forma reducida (rango observado) el impacto del retorno es α(|e|−c) − κδ ln(1+e²) + γe: puede
    ser negativo para |e| moderados aunque α ≥ |γ|, que es lo que pedía el EGARCH-X (F-015).
    Arranques: (1) EGARCH-t de arch proyectado a α ≥ |γ| con κ = 0 y la medida por MCO (= el MLE con
    κ = 0, porque las dos partes se separan); (2) el mismo con κ = 0.15. SLSQP sobre −ℓ medio.
    sin_rango (v3.7, D-034, control `t-R0`): κ = 0 y la varianza se estima SOLO con la verosimilitud de los
    retornos (con κ = 0 la medida igual informa ω, α, β a través de φ ln h y e = r/√h, así que fijar κ no
    basta). Es el EGARCH-t propio con α ≥ |γ| y sin fallback a GARCH, con el mismo filtro y simulador que
    `t-REG`; la medida se estima después por MCO dado h (solo para el log, no entra al pronóstico).
    Devuelve dict(params (10 + ν), nombres, loglik, loglik_r, loglik_x, se, ok, n_warn, frac_medido)."""
    from scipy.optimize import minimize
    from statsmodels.tools.numdiff import approx_hess3
    r = np.asarray(returns, float)
    P = np.asarray(P, float)
    g = g_apertura_medida(m, n_open)
    bc = EGARCH(1, 1, 1).backcast(r)
    k_t = dist == "t"
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        base = arch_model(r, mean="Zero", vol="EGARCH", p=1, o=1, q=1, dist=dist).fit(disp="off")
    b0 = np.asarray(base.params, float)
    a0 = max(float(b0[1]), abs(float(b0[2])))
    vol0 = np.r_[b0[0], a0, b0[2], b0[3]]
    nu0 = float(b0[4]) if k_t else None
    # medida por MCO con el filtro de κ = 0
    h0, _, med = filtro_regarch(r, P, g, np.r_[vol0, 0.0, 0, 0, 0, 0, 1.0], bc)
    e0 = r / np.sqrt(h0)
    Xm = np.column_stack([np.ones(len(r)), np.log(h0), np.log1p(e0 ** 2), g])[med]
    coef, *_ = np.linalg.lstsq(Xm, np.log(P[med]), rcond=None)
    xi0, ph0, dl0, lam0 = (float(c) for c in coef)
    ph0 = float(np.clip(ph0, 0.05, 2.9))
    dl0 = float(np.clip(dl0, 0.0, ph0))
    res0 = np.log(P[med]) - Xm @ np.r_[xi0, ph0, dl0, lam0]
    su0 = float(max(res0.std(), 0.05))

    def full(th):
        return np.r_[th[:10], th[10] if k_t else []]

    def ll_parts(th):
        q = full(th)
        h, u, md = filtro_regarch(r, P, g, q[:10], bc)
        with np.errstate(all="ignore"):
            return loglik_regarch(r, h, u, md, q[10] if k_t else None, q[9], dist)

    def ll_vec(th):
        lr, lx = ll_parts(th)
        return lr if sin_rango else lr + lx

    def obj(th):
        v = ll_vec(th)
        return -v.mean() if np.all(np.isfinite(v)) else 1e6

    lim = [(-10, 10), (0, 3), (-1, 1), (-0.9999, 0.9999), (0, 1.5), (-10, 10), (0, 3), (0, 3), (-10, 10),
           (0.01, 5)] + ([(2.05, 200)] if k_t else [])
    if sin_rango:
        lim[4] = (0.0, 0.0)
    restr = [{"type": "ineq", "fun": lambda th: th[1] - th[2]},            # α ≥ γ
             {"type": "ineq", "fun": lambda th: th[1] + th[2]},            # α ≥ −γ
             {"type": "ineq", "fun": lambda th: th[6] - th[7]},            # φ ≥ δ
             {"type": "ineq", "fun": lambda th: th[3] - th[4] * th[6] + 0.9999}]   # β − κφ > −1
    s1 = np.r_[vol0, 0.0, xi0, ph0, dl0, lam0, su0, [nu0] if k_t else []]
    s2 = s1.copy()
    s2[4] = 0.15
    best = None
    for s in ((s1,) if sin_rango else (s1, s2)):
        s = np.clip(s, [lo for lo, _ in lim], [hi for _, hi in lim])
        sol = minimize(obj, s, method="SLSQP", bounds=lim, constraints=restr,
                       options={"maxiter": 2000, "ftol": 1e-11})
        if best is None or sol.fun < best.fun:
            best = sol
    th = best.x
    if sin_rango:                          # la medida por MCO dado h (no afecta el pronóstico con κ = 0)
        h1, _, md1 = filtro_regarch(r, P, g, np.r_[th[:4], 0.0, 0, 0, 0, 0, 1.0], bc)
        X1 = np.column_stack([np.ones(len(r)), np.log(h1), np.log1p(r * r / h1), g])[md1]
        c1, *_ = np.linalg.lstsq(X1, np.log(P[md1]), rcond=None)
        ph1 = float(np.clip(c1[1], 0.0, 3.0))
        th[5:9] = [c1[0], ph1, float(np.clip(c1[2], 0.0, ph1)), c1[3]]
        th[9] = float(np.clip((np.log(P[md1]) - X1 @ th[5:9]).std(), 0.01, 5.0))
    names = NOMBRES_REG + (["nu"] if k_t else [])
    libres = np.array([0, 1, 2, 3] + ([10] if k_t else [])) if sin_rango else np.arange(len(th))

    def ll_vec_l(tl):                      # sándwich sobre los parámetros que entran al objetivo
        t_ = th.copy()
        t_[libres] = tl
        return ll_vec(t_)
    se = np.full(len(th), np.nan)
    try:
        tl = th[libres]
        Hm = approx_hess3(tl, lambda t_: ll_vec_l(t_).sum())
        hstep = 1e-5 * np.maximum(np.abs(tl), 1e-2)
        S = np.column_stack([(ll_vec_l(tl + np.eye(len(tl))[j] * hstep[j])
                              - ll_vec_l(tl - np.eye(len(tl))[j] * hstep[j])) / (2 * hstep[j])
                             for j in range(len(tl))])
        Hi = np.linalg.inv(Hm)
        se[libres] = np.sqrt(np.clip(np.diag(Hi @ (S.T @ S) @ Hi), 0, np.inf))
    except Exception:
        pass
    lr, lx = ll_parts(th)
    return {"params": full(th), "nombres": names, "loglik": float(lr.sum() + lx.sum()),
            "loglik_r": float(lr.sum()), "loglik_x": float(lx.sum()),
            "loglik_arch": float(base.loglikelihood), "se": dict(zip(names, se)),
            "nombre": "EGARCH(1,1) [t-R0]" if sin_rango else "Realized EGARCH(1,1)", "n_warn": len(w), "ok": bool(best.success),
            "frac_medido": float(med.mean())}


LN_4LN2 = float(np.log(CUATRO_LN2))


def piso_u(ln_h, z, g, par):
    """Cota inferior física de u_t: rango* ≥ |r_t| ⇒ P*_t ≥ r_t² / (4 ln 2), es decir
    ln P* ≥ ln h + ln z² − ln(4 ln 2). En el filtro siempre se cumple (con `parkinson_cc`); el
    simulador y el DGP sintético la imponen a la sorpresa simulada (z = 0 → sin cota)."""
    xi, ph, dl, lam = (float(v) for v in par[5:9])
    with np.errstate(divide="ignore"):
        return (ln_h + np.log(z * z) - LN_4LN2) - xi - ph * ln_h - dl * np.log1p(z * z) - lam * g
