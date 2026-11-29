"""
Module actions / indices / matières premières pour polymarket_agent.py — marchés de CLÔTURE à une date donnée.

Familles gérées (parsing déterministe, pas de LLM), toutes sur la clôture du jour D:
  above    "Will the S&P 500 (SPX) close above 6,000 on November 30?"    P(S_D > K)
  below    "... below ..."                                                  P(S_D < K)
  between  "... between 5,950 and 6,000 ..."                                P(lo <= S_D < hi)
Actifs: SPX, NDX, DJI (indices US); NVDA, TSLA, AAPL, MSFT, AMZN, GOOGL, META (liste blanche, voir ci-dessous);
or (GC) et pétrole WTI (CL) uniquement si EQUITY_COMMODITIES=1 (approximatif, voir limites).
Les marchés "touche / atteint", intraday, pré-marché ou "Up or Down" sont écartés.

Chaîne: prix spot + clôtures quotidiennes (Yahoo Finance -> Stooq, premier qui répond, sans clé) -> volatilité quotidienne
(mélange EWMA 0.94 et variance 60 jours, prob_engine) -> TEMPS DE BOURSE (calendrier NYSE: week-ends, jours fériés, clôtures
anticipées; la variance s'accumule par jour de bourse, 25% de la variance d'un jour tombe la nuit) -> loi de S_D (Student-t via
prob_engine, comme la crypto) -> probabilité de la tranche.

Limites connues (à lire avant d'interpréter les résultats):
 - Les libellés ci-dessus sont des hypothèses non vérifiées sur le site réel (pas de réseau dans l'environnement de
   développement). Tout libellé non reconnu est ÉCARTÉ, jamais deviné; le premier est affiché dans le journal ([EQUITY-SAMPLE]).
 - Actions individuelles: liste blanche volontairement courte; les publications de résultats (earnings) ne sont PAS connues du
   modèle (sauts de plus de 5-10%): la volatilité est majorée de 15% sans corriger ce risque. Ne montez pas le poids sans preuve.
 - Les indices sont cotés par Yahoo (^GSPC, ^NDX, ^DJI): la source de résolution de Polymarket peut différer légèrement.
 - Yahoo et Stooq sont des endpoints publics NON officiels: ils peuvent changer ou limiter le débit. Si aucun ne répond, le
   marché est ignoré (rien n'est deviné). Stooq ne donne que des clôtures quotidiennes: le spot est alors la dernière clôture et
   la variance écoulée depuis est comptée en plus (plus prudent).
 - Matières premières (EQUITY_COMMODITIES=1): contrats continus (GC=F, CL=F), donc risque de roll de contrat par rapport au contrat
   exact du marché; variance répartie uniformément sur les heures ouvertes (semaine, fermée du vendredi 17h au dimanche 18h ET);
   règlement approximé à 13h30 ET (or) et 14h30 ET (pétrole); jours fériés CME non gérés.
 - La loi est stationnaire: pas de modèle de saut pour les annonces macro (Fed, CPI) ni pour les fermetures exceptionnelles.
"""
import csv
import io
import math
import os
import re
import time
from datetime import date, datetime, time as dtime, timedelta, timezone

import numpy as np

import prob_engine as pe

try:
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")
except Exception:                      # tzdata absent: heure d'hiver fixe (les heures d'été seront décalées d'1h)
    ET = timezone(timedelta(hours=-5))

COMMODITIES_ENABLED = os.environ.get("EQUITY_COMMODITIES", "0") == "1"
SESSION_SHARE = 0.75                    # part de la variance d'un jour de bourse tombant pendant la séance (le reste: la nuit)
BASIS_NOISE = 0.0004                    # bruit de source (indice Yahoo vs source de résolution)
STOCK_VOL_MULT = 1.15                   # majoration de volatilité des actions individuelles (queues, résultats)
VOL_FLOOR_D = 0.003                     # plancher de volatilité quotidienne
MAX_TRADING_DAYS = 6.0                  # au-delà, la volatilité constante n'est plus crédible
QUOTE_TTL_S = 120

