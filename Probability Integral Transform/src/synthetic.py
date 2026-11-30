"""Synthetic bars for the G-04 gate: production EGARCH-t (D-024), EGARCH-X (D-023) and Realized
EGARCH (D-030) generators. Independent code from the filters and simulators they test.

Moved verbatim from the notebook's lib cell in G-01 (v3.8); see docs/decisions.md D-038."""
import numpy as np
import pandas as pd
from arch.univariate import ARX, ConstantMean, EGARCH, Normal, StudentsT, ZeroMean

from .data import CUATRO_LN2, minuto_del_dia
from .models import LN_4LN2, SQRT2_OV_PI, factor_apertura, factor_por_minuto, g_apertura_medida
from .simulate import simular_ohlc


# ---------------------------------------------------------------- datos sintéticos (G-04)
def _chequear_calendario_sintetico(index):
    """Cada día empieza a las 09:30 y sus minutos son consecutivos (390, o 210 en un cierre temprano)."""
    m = minuto_del_dia(index)
    for d in sorted(set(index.date)):
        md = m[index.date == d]
        assert md[0] == 0 and (np.diff(md) == 1).all(), f"{d}: se esperan minutos consecutivos desde 09:30"


def generar_sintetico(index, params, s_open=None, mean="Zero", dist="normal",
                      sigma_overnight_pct=1.0, n_sub=20, seed=0, S_inicial=140.0,
                      apertura=None, gap_df=None):
    """Barras 1-min sintéticas con el mismo calendario que `index` (390 barras/día, 210 en cierres tempranos).

    DGP (simulador de arch, independiente de `simular_trayectorias`): r_t = μ_t + σ_t ε_t con
    μ_t según `mean` (Zero / AR(1)), σ_t EGARCH(1,1) y ε_t ~ `dist` (normal / t estandarizada),
    parámetros conocidos `params` en el orden de arch. Recursión continua sobre los retornos
    intradía (el overnight no entra, igual que en el pipeline). U-shape opcional: r_t × s(m_t),
    s = s_open en los minutos 1..len(s_open), 1 después. La barra 09:30 lleva un gap overnight
    g_d ~ σ_on·N(0,1) (o σ_on·t(gap_df) si gap_df) y O=H=L=C. High/low con el mismo bridge.
    apertura (v3.4, M-03): dict(A, B, C, n_open) → s_d(m) = 1 + (A + C·ln(1+|g_d|))·exp(-B(m-1)),
    con el gap g_d (en %) del propio día; reemplaza a s_open.
    """
    index = pd.DatetimeIndex(index)
    m = minuto_del_dia(index)
    fechas = index.date
    days = sorted(set(fechas))
    _chequear_calendario_sintetico(index)
    intr = m >= 1
    rs = np.random.RandomState(seed)
    distr = StudentsT(seed=rs) if dist == "t" else Normal(seed=rs)
    if mean == "AR":
        mod = ARX(lags=1, constant=True, volatility=EGARCH(1, 1, 1), distribution=distr)
    elif mean == "Constant":
        mod = ConstantMean(volatility=EGARCH(1, 1, 1), distribution=distr)
    else:
        mod = ZeroMean(volatility=EGARCH(1, 1, 1), distribution=distr)
    sim = mod.simulate(np.asarray(params, float), int(intr.sum()), burn=1000)
    rng = np.random.default_rng(seed + 1)
    z_gap = rng.standard_t(gap_df, size=len(days)) if gap_df else rng.standard_normal(len(days))
    gaps_pct = sigma_overnight_pct * z_gap
    if apertura is not None:
        x_dia = dict(zip(days, np.log1p(np.abs(gaps_pct))))
        op = {"A": apertura["A"], "B": apertura["B"], "C": apertura["C"]}
        s = factor_apertura(m[intr], np.array([x_dia[f] for f in fechas[intr]]), op, apertura["n_open"])
    else:
        s = factor_por_minuto(m[intr], s_open) if s_open is not None else np.ones(intr.sum())
    r = sim["data"].to_numpy() / 100.0 * s
    vol = sim["volatility"].to_numpy() / 100.0 * s
    O, Hh, L, C = (np.empty(len(index)) for _ in range(4))
    pos_int = np.flatnonzero(intr)
    prev, j = S_inicial, 0
    for k_d, d in enumerate(days):
        idx_d = np.flatnonzero(fechas == d)
        S_open = prev * np.exp(gaps_pct[k_d] / 100.0)
        i0 = idx_d[0]
        O[i0] = Hh[i0] = L[i0] = C[i0] = S_open
        n_d = len(idx_d) - 1
        sl = slice(j, j + n_d)
        ohlc = simular_ohlc(S_open, r[sl][:, None], vol[sl][:, None], n_sub, rng)
        pos = pos_int[sl]
        O[pos], Hh[pos] = ohlc["open"][0], ohlc["high"][0]
        L[pos], C[pos] = ohlc["low"][0], ohlc["close"][0]
        prev, j = C[pos[-1]], j + n_d
    return pd.DataFrame({"open": O, "high": Hh, "low": L, "close": C}, index=index)


