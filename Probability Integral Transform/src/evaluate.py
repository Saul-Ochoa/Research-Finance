"""Evaluation: PITs, Kupiec, Christoffersen, KS with Holm, 1-step and multi-step log scores,
Diebold-Mariano (HAC + HLN) and the per-day log-score differences used by the rules.

Moved verbatim from the notebook's lib cell in G-01 (v3.8); see docs/decisions.md D-038."""
import numpy as np
import pandas as pd
from scipy import stats
from scipy.stats import chi2, norm
from statsmodels.stats.multitest import multipletests

from .data import parkinson


def cdf_innov(z, innov, nu=None, pool_ordenado=None):
    """CDF de la innovación estandarizada evaluada en z (PIT 1-step exacto)."""
    z = np.asarray(z, dtype=float)
    if innov == "normal":
        return norm.cdf(z)
    if innov == "t":
        return stats.t.cdf(z * np.sqrt(nu / (nu - 2.0)), nu)
    if innov == "fhs":
        s = np.asarray(pool_ordenado)
        lo = np.searchsorted(s, z, side="left")
        hi = np.searchsorted(s, z, side="right")
        return (lo + hi + 1.0) / (2.0 * (len(s) + 1.0))   # mid-rank, nunca exactamente 0 ó 1
    raise ValueError(innov)


def log_score(real, mu, sigma, innov, nu=None):
    """Log-densidad predictiva 1-step de `real` (en %, la escala de los retornos): ln p(r | F_{t-1}),
    con p = densidad de μ + σ·e, e ~ innov estandarizada. FHS no tiene densidad cerrada → NaN."""
    z = (np.asarray(real, float) - np.asarray(mu, float)) / np.asarray(sigma, float)
    if innov == "t":
        k = np.sqrt(nu / (nu - 2.0))
        return stats.t.logpdf(z * k, nu) + np.log(k) - np.log(sigma)
    if innov == "normal":
        return norm.logpdf(z) - np.log(sigma)
    return np.full(z.shape, np.nan)


# ---------------------------------------------------------------- PIT y tests
def pit_empirico(sims, real):
    """PIT por columna con mid-rank. sims (n, H), real (H,) → u (H,)."""
    s = np.sort(np.asarray(sims), axis=0)
    n = s.shape[0]
    real = np.asarray(real, dtype=float)
    u = np.empty(len(real))
    for h in range(len(real)):
        lo = np.searchsorted(s[:, h], real[h], side="left")
        hi = np.searchsorted(s[:, h], real[h], side="right")
        u[h] = (lo + hi) / (2 * n)
    return u


def hits_desde_pit(u, alpha=0.95):
    """Hit = realizado fuera del intervalo central alpha ⇔ u < (1-α)/2 ó u > (1+α)/2."""
    u = np.asarray(u)
    return ((u < (1 - alpha) / 2) | (u > (1 + alpha) / 2)).astype(int)


def kupiec_pof(hits, p_expected):
    """I-04a: Kupiec POF en logaritmos (sin underflow)."""
    hits = np.asarray(hits, dtype=int)
    n, x = len(hits), int(hits.sum())
    if n == 0 or x == 0 or x == n:
        return {"LR": 0.0, "pval": 1.0, "obs": x / n if n else np.nan,
                "exp": p_expected, "n": n, "x": x}
    ph = x / n
    ll0 = (n - x) * np.log(1 - p_expected) + x * np.log(p_expected)
    ll1 = (n - x) * np.log(1 - ph) + x * np.log(ph)
    lr = -2 * (ll0 - ll1)
    return {"LR": lr, "pval": float(chi2.sf(lr, 1)), "obs": ph,
            "exp": p_expected, "n": n, "x": x}


def christoffersen_ind(hits):
    hits = np.asarray(hits, dtype=int)
    if len(hits) < 2:
        return {"LR": 0.0, "pval": 1.0, "n": len(hits)}
    n00 = int(np.sum((hits[:-1] == 0) & (hits[1:] == 0)))
    n01 = int(np.sum((hits[:-1] == 0) & (hits[1:] == 1)))
    n10 = int(np.sum((hits[:-1] == 1) & (hits[1:] == 0)))
    n11 = int(np.sum((hits[:-1] == 1) & (hits[1:] == 1)))
    n0, n1 = n00 + n01, n10 + n11
    if n0 == 0 or n1 == 0:
        return {"LR": 0.0, "pval": 1.0, "n": len(hits)}
    p01, p11 = n01 / n0, n11 / n1
    p = (n01 + n11) / (n0 + n1)
    if p <= 0 or p >= 1:
        return {"LR": 0.0, "pval": 1.0, "n": len(hits)}
    eps = 1e-10
    ll_null = (n00 + n10) * np.log(1 - p) + (n01 + n11) * np.log(p)
    ll_alt = (n00 * np.log(max(1 - p01, eps)) + n01 * np.log(max(p01, eps))
              + n10 * np.log(max(1 - p11, eps)) + n11 * np.log(max(p11, eps)))
    lr = max(-2 * (ll_null - ll_alt), 0.0)
    return {"LR": lr, "pval": float(chi2.sf(lr, 1)), "n": len(hits),
            "n00": n00, "n01": n01, "n10": n10, "n11": n11}