# clé -> (regex dans la question en minuscules, symbole Yahoo, symbole Stooq, type)
_ASSETS = {
    "SPX": (r"s&p\s*500|s&p500|\bspx\b|\bsp500\b", "^GSPC", "^spx", "index"),
    "NDX": (r"nasdaq[- ]?100|\bndx\b", "^NDX", "^ndx", "index"),
    "DJI": (r"dow jones|\bdjia\b|\bdow\b", "^DJI", "^dji", "index"),
    "NVDA": (r"\bnvidia\b|\bnvda\b", "NVDA", "nvda.us", "stock"),
    "TSLA": (r"\btesla\b|\btsla\b", "TSLA", "tsla.us", "stock"),
    "AAPL": (r"\bapple\b|\baapl\b", "AAPL", "aapl.us", "stock"),
    "MSFT": (r"\bmicrosoft\b|\bmsft\b", "MSFT", "msft.us", "stock"),
    "AMZN": (r"\bamazon\b|\bamzn\b", "AMZN", "amzn.us", "stock"),
    "GOOGL": (r"\bgoogle\b|\balphabet\b|\bgoogl\b", "GOOGL", "googl.us", "stock"),
    "META": (r"\bmeta\b", "META", "meta.us", "stock"),
    "GOLD": (r"\bgold\b|\(gc\)", "GC=F", "gc.f", "commodity"),
    "OIL": (r"crude oil|\bwti\b|\(cl\)", "CL=F", "cl.f", "commodity"),
}
_SETTLE_ET = {"GOLD": dtime(13, 30), "OIL": dtime(14, 30)}
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december"]
_NUM = r"\$?\s*([\d][\d,]*(?:\.\d+)?)\b"
_REJECT = r"\b(?:hit|hits|reach|reaches|touch|touches|dip|dips|intraday|premarket|pre-market|after[- ]hours|opening|opens?|up or down)\b"
_SAMPLE_LOGGED = False
_CACHE = {}                             # clé actif -> (ts, quote)
_FAIL_UNTIL = {}


# ---------- calendrier NYSE ----------
def _nth_weekday(y, m, wd, n):
    """n-ième jour de semaine `wd` (lundi=0) du mois m; n = -1: le dernier."""
    if n > 0:
        d = date(y, m, 1)
        return d + timedelta(days=(wd - d.weekday()) % 7 + 7 * (n - 1))
    d = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - wd) % 7)


def _easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mo, da = divmod(h + l - 7 * m + 114, 31)
    return date(y, mo, da + 1)


def nyse_holidays(y):
    """Jours fériés NYSE de l'année y (règle d'observation: samedi -> vendredi, dimanche -> lundi; le 1er janvier d'un
    samedi n'est pas reporté au 31 décembre)."""
    hs = set()
    for d, newyear in ((date(y, 1, 1), True), (date(y, 6, 19), False), (date(y, 7, 4), False), (date(y, 12, 25), False)):
        if d.weekday() == 5:
            if not newyear:
                hs.add(d - timedelta(days=1))
        elif d.weekday() == 6:
            hs.add(d + timedelta(days=1))
        else:
            hs.add(d)
    hs |= {_nth_weekday(y, 1, 0, 3), _nth_weekday(y, 2, 0, 3), _easter(y) - timedelta(days=2),
           _nth_weekday(y, 5, 0, -1), _nth_weekday(y, 9, 0, 1), _nth_weekday(y, 11, 3, 4)}
    return hs


def is_trading_day(d):
    return d.weekday() < 5 and d not in nyse_holidays(d.year) and d not in nyse_holidays(d.year + 1)


def session_close(d):
    """Heure de clôture (ET) du jour de bourse d: 13h pour les clôtures anticipées, sinon 16h."""
    early = {_nth_weekday(d.year, 11, 3, 4) + timedelta(days=1)}
    if date(d.year, 12, 24).weekday() < 5:
        early.add(date(d.year, 12, 24))
    if date(d.year, 7, 3).weekday() < 5 and date(d.year, 7, 4).weekday() < 5:
        early.add(date(d.year, 7, 3))
    return dtime(13, 0) if d in early else dtime(16, 0)


