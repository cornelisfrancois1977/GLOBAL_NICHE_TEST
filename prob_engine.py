"""
Moteur de probabilités partagé par crypto_markets.py et equity_markets.py.

Tout marché "prix au-dessus / en dessous / entre / touche" se ramène à la loi de ln S_T:
  - terminal: ln S_T ~ Student-t (6 ddl) de variance s^2 donnée, médiane sous le spot (martingale). Sans scipy: normale.
  - touch: formule fermée du maximum / minimum d'un mouvement brownien géométrique sans dérive.
  - volatilité: moitié EWMA (lambda 0.94), moitié variance sur fenêtre glissante, des log-rendements.
Le temps (heures pour la crypto, jours de bourse pour les actions) et la source de prix sont gérés par les modules appelants.
"""
import math

import numpy as np

try:
    from scipy.stats import t as _student_t
except Exception:                      # scipy absent: loi normale
    _student_t = None

T_DF = 6.0


def N(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def cdf_ln(x, m, s):
    """P(ln S_T <= x): Student-t à variance (s^2) fixée, ou normale si scipy est absent."""
    if _student_t is None:
        return N((x - m) / s)
    return float(_student_t.cdf((x - m) / (s * math.sqrt((T_DF - 2.0) / T_DF)), T_DF))


def hit_prob(dist, sig, tau, up):
    """P(le prix touche une barrière à log-distance `dist` > 0 pendant `tau` unités de temps), GBM martingale
    (dérive -sigma^2/2). `sig` est la volatilité par racine d'unité de temps. up: barrière au-dessus; sinon en dessous."""
    st = sig * math.sqrt(tau)
    h = 0.5 * sig * sig * tau
    if up:
        p = N((-h - dist) / st) + math.exp(-dist) * N((-dist + h) / st)
    else:
        p = N((h - dist) / st) + math.exp(dist) * N((-dist - h) / st)
    return min(max(p, 0.0), 1.0)


def blend_var(returns, window=168, lam=0.94):
    """Variance des log-rendements: moitié EWMA, moitié variance simple sur la fenêtre. None si < 2 points."""
    r = np.asarray(returns, float)[-window:]
    if len(r) < 2:
        return None
    v_simple = float(np.var(r))
    w, ew, tot = 1.0, 0.0, 0.0
    for x in r[::-1]:                                # du plus récent au plus ancien
        ew += w * x * x
        tot += w
        w *= lam
    ewma = ew / tot if tot > 0 else v_simple
    return 0.5 * ewma + 0.5 * v_simple


def terminal_prob(mode, S, s, lo=None, hi=None):
    """Probabilité terminale pour mode in {'above','below','between'}; s = écart-type total de ln S_T (bruit de base inclus)."""
    m = math.log(S) - 0.5 * s * s
    F = lambda x: cdf_ln(math.log(x), m, s)
    if mode == "above":
        return 1.0 - F(lo)
    if mode == "below":
        return F(hi)
    return F(hi) - F(lo)