# ---------------------------------------------------------------- resúmenes (I-04a, E-01)
def _frac_dias_rechazo(g, col, alpha):
    p = 1 - alpha
    rech = [kupiec_pof(hits_desde_pit(gg[col].to_numpy(), alpha), p)["pval"] < 0.05
            for _, gg in g.groupby("dia")]
    return float(np.mean(rech)) if rech else np.nan


def _fila_tests(u, alpha):
    hits = hits_desde_pit(u, alpha)
    kp, ch = kupiec_pof(hits, 1 - alpha), christoffersen_ind(hits)
    ks = stats.kstest(u, "uniform")
    u = np.asarray(u)
    return {"n": kp["n"], "hits": kp["x"], "hit_rate": kp["obs"],
            "hit_lo": float(np.mean(u < (1 - alpha) / 2)), "hit_hi": float(np.mean(u > (1 + alpha) / 2)),
            "kupiec_LR": kp["LR"], "kupiec_p": kp["pval"],
            "christ_LR": ch["LR"], "christ_p": ch["pval"],
            "ks_D": float(ks.statistic), "ks_p": float(ks.pvalue)}


def resumen_por_horizonte(wf_a, col, alpha=0.95, fail_threshold=0.20):
    """Kupiec, Christoffersen y KS por horizonte (orden temporal de orígenes) + Holm."""
    filas = []
    for h, g in wf_a.groupby("h", sort=True):
        fila = {"h": int(h), **_fila_tests(g[col].to_numpy(), alpha),
                "frac_dias_rech": _frac_dias_rechazo(g, col, alpha)}
        filas.append(fila)
    df = pd.DataFrame(filas)
    df["kupiec_p_holm"] = multipletests(df["kupiec_p"], method="holm")[1]
    df["ks_p_holm"] = multipletests(df["ks_p"], method="holm")[1]
    df["estado"] = np.where(df["frac_dias_rech"] > fail_threshold, "⚠️ inestable", "ok")
    return df


def resumen_1step(wf_b, col, alpha=0.95, fail_threshold=0.20, n_open=30):
    segs = {"todas": np.ones(len(wf_b), bool),
            f"apertura (m ≤ {n_open})": (wf_b["m"] <= n_open).to_numpy(),
            f"resto (m > {n_open})": (wf_b["m"] > n_open).to_numpy()}
    filas = []
    for nombre, mask in segs.items():
        g = wf_b[mask]
        filas.append({"segmento": nombre, **_fila_tests(g[col].to_numpy(), alpha),
                      "frac_dias_rech": _frac_dias_rechazo(g, col, alpha)})
    df = pd.DataFrame(filas)
    df["estado"] = np.where(df["frac_dias_rech"] > fail_threshold, "⚠️ inestable", "ok")
    return df


def log_score_mezcla(y, loc, escala, innov, nu=None):
    """Log score multi-paso exacto por Monte Carlo condicional: dado cada camino simulado hasta h−1, el
    retorno acumulado hasta h es loc_{h,i} + escala_{h,i}·e con e ~ innov, así que su densidad
    predictiva es la mezcla p(y_h) = (1/n) Σ_i f((y_h − loc_{h,i}) / escala_{h,i}) / escala_{h,i}
    (sin kernel ni ancho de banda). y (H,), loc y escala (H, n), en %. FHS → NaN. Devuelve (H,)."""
    from scipy.special import logsumexp
    y = np.asarray(y, float)[:, None]
    z = (y - loc) / escala
    if innov == "t":
        from scipy.special import gammaln
        k = np.sqrt(nu / (nu - 2.0))
        c = gammaln((nu + 1) / 2) - gammaln(nu / 2) - 0.5 * np.log(np.pi * nu) + np.log(k)
        lp = c - (nu + 1) / 2 * np.log1p((k * z) ** 2 / nu) - np.log(escala)
    elif innov == "normal":
        lp = -0.5 * (np.log(2 * np.pi) + z ** 2) - np.log(escala)
    else:
        return np.full(len(y), np.nan)
    return logsumexp(lp, axis=1) - np.log(loc.shape[1])


