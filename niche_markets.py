"""
niche_markets.py — usine à niches pour polymarket_agent.py (paper trading uniquement).

Une niche = 3 fonctions branchées dans le registre NICHES:
  keywords : regex appliquée à la question pour pré-filtrer les marchés Gamma      (fetch)
  parse    : question -> spec déterministe (ou None si on ne sait pas la modéliser)
  prob     : spec + données publiques -> probabilité objective que le marché soit YES   (score)

Le reste (blend logit ancré sur le prix, Kelly fractionné, veto Gemini, Skill LIVE, rapport) vit dans polymarket_agent.py.

Niches fournies:
  econ      séries FRED (CPI en glissement annuel, taux de chômage, NFP) -> loi normale autour de la dernière valeur.
            Baseline volontairement naïve (persistance): sert à MESURER s'il existe un biais du marché, pas à gagner d'emblée.
            Nécessite FRED_API_KEY (gratuite).
  baserate  taux de base historiques que TU fournis dans data/niche_baserates.json (lancements, sorties, décisions...).

Avant de croire un parsing: python niche_markets.py scan econ   (affiche les questions réelles et ce qui est reconnu).
Ceci n'est pas un conseil financier.
"""
import os
import re
import sys
import json
import math
import time
from datetime import datetime, timedelta, timezone

BASERATE_FILE = "data/niche_baserates.json"
_FMT = "%Y-%m-%dT%H:%M:%SZ"


