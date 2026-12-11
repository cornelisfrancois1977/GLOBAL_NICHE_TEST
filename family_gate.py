"""family_gate.py — couper ce qui perd, favoriser ce qui gagne, avec des statistiques par GRAPPES.

Les paris d'une même grappe (même sous-jacent, même jour de résolution) se résolvent ensemble: douze seuils BTC du
même jour sont un seul résultat, pas douze. On calcule donc les bornes d'ROI sur les grappes, pas sur les paris.

decide(closed, family) -> ("cut" | "boost" | "keep", multiplicateur de mise, explication)
  - cut   : >= CUT_MIN_K grappes et borne HAUTE de l'ROI moyen par grappe < 0
  - boost : >= BOOST_MIN_K grappes et borne BASSE de l'ROI moyen par grappe > 0, mise x BOOST_MULT
  - keep  : sinon (preuve insuffisante)
Fenêtre glissante (WINDOW_DAYS): une famille coupée est re-testée quand ses vieilles pertes sortent de la fenêtre.
summary(closed) -> lignes de log par famille (n paris, k grappes indépendantes, ROI, bornes).
"""
import math
import time

import shared_bot_rules as sbr

CUT_MIN_K = 10          # grappes indépendantes minimum pour couper
BOOST_MIN_K = 15        # plus exigeant pour favoriser (malédiction du gagnant)
BOOST_MULT = 1.5
Z = 1.645               # borne unilatérale 95 %
WINDOW_DAYS = 45


def _clusters(closed, family, lo_ts):
    """{clé de grappe: [pnl, coût]} pour la famille, sur la fenêtre."""
    cl = {}
    for c in closed:
        if c.get("family") != family or not c.get("cost", 0) > 0 or c.get("ts", 0) < lo_ts:
            continue
        asset = sbr.extract_underlying_asset(c.get("q") or "")
        key = (asset, c.get("closed")) if asset else ("id", c.get("id"))     # hors actif reconnu: un pari = une grappe
        a = cl.setdefault(key, [0.0, 0.0])
        a[0] += c["pnl"]
        a[1] += c["cost"]
    return cl


def _stats(cl):
    r = [p / k for p, k in cl.values() if k > 0]
    k = len(r)
    if k < 2:
        return k, (r[0] if r else 0.0), 0.0, 0.0
    m = sum(r) / k
    sd = math.sqrt(sum((x - m) ** 2 for x in r) / (k - 1))
    se = sd / math.sqrt(k)
    return k, m, m - Z * se, m + Z * se


def decide(closed, family, now_ts=None, window_days=WINDOW_DAYS):
    now_ts = time.time() if now_ts is None else now_ts
    cl = _clusters(closed, family, now_ts - window_days * 86400)
    n = sum(1 for c in closed if c.get("family") == family and c.get("ts", 0) >= now_ts - window_days * 86400)
    k, m, lo, hi = _stats(cl)
    if k < CUT_MIN_K:
        return "keep", 1.0, f"n={n}, grappes={k}<{CUT_MIN_K}"
    info = f"n={n} grappes={k} ROI/grappe {m:+.0%} IC95 unilat [{lo:+.0%}, {hi:+.0%}]"
    if hi < 0:
        return "cut", 0.0, info
    if k >= BOOST_MIN_K and lo > 0:
        return "boost", BOOST_MULT, info
    return "keep", 1.0, info


def summary(closed, now_ts=None, window_days=WINDOW_DAYS):
    now_ts = time.time() if now_ts is None else now_ts
    fams = sorted({c.get("family") for c in closed if str(c.get("family", "")).startswith("explore")})
    out = []
    for f in fams:
        d, _, info = decide(closed, f, now_ts, window_days)
        out.append(f"{f}: {d} ({info})")
    return out