# ---------------------------------------------------------------- comparación de pronósticos (E-06)
def diebold_mariano(d, lag=None):
    """DM sobre una serie de diferencias de pérdida (aquí: log score medio por día, modelo 1 − modelo 2;
    > 0 favorece al modelo 1). Varianza de Newey-West (Bartlett, lag = ⌊n^{1/3}⌋ por defecto) y la
    corrección de muestra chica de Harvey-Leybourne-Newbold; p-valor bilateral con t_{n-1}."""
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    n = len(d)
    lag = int(np.floor(n ** (1 / 3))) if lag is None else lag
    dc = d - d.mean()
    v = dc @ dc / n
    for k in range(1, lag + 1):
        v += 2 * (1 - k / (lag + 1)) * (dc[k:] @ dc[:-k]) / n
    dm = d.mean() / np.sqrt(v / n)
    stat = dm * np.sqrt((n - 1) / n)                            # HLN con h = 1
    return {"n": n, "media": float(d.mean()), "DM": float(stat),
            "p": float(2 * stats.t.sf(abs(stat), n - 1)), "lag": lag}


def diagnostico_parkinson(wf_b, df_reg):
    """[v3.5, M-04, paso 1] ¿El rango de la barra anterior predice |z_t| más allá de σ_t?
    z_t = (r_t − μ_t)/(σ_t f_t) del walk-forward 1-step (fuera de muestra). Regresión por MCO
        |z_t| = b0 + b1·x_{t-1} + b2·|z_{t-1}|,   x_{t-1} = ln(P_{t-1} / (σ_{t-1} f_{t-1})²)
    dentro de cada día (sin cruzar el overnight), errores estándar agrupados por día. Si el modelo
    usa bien la información de la barra anterior, b1 = b2 = 0."""
    import statsmodels.api as sm
    b = wf_b.sort_values("ts").copy()
    b["z"] = (b["real"] - b["mu"]) / b["sigma"]
    P = parkinson(df_reg).reindex(pd.DatetimeIndex(b["ts"])).to_numpy()
    b["x"] = np.log(P) - 2 * np.log(b["sigma"].to_numpy())
    g = b.groupby("dia")
    b["x_l"], b["az_l"] = g["x"].shift(1), g["z"].shift(1).abs()
    b = b.dropna(subset=["x_l", "az_l"])
    X = sm.add_constant(b[["x_l", "az_l"]].to_numpy())
    res = sm.OLS(np.abs(b["z"].to_numpy()), X).fit(cov_type="cluster",
                                                     cov_kwds={"groups": pd.factorize(b["dia"])[0]})
    return pd.DataFrame({"coef": res.params, "se": res.bse, "t": res.tvalues, "p": res.pvalues},
                        index=["const", "x_{t-1} = ln(P/σ²f²)", "|z_{t-1}|"]), int(res.nobs)


def dif_diaria(b1, b2, mask=None):
    """Log score medio por día, b1 − b2, sobre los mismos minutos. mask: función de la tabla unida → bool."""
    m = b1[["ts", "dia", "m", "ls"]].merge(b2[["ts", "ls"]], on="ts", suffixes=("_1", "_2"))
    if mask is not None:
        m = m[mask(m)]
    return (m["ls_1"] - m["ls_2"]).groupby(m["dia"]).mean()


def dm_log_score(b1, b2, mask=None):
    """DM sobre `dif_diaria` (> 0 favorece a b1) y número de días a favor de b1."""
    d = dif_diaria(b1, b2, mask)
    return {**diebold_mariano(d), "dias_a_favor": int((d > 0).sum())}


def dif_diaria_ms(a1, a2, origenes=None):
    """Log score multi-paso medio por día (todos los h de los orígenes dados), a1 − a2."""
    m = a1[["dia", "o", "h", "ls_cum"]].merge(a2[["dia", "o", "h", "ls_cum"]], on=["dia", "o", "h"],
                                               suffixes=("_1", "_2"))
    if origenes is not None:
        m = m[m["o"].isin(origenes)]
    return (m["ls_cum_1"] - m["ls_cum_2"]).groupby(m["dia"]).mean()


def dm_ms(a1, a2, origenes=None):
    d = dif_diaria_ms(a1, a2, origenes)
    return {**diebold_mariano(d), "dias_a_favor": int((d > 0).sum())}