def generar_sintetico_x(index, vol_x, nu, apertura, sigma_overnight_pct=2.0, gap_df=3, n_sub=20,
                        seed=0, S_inicial=140.0, burn=1000):
    """[v3.5, G-04 para M-04] Barras 1-min de un EGARCH-X(1,1,1)-t de media cero con rango de
    Parkinson, generadas barra a barra (código independiente de `filtro_egarch_x`):
      r_t = σ_t·f_t·η_t,  η ~ t(ν) estandarizada,  e_t = f_t·η_t (shock crudo, como el filtro lo ve)
      cada barra sale del bridge (n_sub pasos, difusión σ_t·f_t) → H_t, L_t → P_t (Parkinson)
      ln σ²_{t+1} = ω + α(|e_t| − √(2/π)) + γ·e_t + β·ln σ²_t + δ·ln(P_t / σ²_t)
    vol_x = (ω, α, γ, β, δ). La recursión corre de forma continua sobre los minutos 1..389 (el
    overnight no entra, igual que el pipeline). Apertura y gaps como `generar_sintetico`
    (f_d(m) = 1 + (A + C·ln(1+|g_d|))·exp(-B(m-1)); 09:30 con O = H = L = C)."""
    index = pd.DatetimeIndex(index)
    m = minuto_del_dia(index)
    fechas = index.date
    days = sorted(set(fechas))
    _chequear_calendario_sintetico(index)
    w, a, g, b, d_ = (float(v) for v in vol_x)
    rng = np.random.default_rng(seed)
    z_gap = rng.standard_t(gap_df, size=len(days)) if gap_df else rng.standard_normal(len(days))
    gaps_pct = sigma_overnight_pct * z_gap
    x_dia = dict(zip(days, np.log1p(np.abs(gaps_pct))))
    op = {"A": apertura["A"], "B": apertura["B"], "C": apertura["C"]}
    intr = m >= 1
    f = factor_apertura(m[intr], np.array([x_dia[k] for k in fechas[intr]]), op, apertura["n_open"])
    n = int(intr.sum())
    eta = rng.standard_t(nu, size=burn + n) * np.sqrt((nu - 2.0) / nu)
    W = rng.standard_normal((burn + n, n_sub))
    ts = np.arange(1, n_sub + 1) / n_sub
    f_all = np.r_[np.ones(burn), f]
    ln_s2 = w / (1.0 - b)
    r = np.empty(burn + n)
    hi = np.empty(burn + n)
    lo = np.empty(burn + n)
    for t in range(burn + n):
        s = np.sqrt(np.exp(ln_s2))
        e = f_all[t] * eta[t]
        r[t] = s * e                                           # % por minuto
        Wc = np.cumsum(W[t]) * (s * f_all[t] / 100.0 / np.sqrt(n_sub))
        path = r[t] / 100.0 * ts + Wc - Wc[-1] * ts            # bridge anclado a r_t (log, desde el open)
        hi[t], lo[t] = max(0.0, path.max()), min(0.0, path.min())
        P_t = (100.0 * (hi[t] - lo[t])) ** 2 / CUATRO_LN2
        ln_s2 = w + a * (abs(e) - SQRT2_OV_PI) + g * e + b * ln_s2 + d_ * (np.log(P_t) - ln_s2)
    r, hi, lo = r[burn:], hi[burn:], lo[burn:]
    O, Hh, L, C = (np.empty(len(index)) for _ in range(4))
    pos_int = np.flatnonzero(intr)
    prev, j = S_inicial, 0
    for k_d, dd in enumerate(days):
        idx_d = np.flatnonzero(fechas == dd)
        S_open = prev * np.exp(gaps_pct[k_d] / 100.0)
        i0 = idx_d[0]
        O[i0] = Hh[i0] = L[i0] = C[i0] = S_open
        n_d = len(idx_d) - 1
        sl = slice(j, j + n_d)
        logc = np.log(S_open) + np.cumsum(r[sl] / 100.0)
        logo = np.r_[np.log(S_open), logc[:-1]]
        pos = pos_int[sl]
        O[pos], C[pos] = np.exp(logo), np.exp(logc)
        Hh[pos], L[pos] = np.exp(logo + hi[sl]), np.exp(logo + lo[sl])
        prev, j = C[pos[-1]], j + n_d
    return pd.DataFrame({"open": O, "high": Hh, "low": L, "close": C}, index=index)