def _ncdf(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def _clip(p, lo=0.03, hi=0.97):
    return max(lo, min(hi, p))


def _date_of(end_ts):
    return datetime.fromtimestamp(end_ts, timezone.utc).strftime("%Y-%m-%d") if end_ts else None


# ------------------------------------------------------------------ ECON (FRED)
_ECON_KW = r"\b(cpi|pce|inflation|unemployment|nonfarm|non-farm|payrolls?|jobs (added|report)|jobless claims|fed funds|interest rate)\b"
_THR = re.compile(r"(above|over|at least|greater than|exceed(?:s)?|higher than|more than|below|under|less than|at most|lower than|fewer than)"
                  r"\s+(-?\d+(?:\.\d+)?)\s*(%|k\b|thousand|million|m\b)?", re.I)
_UP = ("above", "over", "at least", "greater", "exceed", "higher", "more")


def parse_econ(q, desc, end_ts, now):
    ql = q.lower()
    if "unemployment" in ql:
        series, tr, step = "UNRATE", "level", 0.1
    elif "jobless claims" in ql:
        series, tr, step = "ICSA", "level_k", 1.0
    elif re.search(r"nonfarm|non-farm|payroll|jobs", ql):
        series, tr, step = "PAYEMS", "diff_k", 1.0
    elif "pce" in ql:
        series, tr, step = "PCEPI", "yoy", 0.1
    elif "cpi" in ql or "inflation" in ql:
        series, tr, step = "CPIAUCSL", "yoy", 0.1
    elif "fed funds" in ql or "interest rate" in ql:
        series, tr, step = "FEDFUNDS", "level", 0.25
    else:
        return None
    m = _THR.search(q)
    if not m or not end_ts:
        return None
    mode = "above" if m.group(1).lower().startswith(_UP) else "below"
    thr, u = float(m.group(2)), (m.group(3) or "").lower()
    if tr in ("diff_k", "level_k") and u in ("million", "m"):
        thr *= 1000.0                # question en millions -> milliers
    elif tr not in ("diff_k", "level_k") and u in ("k", "thousand", "million", "m"):
        return None                  # unité incohérente avec une série en %
    return {"kind": "niche", "niche": "econ", "series": series, "transform": tr, "mode": mode,
            "thr": thr, "step": step, "unit": _date_of(end_ts)}



def _fred(http_get, series, key):
    r = http_get("https://api.stlouisfed.org/fred/series/observations",
                 {"series_id": series, "api_key": key, "file_type": "json", "sort_order": "desc", "limit": 120})
    obs = [(o["date"], float(o["value"])) for o in (r or {}).get("observations", []) if o.get("value") not in (None, ".")]
    return sorted(obs)


def _std(xs):
    if len(xs) < 6:
        return None
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def prob_econ(spec, cache, http_get, now_ts, series_fn=None):
    """P(valeur publiée au prochain relevé ⟂ seuil). Persistance + sigma historique, gonflé de 15% (incertitude de modèle).
    Le relevé publié est arrondi: 'above 3.0' = valeur arrondie >= 3.1 = brut >= thr + step/2."""
    key = os.environ.get("FRED_API_KEY")
    sid = spec["series"]
    if series_fn is None:
        if not key:
            return None
        series_fn = lambda s: _fred(http_get, s, key)
    ck = "fred:" + sid
    if ck not in cache:
        cache[ck] = series_fn(sid)
    obs = cache[ck]
    vals = [v for _, v in obs]
    tr = spec["transform"]
    if tr == "yoy":
        if len(vals) < 40:
            return None
        s = [100.0 * (vals[i] / vals[i - 12] - 1.0) for i in range(12, len(vals))]
        mu, sig = s[-1], _std([s[i] - s[i - 1] for i in range(1, len(s))][-60:])
    elif tr == "level":
        if len(vals) < 30:
            return None
        mu, sig = vals[-1], _std([vals[i] - vals[i - 1] for i in range(1, len(vals))][-60:])
    elif tr == "level_k":  # niveau en milliers (ex: Initial Jobless Claims ICSA)
        if len(vals) < 30:
            return None
        s = [v / 1000.0 for v in vals]
        mu, sig = s[-1], _std([s[i] - s[i - 1] for i in range(1, len(s))][-52:])
    else:  # diff_k: variation mensuelle de l'emploi (milliers)
        if len(vals) < 30:
            return None
        d = [vals[i] - vals[i - 1] for i in range(1, len(vals))]
        mu = sum(d[-3:]) / 3.0
        sig = _std([d[i] - sum(d[i - 3:i]) / 3.0 for i in range(3, len(d))][-24:])
    if sig is None or sig <= 0:
        return None
    sig *= 1.15
    edge_ = spec["thr"] + spec["step"] / 2.0 if spec["mode"] == "above" else spec["thr"] - spec["step"] / 2.0
    p_gt = 1.0 - _ncdf((edge_ - mu) / sig)
    p = _clip(p_gt if spec["mode"] == "above" else 1.0 - p_gt)
    return {"p": p, "detail": {"mu": round(mu, 3), "sigma": round(sig, 3), "last_obs": obs[-1][0]}}


# ------------------------------------------------------------------ BASERATE (taux de base fournis par l'utilisateur)
def _rules():
    try:
        with open(BASERATE_FILE) as f:
            return json.load(f).get("rules", [])
    except Exception:
        return []


def parse_baserate(q, desc, end_ts, now):
    for r in _rules():
        try:
            if r.get("n", 0) >= 30 and re.search(r["pattern"], q, re.I):
                return {"kind": "niche", "niche": "baserate", "rule": r["name"], "p0": float(r["p"]),
                        "n_hist": int(r["n"]), "unit": _date_of(end_ts)}
        except Exception:
            continue
    return None


def prob_baserate(spec, cache, http_get, now_ts):
    return {"p": _clip(spec["p0"]), "detail": {"rule": spec["rule"], "n_hist": spec["n_hist"]}}


NICHES = {
    "econ": {"keywords": _ECON_KW, "parse": parse_econ, "prob": prob_econ},
    "baserate": {"keywords": r".", "parse": parse_baserate, "prob": prob_baserate},
}


# ------------------------------------------------------------------ API utilisée par l'agent
def fetch_niche_raw(http_get, gamma, now, names, min_liq=300.0, days_max=45, pages=5):
    """Marchés Gamma ouverts (mêmes paramètres que fetch_open_markets) dont la question passe le filtre d'au moins une niche."""
    pats = [re.compile(NICHES[n]["keywords"], re.I) for n in names if n in NICHES]
    out, off = [], 0
    for _ in range(pages):
        batch = http_get(f"{gamma}/markets", {
            "active": "true", "closed": "false", "limit": 100, "offset": off, "order": "volume24hr", "ascending": "false",
            "liquidity_num_min": min_liq,
            "end_date_min": (now + timedelta(hours=6)).strftime(_FMT),
            "end_date_max": (now + timedelta(days=days_max)).strftime(_FMT)})
        if not batch:
            break
        out += [m for m in batch if any(p.search(m.get("question") or "") for p in pats)]
        off += 100
        if len(batch) < 100:
            break
        time.sleep(0.3)
    return out


def parse_niche_question(q, desc, end_ts, now, names):
    for n in names:
        nic = NICHES.get(n)
        if nic and re.search(nic["keywords"], q, re.I):
            spec = nic["parse"](q, desc, end_ts, now)
            if spec:
                return spec
    return None


def niche_prob(spec, cache, http_get, now_ts):
    nic = NICHES.get(spec.get("niche"))
    if not nic:
        return None
    try:
        return nic["prob"](spec, cache, http_get, now_ts)
    except Exception as e:
        print(f"[NICHE] {spec.get('niche')}: calcul échoué ({e})")
        return None


# ------------------------------------------------------------------ vérification manuelle du parsing
if __name__ == "__main__":
    import requests
    if len(sys.argv) >= 3 and sys.argv[1] == "scan":
        names = sys.argv[2].split(",")
        now = datetime.now(timezone.utc)

        def hg(url, params=None):
            return requests.get(url, params=params, timeout=20).json()
        raw = fetch_niche_raw(hg, "https://gamma-api.polymarket.com", now, names)
        print(f"{len(raw)} marchés passent le filtre mots-clés.")
        for m in raw[:60]:
            end = m.get("endDate")
            ts = datetime.strptime(end, _FMT).replace(tzinfo=timezone.utc).timestamp() if end and end.endswith("Z") and len(end) == 20 else None
            sp = parse_niche_question(m.get("question") or "", m.get("description") or "", ts, now, names)
            print(("OK  " if sp else "NON ") + (m.get("question") or "")[:90], "->", sp or "")
    else:
        print("usage: python niche_markets.py scan econ[,baserate]")
