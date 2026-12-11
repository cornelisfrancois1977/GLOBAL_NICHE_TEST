"""family_gate.py — couper ce qui perd, favoriser ce qui gagne, sur la base de bornes d'ROI (pas de la moyenne seule).

decide(closed, family) -> ("cut" | "boost" | "keep", multiplicateur de mise, explication)

Règles (asymétriques, volontairement):
  - cut   : n >= CUT_MIN_N  et borne HAUTE de l'ROI moyen par pari < 0   (perte établie)
  - boost : n >= BOOST_MIN_N et borne BASSE de l'ROI moyen par pari > 0   (gain établi), mise x BOOST_MULT
  - keep  : sinon (preuve insuffisante) -> comportement actuel inchangé
Fenêtre glissante (WINDOW_DAYS): une famille coupée est re-testée quand ses vieilles pertes sortent de la fenêtre,
sinon elle ne produirait plus jamais de données pour être réévaluée.
"""
import math
import time

CUT_MIN_N = 30
BOOST_MIN_N = 40        # plus exigeant que la coupe: la malédiction du gagnant rend les « gagnants » trompeurs
BOOST_MULT = 1.5
Z = 1.645               # borne unilatérale 95 %
WINDOW_DAYS = 45


def decide(closed, family, now_ts=None, window_days=WINDOW_DAYS):
    now_ts = time.time() if now_ts is None else now_ts
    lo_ts = now_ts - window_days * 86400
    r = [c["pnl"] / c["cost"] for c in closed
         if c.get("family") == family and c.get("cost", 0) > 0 and c.get("ts", 0) >= lo_ts]
    n = len(r)
    if n < CUT_MIN_N:
        return "keep", 1.0, f"n={n}<{CUT_MIN_N}"
    m = sum(r) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in r) / (n - 1))
    se = sd / math.sqrt(n)
    lo, hi = m - Z * se, m + Z * se
    info = f"n={n} ROI/pari {m:+.0%} IC95 unilat [{lo:+.0%}, {hi:+.0%}]"
    if hi < 0:
        return "cut", 0.0, info
    if n >= BOOST_MIN_N and lo > 0:
        return "boost", BOOST_MULT, info
    return "keep", 1.0, info