def generar_sintetico_reg(index, par, nu, apertura, sigma_overnight_pct=2.0, gap_df=3, seed=0,
                          S_inicial=140.0, burn=1000, n_open=30):
    """[v3.6, G-04 para M-04 full] Barras 1-min de un Realized EGARCH-t de media cero, barra a barra
    (código independiente de `filtro_regarch` y `simular_regarch`):
      z_t = f_t η_t, η ~ t(ν) estandarizada;  r_t = √h_t z_t (%)
      u_t = max(σ_u ε_t, piso),  ln P_t = ξ + φ ln h_t + δ ln(1 + z_t²) + λ g(m_t) + u_t
      ln h_{t+1} = ω + β ln h_t + α(|z_t| − √(2/π)) + γ z_t + κ u_t
    El rango de la barra es √(4 ln 2 · P_t) (≥ |r_t| por el piso); O_t = C_{t-1}, y el exceso del rango
    sobre |r_t| se reparte al azar arriba y abajo. Así `parkinson_cc` devuelve P_t exacto. par en el
    orden de NOMBRES_REG. Calendario como `generar_sintetico` (admite cierres tempranos); la recursión
    corre continua sobre los minutos 1.. de cada día (el overnight no entra)."""
    index = pd.DatetimeIndex(index)
    m = minuto_del_dia(index)
    fechas = index.date
    days = sorted(set(fechas))
    _chequear_calendario_sintetico(index)
    w, a, gm, b, k, xi, ph, dl, lam, su = (float(v) for v in par[:10])
    rng = np.random.default_rng(seed)
    z_gap = rng.standard_t(gap_df, size=len(days)) if gap_df else rng.standard_normal(len(days))
    gaps_pct = sigma_overnight_pct * z_gap
    x_dia = dict(zip(days, np.log1p(np.abs(gaps_pct))))
    op = {"A": apertura["A"], "B": apertura["B"], "C": apertura["C"]}
    intr = m >= 1
    f = factor_apertura(m[intr], np.array([x_dia[kk] for kk in fechas[intr]]), op, apertura["n_open"])
    gm_ = g_apertura_medida(m[intr], n_open)
    n = int(intr.sum())
    eta = rng.standard_t(nu, size=burn + n) * np.sqrt((nu - 2.0) / nu)
    eps = rng.standard_normal(burn + n)
    U = rng.uniform(size=burn + n)
    f_all, g_all = np.r_[np.ones(burn), f], np.r_[np.zeros(burn), gm_]
    ln_h = w / (1.0 - b)
    r = np.empty(burn + n)
    up = np.empty(burn + n)
    dn = np.empty(burn + n)
    for t in range(burn + n):
        z = f_all[t] * eta[t]
        r[t] = np.exp(0.5 * ln_h) * z
        piso = (ln_h + np.log(z * z) - LN_4LN2) - xi - ph * ln_h - dl * np.log1p(z * z) - lam * g_all[t]
        u = max(su * eps[t], piso)
        lnP = xi + ph * ln_h + dl * np.log1p(z * z) + lam * g_all[t] + u
        R = max(np.sqrt(CUATRO_LN2 * np.exp(lnP)) / 100.0, abs(r[t]) / 100.0)   # rango (log, decimal)
        exc = R - abs(r[t]) / 100.0
        up[t], dn[t] = U[t] * exc, (1.0 - U[t]) * exc
        ln_h = w + b * ln_h + a * (abs(z) - SQRT2_OV_PI) + gm * z + k * u
    r, up, dn = r[burn:], up[burn:], dn[burn:]
    O, Hh, L, C = (np.empty(len(index)) for _ in range(4))
    pos_int = np.flatnonzero(intr)
    prev, j = S_inicial, 0
    for k_d, dd in enumerate(days):
        idx_d = np.flatnonzero(fechas == dd)
        S_open = prev * np.exp(gaps_pct[k_d] / 100.0)
        i0 = idx_d[0]
        O[i0] = Hh[i0] = L[i0] = C[i0] = S_open
        n_d = len(idx_d) - 1
        sl = slice(j, j + n_d)
        logc = np.log(S_open) + np.cumsum(r[sl] / 100.0)
        logo = np.r_[np.log(S_open), logc[:-1]]
        pos = pos_int[sl]
        O[pos], C[pos] = np.exp(logo), np.exp(logc)
        Hh[pos] = np.exp(np.maximum(logo, logc) + up[sl])
        L[pos] = np.exp(np.minimum(logo, logc) - dn[sl])
        prev, j = C[pos[-1]], j + n_d
    return pd.DataFrame({"open": O, "high": Hh, "low": L, "close": C}, index=index)


def generar_sintetico_produccion(index, params, apertura, sigma_overnight_pct=2.0, gap_df=3, n_sub=20, seed=0,
                                 S_inicial=140.0, burn=1000):
    """[v3.8, D-035] Production DGP of the G-04 gate with the opening factor INSIDE the variance recursion,
    as the pipeline's filter and simulator see it (D-013):
      r_t = σ_t·f_t·η_t,  η ~ t(ν) standardized,  e_t = f_t·η_t drives ln σ²_{t+1}
      ln σ²_{t+1} = ω + α(|e_t| − √(2/π)) + γ·e_t + β·ln σ²_t
    It is `generar_sintetico_x` with δ = 0 (bar-by-bar code, independent of the filters and simulators).
    params = (ω, α, γ, β, ν) in arch's order. `generar_sintetico` (arch's simulator, the opening factor
    applied outside the recursion) is kept to reproduce RUN-001…RUN-006."""
    p = np.asarray(params, float)
    return generar_sintetico_x(index, np.r_[p[:4], 0.0], float(p[4]), apertura, sigma_overnight_pct, gap_df, n_sub,
                               seed=seed, S_inicial=S_inicial, burn=burn)