def variance_days(ref_ts, end_date):
    """Nombre de 'jours de variance' entre ref_ts et la clôture du jour end_date (1 = un jour de bourse complet, nuit comprise).
    None si la clôture est déjà passée ou si end_date n'est pas un jour de bourse."""
    ref = datetime.fromtimestamp(ref_ts, ET)
    d = ref.date()
    if d > end_date or not is_trading_day(end_date):
        return None
    n = 0.0
    if is_trading_day(d):
        o, c = datetime.combine(d, dtime(9, 30), tzinfo=ET), datetime.combine(d, session_close(d), tzinfo=ET)
        if ref < o:
            n += 1.0
        elif ref < c:
            n += SESSION_SHARE * (c - ref).total_seconds() / (c - o).total_seconds()
    cur = d + timedelta(days=1)
    while cur <= end_date:
        if is_trading_day(cur):
            n += 1.0
        cur += timedelta(days=1)
    return n if n > 0 else None


def last_close_ts(now_ts):
    """Epoch de la dernière clôture de bourse déjà passée."""
    now = datetime.fromtimestamp(now_ts, ET)
    for k in range(0, 12):
        d = now.date() - timedelta(days=k)
        if is_trading_day(d):
            c = datetime.combine(d, session_close(d), tzinfo=ET)
            if c <= now:
                return c.timestamp()
    return None


def futures_variance_days(ref_ts, end_ts):
    """Matières premières: variance répartie uniformément sur les heures ouvertes (fermé du vendredi 17h au dimanche 18h ET),
    en jours de 24h. Pas de 15 minutes."""
    t, tot = ref_ts, 0.0
    while t < end_ts:
        w = datetime.fromtimestamp(t, ET)
        closed = (w.weekday() == 5) or (w.weekday() == 4 and w.hour >= 17) or (w.weekday() == 6 and w.hour < 18)
        if not closed:
            tot += min(900.0, end_ts - t)
        t += 900.0
    return tot / 86400.0


# ---------- parsing ----------
def parse_equity_question(q, desc="", end_ts=None, now=None):
    """Spécification du marché ou None (non reconnu, incohérent avec la date de fin, ou jour non ouvré)."""
    global _SAMPLE_LOGGED
    ql = (q or "").lower()
    if not end_ts or re.search(_REJECT, ql):
        return None
    asset = None
    for key, (pat, _y, _s, kind) in _ASSETS.items():
        if re.search(pat, ql) or (kind == "stock" and re.search(r"\(" + key + r"\)", q or "")):
            asset = key
            break
    if not asset or (_ASSETS[asset][3] == "commodity" and not COMMODITIES_ENABLED):
        return None
    mode, lo, hi = None, None, None
    m = re.search(r"\bbetween\s+" + _NUM + r"\s*(?:and|-|–|—|to)\s*" + _NUM, ql)
    if m:
        lo, hi, mode = float(m.group(1).replace(",", "")), float(m.group(2).replace(",", "")), "between"
        if lo >= hi:
            return None
    if mode is None:
        m = re.search(r"\b(?:above|over|greater than|higher than)\s+" + _NUM, ql)
        if m:
            mode, lo = "above", float(m.group(1).replace(",", ""))
    if mode is None:
        m = re.search(r"\b(?:below|under|less than|lower than)\s+" + _NUM, ql)
        if m:
            mode, hi = "below", float(m.group(1).replace(",", ""))
    md = re.search(r"\bon\s+([a-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b", ql)
    if mode is None or not md:
        if not _SAMPLE_LOGGED and asset:
            _SAMPLE_LOGGED = True
            print(f"[EQUITY-SAMPLE] Libellé non reconnu | Q: {q!r} | DESC: {(desc or '')[:200]!r}", flush=True)
        return None
    tok = md.group(1)
    mon = next((i + 1 for i, n in enumerate(_MONTHS) if tok == n or tok == n[:3] or (tok == "sept" and n == "september")), None)
    if mon is None:
        return None
    end_local = datetime.fromtimestamp(end_ts, ET).date()
    target = None
    for y in (end_local.year - 1, end_local.year, end_local.year + 1):
        try:
            d = date(y, mon, int(md.group(2)))
        except ValueError:
            continue
        if abs((d - end_local).days) <= 1:
            target = d
    if target is None:
        return None                                     # date de la question != date de fin du marché
    if _ASSETS[asset][3] != "commodity" and not is_trading_day(target):
        return None
    dl = (desc or "").lower()
    src = next((s for s in ("yahoo", "nasdaq", "nyse", "s&p", "cme", "bloomberg", "refinitiv") if s in dl), "")
    return {"kind": "equity", "asset": asset, "atype": _ASSETS[asset][3], "mode": mode, "lo": lo, "hi": hi,
            "end_ts": float(end_ts), "date": target.isoformat(), "src": src}


