"""Monte Carlo: innovations, the EGARCH/GARCH path simulator with the opening factor inside the
recursion (D-013), the Realized EGARCH simulator (D-028) and the Brownian bridge for OHLC.

Moved verbatim from the notebook's lib cell in G-01 (v3.8); see docs/decisions.md D-038."""
import numpy as np

from .models import LNSIGMA2_MAX, LNSIGMA2_MIN, SQRT2_OV_PI, piso_u


# ---------------------------------------------------------------- innovaciones (M-02)
def innovaciones(innov, shape, rng, nu=None, pool=None):
    """Innovaciones estandarizadas (media 0, var 1 para normal y t)."""
    if innov == "normal":
        return rng.standard_normal(shape)
    if innov == "t":
        return rng.standard_t(nu, size=shape) * np.sqrt((nu - 2.0) / nu)
    if innov == "fhs":
        return rng.choice(np.asarray(pool), size=shape, replace=True)
    raise ValueError(innov)


# ---------------------------------------------------------------- simulador de trayectorias (v3.3)
def simular_trayectorias(nombre, p, sigma2_1, r_prev, f_h, e):
    """Simula trayectorias de r_t = c + φ r_{t-1} + σ_t f_t e_t con la MISMA recursión de varianza
    que arch (EGARCH(1,1,1) o GARCH(1,1)), alimentada por el shock crudo ε_t / σ_t = f_t e_t — igual
    que el filtro de arch sobre los retornos reales, que también llevan la estacionalidad.

    p: dict de `desempaquetar`; sigma2_1: varianza del primer paso (escalar o (n,)); r_prev: último
    retorno observado antes del primer paso; f_h: (H,) factor U-shape; e: (H, n) innovaciones.
    Devuelve (r (H, n), sigma (H, n)) en %; sigma es la σ del filtro, SIN el factor f.
    """
    H, n = e.shape
    r = np.empty((H, n))
    sig = np.empty((H, n))
    s2 = np.broadcast_to(np.asarray(sigma2_1, dtype=float), (n,)).copy()
    prev = np.broadcast_to(np.asarray(r_prev, dtype=float), (n,)).copy()
    vol = p["vol"]
    egarch = len(vol) == 4
    for h in range(H):
        sig[h] = np.sqrt(s2)
        eps = sig[h] * f_h[h] * e[h]
        r[h] = p["c"] + p["phi"] * prev + eps
        if egarch:
            z = eps / sig[h]
            s2 = np.exp(np.minimum(vol[0] + vol[1] * (np.abs(z) - SQRT2_OV_PI) + vol[2] * z
                                   + vol[3] * np.log(s2), np.log(np.finfo(float).max) - 10))
        else:
            s2 = vol[0] + vol[1] * eps ** 2 + vol[2] * s2
        prev = r[h]
    return r, sig


# ---------------------------------------------------------------- Brownian bridge
def simular_ohlc(S0, ret_steps, vol_steps, n_sub, rng):
    """OHLC por minuto con Brownian bridge anclado al retorno de cada minuto.

    ret_steps: (H, n) log-retornos por minuto (decimales).
    vol_steps: (H,) o (H, n) σ por minuto (decimales) para la difusión intra-minuto.
    Devuelve dict con open/high/low/close de shape (n, H) y 'intra' (H, n, n_sub+1).
    """
    ret_steps = np.asarray(ret_steps, dtype=float)
    H, n = ret_steps.shape
    vol = np.broadcast_to(np.asarray(vol_steps, dtype=float).reshape(H, -1), (H, n))
    ts = np.arange(1, n_sub + 1) / n_sub
    W = np.cumsum(rng.standard_normal((H, n, n_sub)) * (vol[:, :, None] / np.sqrt(n_sub)), axis=2)
    B = W - W[:, :, -1:] * ts                          # bridge: B(1) = 0 exacto
    log_open = np.vstack([np.zeros((1, n)), np.cumsum(ret_steps, axis=0)[:-1]])
    intra = np.empty((H, n, n_sub + 1))
    intra[:, :, 0] = S0 * np.exp(log_open)
    intra[:, :, 1:] = intra[:, :, :1] * np.exp(ret_steps[:, :, None] * ts + B)
    return {"open": intra[:, :, 0].T, "high": intra.max(axis=2).T,
            "low": intra.min(axis=2).T, "close": intra[:, :, -1].T, "intra": intra}


def simular_regarch(par, ln_h1, f_h, g_h, e, eps_u):
    """Trayectorias del Realized EGARCH (D-028): r_t = √h_t f_t e_t (z_t = f_t e_t, el shock crudo que
    ve el filtro), u_t = max(σ_u ε_t, piso_u) con ε ~ N(0,1) (la sorpresa del rango futuro, simulada
    por la ecuación de medida en lugar de tomarla del bridge) y
        ln h_{t+1} = ω + β ln h_t + α(|z_t| − √(2/π)) + γ z_t + κ u_t.
    ln_h1: ln h del primer paso (del filtro: ya contiene el rango de la última barra observada).
    f_h, g_h (H,): capa de apertura y forma de apertura de la medida. Devuelve (r, sigma) (H, n) en %,
    sigma sin f, como `simular_trayectorias`."""
    w, a, gm, b, k = (float(v) for v in par[:5])
    su = float(par[9])
    H, n = e.shape
    r = np.empty((H, n))
    sig = np.empty((H, n))
    ln_h = np.broadcast_to(np.asarray(ln_h1, float), (n,)).copy()
    for hh in range(H):
        sig[hh] = np.exp(0.5 * ln_h)
        z = f_h[hh] * e[hh]
        r[hh] = sig[hh] * z
        u = np.maximum(su * eps_u[hh], piso_u(ln_h, z, g_h[hh], par))
        ln_h = np.clip(w + b * ln_h + a * (np.abs(z) - SQRT2_OV_PI) + gm * z + k * u,
                       LNSIGMA2_MIN, LNSIGMA2_MAX - 10)
    return r, sig