# ---------- données ----------
def _text_get(url, params=None):
    import requests
    r = requests.get(url, params=params, timeout=12, headers={"User-Agent": "Mozilla/5.0 (compatible; pm-paper-agent/0.1)"})
    r.raise_for_status()
    return r.text


def _yahoo(get_text, asset, now_ts):
    import json
    sym = _ASSETS[asset][1]
    d = json.loads(get_text(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", {"range": "6mo", "interval": "1d"}))
    res = d["chart"]["result"][0]
    meta = res["meta"]
    spot, spot_ts = float(meta["regularMarketPrice"]), float(meta["regularMarketTime"])
    ts, cl = res["timestamp"], res["indicators"]["quote"][0]["close"]
    pairs = [(datetime.fromtimestamp(t, ET).date(), float(c)) for t, c in zip(ts, cl) if c is not None]
    # la dernière barre est incomplète tant que la séance est en cours: elle ne sert pas à estimer la volatilité
    sd = datetime.fromtimestamp(spot_ts, ET)
    if pairs and pairs[-1][0] == sd.date() and is_trading_day(sd.date()) and \
            sd < datetime.combine(sd.date(), session_close(sd.date()), tzinfo=ET):
        pairs = pairs[:-1]
    return {"closes": [c for _, c in pairs], "spot": spot, "spot_ts": spot_ts, "source": "yahoo"}


def _stooq(get_text, asset, now_ts):
    rows = list(csv.DictReader(io.StringIO(get_text("https://stooq.com/q/d/l/", {"s": _ASSETS[asset][2], "i": "d"}))))
    rows = [(date.fromisoformat(r["Date"]), float(r["Close"])) for r in rows if r.get("Close") not in (None, "", "null")]
    rows.sort()
    if not rows:
        raise ValueError("Stooq vide")
    d_last = rows[-1][0]
    close_ts = datetime.combine(d_last, session_close(d_last) if _ASSETS[asset][3] != "commodity" else dtime(16, 0),
                                tzinfo=ET).timestamp()
    return {"closes": [c for _, c in rows[-120:]], "spot": rows[-1][1], "spot_ts": close_ts, "source": "stooq"}


def _valid(q, asset, now_ts):
    if not q or len(q["closes"]) < 30 or not (q["spot"] > 0) or any(c <= 0 for c in q["closes"]):
        return False
    if q["spot_ts"] > now_ts + 600:
        return False
    if _ASSETS[asset][3] == "commodity":
        return now_ts - q["spot_ts"] <= 4 * 86400
    lc = last_close_ts(now_ts)
    return lc is None or q["spot_ts"] >= lc - 3600            # la donnée doit inclure la dernière clôture connue


def fetch_quote(asset, now_ts=None, get_text=None):
    """Spot + clôtures quotidiennes: Yahoo puis Stooq. Cache 2 min; pause 5 min si tout échoue."""
    now_ts = time.time() if now_ts is None else now_ts
    get_text = get_text or _text_get
    hit = _CACHE.get(asset)
    if hit and now_ts - hit[0] < QUOTE_TTL_S:
        return hit[1]
    if now_ts < _FAIL_UNTIL.get(asset, 0.0) or asset not in _ASSETS:
        return None
    errs = []
    for name, fn in (("yahoo", _yahoo), ("stooq", _stooq)):
        try:
            q = fn(get_text, asset, now_ts)
            if _valid(q, asset, now_ts):
                _CACHE[asset] = (now_ts, q)
                return q
            errs.append(f"{name}: données périmées/invalides")
        except Exception as e:
            errs.append(f"{name}: {str(e)[:50]}")
    _FAIL_UNTIL[asset] = now_ts + 300
    print(f"[EQUITY] Aucune source de prix pour {asset} ({' | '.join(errs)}): suspendu 5 minutes.")
    return None


def fetch_equity_raw(http_get, gamma, now=None):
    """Scan des marchés actifs sur Gamma pour les actifs gérés (par tag), dédoublonnés. Les tags sont des hypothèses:
    les marchés manqués par ce scan sont tout de même repris via le scan générique de l'agent."""
    out = {}
    pats = [re.compile(p, re.I) for key, (p, _y, _s, kind) in _ASSETS.items() if kind != "commodity" or COMMODITIES_ENABLED]
    for tag in ("stocks", "indices", "finance", "commodities"):
        try:
            batch = http_get(f"{gamma}/events", {"active": "true", "closed": "false", "tag_slug": tag, "limit": 100}) or []
        except Exception as e:
            print(f"[EQUITY-DBG] Erreur scan events ({tag}): {e}")
            continue
        for ev in batch:
            for m in ev.get("markets") or []:
                qq = m.get("question") or ""
                if re.search(r"\b(?:above|below|over|under|between|close)\b", qq, re.I) and any(p.search(qq) for p in pats):
                    m = dict(m)
                    m["events"] = [{"id": ev.get("id")}]
                    out[str(m.get("id"))] = m
    print(f"[EQUITY-DBG] {len(out)} marchés actions/indices bruts trouvés sur Gamma.")
    return list(out.values())


# ---------- probabilités ----------
def equity_prob(spec, quote, now_ts=None):
    """Probabilité YES. None si hors horizon, données périmées ou clôture déjà passée (jamais deviné)."""
    now_ts = time.time() if now_ts is None else now_ts
    if not quote or spec.get("kind") != "equity":
        return None
    asset, end_date = spec["asset"], date.fromisoformat(spec["date"])
    commodity = _ASSETS[asset][3] == "commodity"
    if commodity:
        close_t = _SETTLE_ET.get(asset, dtime(16, 0))
        end_ts = datetime.combine(end_date, close_t, tzinfo=ET).timestamp()
        if now_ts >= end_ts or end_date.weekday() >= 5:
            return None
        n = futures_variance_days(quote["spot_ts"], end_ts)
    else:
        if now_ts >= datetime.combine(end_date, session_close(end_date), tzinfo=ET).timestamp():
            return None
        n = variance_days(quote["spot_ts"], end_date)
    if not n or n < 0.02 or n > MAX_TRADING_DAYS:
        return None
    closes = np.array(quote["closes"], float)
    v = pe.blend_var(np.diff(np.log(closes)), window=60)
    if v is None:
        return None
    sd = max(VOL_FLOOR_D, math.sqrt(v)) * (STOCK_VOL_MULT if _ASSETS[asset][3] == "stock" else 1.0)
    s = math.sqrt(sd * sd * n + BASIS_NOISE ** 2)
    p = pe.terminal_prob(spec["mode"], quote["spot"], s, spec.get("lo"), spec.get("hi"))
    return {"p": float(min(max(p, 0.005), 0.995)), "spot": float(quote["spot"]), "n_days": round(n, 3),
            "sigma_d": round(sd, 5), "source": quote["source"]}


# ---------- tests internes (sans réseau): python equity_markets.py ----------
def selftest():
    D = date
    # calendrier: jours fériés NYSE 2026 connus
    h26 = nyse_holidays(2026)
    for d in (D(2026, 1, 1), D(2026, 1, 19), D(2026, 2, 16), D(2026, 4, 3), D(2026, 5, 25), D(2026, 6, 19), D(2026, 7, 3),
              D(2026, 9, 7), D(2026, 11, 26), D(2026, 12, 25)):
        assert d in h26, d
    assert not is_trading_day(D(2026, 11, 28)) and is_trading_day(D(2026, 11, 30)) and not is_trading_day(D(2026, 11, 26))
    assert D(2027, 12, 31) not in nyse_holidays(2027) and D(2022, 12, 26) in nyse_holidays(2022)      # 1er janvier 2028 un samedi: pas de report
    assert is_trading_day(D(2027, 12, 31)) and not is_trading_day(D(2022, 12, 26))
    assert session_close(D(2026, 11, 27)) == dtime(13, 0) and session_close(D(2026, 12, 24)) == dtime(13, 0)
    assert session_close(D(2026, 11, 30)) == dtime(16, 0)

    at = lambda y, m, d, h, mi=0: datetime(y, m, d, h, mi, tzinfo=ET).timestamp()
    # variance_days: du vendredi 16h au lundi 16h = 1 jour (le lundi complet), du lundi 10h au lundi 16h = fraction de séance
    assert variance_days(at(2026, 11, 20, 16), D(2026, 11, 23)) == 1.0
    assert variance_days(at(2026, 11, 28, 12), D(2026, 11, 30)) == 1.0                                 # samedi -> lundi
    assert variance_days(at(2026, 11, 25, 17), D(2026, 11, 27)) == 1.0                                 # jeudi Thanksgiving: férié
    x = variance_days(at(2026, 11, 30, 12, 45), D(2026, 11, 30))
    assert abs(x - SESSION_SHARE * 3.25 / 6.5) < 1e-9, x                                               # mi-séance
    assert variance_days(at(2026, 11, 30, 8), D(2026, 11, 30)) == 1.0                                  # avant l'ouverture
    assert variance_days(at(2026, 11, 30, 16, 30), D(2026, 11, 30)) is None                            # clôture passée
    assert variance_days(at(2026, 11, 30, 12), D(2026, 11, 28)) is None                                # date de fin passée
    assert last_close_ts(at(2026, 11, 28, 12)) == at(2026, 11, 27, 13)                                 # clôture anticipée du 27
    # futures: week-end exclu (vendredi 16h -> lundi 14h30 ≈ 1h + lundi 0h-14h30 ... = ~ 1 + 0.77 jour)
    fv = futures_variance_days(at(2026, 11, 27, 16), at(2026, 11, 30, 14, 30))
    assert 0.6 < fv < 1.0 + 1e-9, fv
    assert futures_variance_days(at(2026, 11, 28, 10), at(2026, 11, 29, 12)) == 0.0                    # sam -> dim midi: fermé

    # parsing
    now = at(2026, 11, 27, 12)
    end = at(2026, 11, 30, 16)
    P = lambda q, e=end: parse_equity_question(q, "", e, now)
    a = P("Will the S&P 500 (SPX) close above 6,000 on November 30?")
    assert a and a["asset"] == "SPX" and a["mode"] == "above" and a["lo"] == 6000 and a["date"] == "2026-11-30"
    assert P("Will NVIDIA (NVDA) close above $140 on November 30?")["asset"] == "NVDA"
    assert P("Will Tesla close below $400 on Nov 30?")["mode"] == "below"
    b = P("Will the Nasdaq-100 close between 21,000 and 21,200 on November 30?")
    assert b and b["mode"] == "between" and (b["lo"], b["hi"]) == (21000, 21200)
    assert P("Will the S&P 500 close above 6,000 on November 25?") is None                              # date incohérente
    assert P("Will the S&P 500 hit 6,000 on November 30?") is None                                      # touch écarté
    assert P("Will the S&P 500 open above 6,000 on November 30?") is None
    assert P("Will SPX be Up or Down on November 30?") is None
    assert P("Will Bitcoin be above $98,000 on November 30?") is None
    assert P("Will the S&P 500 close above 6,000 on November 28?", at(2026, 11, 28, 16)) is None        # samedi: pas de bourse
    assert P("Will gold close above $4,000 on November 30?") is None                                    # matières premières désactivées
    global COMMODITIES_ENABLED
    COMMODITIES_ENABLED = True
    g = parse_equity_question("Will gold (GC) settle above $4,000 on November 30?", "", at(2026, 11, 30, 14, 30), now)
    assert g and g["asset"] == "GOLD" and g["atype"] == "commodity"
    COMMODITIES_ENABLED = False

    # données: Yahoo simulé puis repli Stooq
    rng = np.random.default_rng(3)
    px = 6000.0 * np.exp(np.cumsum(rng.normal(0.0, 0.01, 120)))
    days = []
    d0 = D(2026, 11, 27)
    while len(days) < 120:
        if is_trading_day(d0):
            days.append(d0)
        d0 -= timedelta(days=1)
    days = sorted(days)
    import json
    ts_list = [at(d.year, d.month, d.day, 16) for d in days]
    spot_ts = at(2026, 11, 27, 13)

    def yahoo(url, params=None):
        assert "yahoo" in url
        return json.dumps({"chart": {"result": [{"meta": {"regularMarketPrice": float(px[-1]), "regularMarketTime": spot_ts},
                                                 "timestamp": ts_list, "indicators": {"quote": [{"close": [float(c) for c in px]}]}}]}})
    _CACHE.clear()
    _FAIL_UNTIL.clear()
    qy = fetch_quote("SPX", at(2026, 11, 28, 12), yahoo)
    assert qy and qy["source"] == "yahoo" and abs(qy["spot"] - px[-1]) < 1e-9 and len(qy["closes"]) == 120

    csv_txt = "Date,Open,High,Low,Close,Volume\n" + "\n".join(f"{d.isoformat()},0,0,0,{c:.2f},0" for d, c in zip(days, px))

    def stooq_only(url, params=None):
        if "yahoo" in url:
            raise RuntimeError("HTTP 429")
        return csv_txt
    _CACHE.clear()
    qs = fetch_quote("SPX", at(2026, 11, 28, 12), stooq_only)
    assert qs and qs["source"] == "stooq" and qs["spot_ts"] == at(2026, 11, 27, 13)                    # clôture anticipée
    _CACHE.clear()
    stale = "Date,Open,High,Low,Close,Volume\n" + "\n".join(f"{d.isoformat()},0,0,0,{c:.2f},0" for d, c in list(zip(days, px))[:-5])
    assert fetch_quote("SPX", at(2026, 11, 28, 12), lambda u, p=None: (_ for _ in ()).throw(RuntimeError("x")) if "yahoo" in u else stale) is None
    assert fetch_quote("SPX", at(2026, 11, 28, 12) + 60, stooq_only) is None                                  # en pause 5 min
    _CACHE.clear()
    _FAIL_UNTIL.clear()

    # probabilités
    S = qy["spot"]
    sp = lambda mode, lo=None, hi=None, asset="SPX": {"kind": "equity", "asset": asset, "atype": _ASSETS[asset][3], "mode": mode,
                                                       "lo": lo, "hi": hi, "date": "2026-11-30", "end_ts": end}
    nowp = at(2026, 11, 28, 12)
    pa = lambda K: equity_prob(sp("above", lo=K), qy, nowp)["p"]
    assert abs(pa(S) - 0.5) < 0.06 and pa(S * 0.97) > pa(S) > pa(S * 1.03)
    bl = equity_prob(sp("below", hi=S), qy, nowp)["p"]
    assert abs(bl + pa(S) - 1.0) < 1e-9
    r = equity_prob(sp("above", lo=S), qy, nowp)
    assert r["n_days"] == 1.0 and r["source"] == "yahoo"
    assert equity_prob(sp("above", lo=S), qy, at(2026, 11, 30, 17)) is None                              # clôture passée
    far = {**sp("above", lo=S), "date": "2026-12-14", "end_ts": at(2026, 12, 14, 16)}
    assert equity_prob(far, qy, nowp) is None                                                            # > 6 jours de bourse
    # une action est plus dispersée qu'un indice de même volatilité (majoration 15%)
    st = {**sp("above", lo=S * 1.03, asset="NVDA")}
    assert equity_prob(st, qy, nowp)["p"] > equity_prob(sp("above", lo=S * 1.03), qy, nowp)["p"]
    tot = sum(equity_prob(sp("between", lo=lo * S, hi=hi * S), qy, nowp)["p"]
              for lo, hi in zip([0.0001, 0.98, 0.99, 1.0, 1.01, 1.02], [0.98, 0.99, 1.0, 1.01, 1.02, 1000.0]))
    assert 0.97 <= tot <= 1.03, tot
    print("equity_markets selftest OK")


if __name__ == "__main__":
    selftest()
