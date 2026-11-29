"""
Module crypto pour polymarket_agent.py — marchés sur le prix de BTC / ETH / SOL / XRP / DOGE.

Familles de marchés gérées (parsing déterministe de la question, pas de LLM):
  above    "Will the price of Bitcoin be above $98,000 on November 30?"       P(S_T > K)
  below    "... below $90,000 on November 30?"                                P(S_T < K)
  between  "... between $96,000 and $98,000 on November 30?"                  P(lo <= S_T < hi)
  touch_up "Will Bitcoin reach $110,000 in November?"                         P(max sur la période >= K)
  touch_dn "Will Bitcoin dip to $80,000 in November?"                         P(min sur la période <= K)
Les marchés "Up or Down" ne sont pas Yes/No: l'agent les écarte déjà (parse_market).

Chaîne: prix spot + bougies horaires (Binance vision -> Kraken -> Coinbase, premier qui répond) -> volatilité horaire
(mélange EWMA 0.94 et variance 7 jours) -> loi de S_T -> probabilité de la tranche, comparée au prix par l'agent.
  - Terminal (above/below/between): ln S_T de loi Student-t (6 ddl, variance = sigma^2 * tau + bruit de base), martingale
    (médiane légèrement sous le spot). Sans scipy: loi normale.
  - Touch: formule fermée du maximum / minimum d'un mouvement brownien géométrique (sans dérive, sigma majoré de 15% pour les
    queues épaisses). Si le seuil a DÉJÀ été touché dans la période (bougies horaires), le marché est quasi résolu: 0.99.

Limites connues (à lire avant d'interpréter les résultats):
 - Les formulations ci-dessus sont les plus courantes sur Polymarket, mais je n'ai pas pu les vérifier sur le site réel
   (pas de réseau dans l'environnement de développement). Tout ce qui n'est pas reconnu est ÉCARTÉ, jamais deviné, et le
   premier libellé non reconnu est affiché dans le journal ([CRYPTO-SAMPLE]) pour ajuster les regex.
 - L'échéance vient de la date de fin du marché (endDate) et est recoupée avec la date écrite dans la question (tolérance 1 jour).
 - La source de résolution est en général Binance (BTC/USDT, bougie 1 minute à 12:00 ET): nos bougies viennent d'une autre
   place (USD), d'où un bruit de base de 7 points de base ajouté à la variance. Les marchés à échéance de quelques minutes sont
   donc très sensibles à ce biais: horizon minimal de 20 minutes.
 - Les marchés crypto sont les plus arbitrés de Polymarket: attendez-vous à des edges faibles. Le poids de cette source
   démarre bas et ne monte que si son skill LIVE bat le prix (voir crypto_weights dans l'agent).
 - La volatilité est supposée constante sur l'horizon (pas de sauts, pas de publication macro connue).
"""
import math
import re
import time
from datetime import date, datetime, timedelta, timezone

import numpy as np

import prob_engine as pe

try:
    from zoneinfo import ZoneInfo
    _ET = ZoneInfo("America/New_York")
except Exception:                      # tzdata absent: heure d'hiver fixe
    _ET = timezone(timedelta(hours=-5))

BASIS_NOISE = 0.0007                    # écart relatif entre notre place de cotation et la source de résolution
MIN_TAU_H = 1.0 / 3.0                   # horizon minimal (h)
MAX_TAU_H = 168.0                       # horizon maximal (h): au-delà, la volatilité constante n'est plus crédible
VOL_FLOOR_H = 0.0015                    # plancher de volatilité horaire (~14% annualisé)
TOUCH_VOL_MULT = 1.15                   # majoration pour les queues épaisses (formule gaussienne du touch)
CANDLE_TTL_S = 120
IV_WEIGHT = 0.6                         # poids de la volatilité implicite Deribit (DVOL, BTC/ETH) face à la réalisée
DVOL_TTL_S = 600

_ASSETS = [("BTC", r"bitcoin|btc"), ("ETH", r"ethereum|ether|eth"), ("SOL", r"solana|sol"),
           ("XRP", r"xrp"), ("DOGE", r"dogecoin|doge")]
_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december"]
_SYM = {"BTC": ("BTCUSDT", "XBTUSD", "BTC-USD"), "ETH": ("ETHUSDT", "ETHUSD", "ETH-USD"),
        "SOL": ("SOLUSDT", "SOLUSD", "SOL-USD"), "XRP": ("XRPUSDT", "XRPUSD", "XRP-USD"),
        "DOGE": ("DOGEUSDT", "DOGEUSD", "DOGE-USD")}

_NUM = r"\$?\s*([\d][\d,]*(?:\.\d+)?)\s*([km])?\b"
_SAMPLE_LOGGED = False
_CACHE = {}                             # asset -> (ts, candles)
_FAIL_UNTIL = {}                        # asset -> ts jusqu'auquel on ne retente pas
_DVOL = {}                              # asset -> (ts, vol annualisée décimale)
_DVOL_DOWN_UNTIL = 0.0
_DVOL_FAILS = 0


def _num(s, suffix):
    v = float(s.replace(",", ""))
    return v * {"k": 1e3, "m": 1e6}.get((suffix or "").lower(), 1.0)


def _asset(ql):
    for a, pat in _ASSETS:
        if re.search(r"\b(?:" + pat + r")\b", ql):
            return a
    return None


def _month_from_token(tok):
    tok = tok.lower().rstrip(".")
    return next((i + 1 for i, n in enumerate(_MONTHS) if tok == n or tok == n[:3] or (tok == "sept" and n == "september")), None)


def parse_crypto_question(q, desc="", end_ts=None, now=None):
    """Retourne la spécification du marché, ou None si la question n'est pas reconnue ou incohérente avec la date de fin.
    spec = {kind:'crypto', asset, mode, lo, hi, strike, end_ts, date, start_ts, src}"""
    global _SAMPLE_LOGGED
    ql = (q or "").lower()
    asset = _asset(ql)
    if not asset or "$" not in ql or not end_ts:
        return None
    mode, lo, hi, strike = None, None, None, None
    m = re.search(r"\bbetween\s+" + _NUM + r"\s*(?:and|-|–|—|to)\s*" + _NUM, ql)
    if m:
        lo, hi = _num(m.group(1), m.group(2)), _num(m.group(3), m.group(4))
        mode = "between"
        if lo >= hi:
            return None
    if mode is None:
        m = re.search(r"\b(?:dip(?:s)? to|drop(?:s)? to|fall(?:s)? to|dip(?:s)? below|fall(?:s)? below|crash(?:es)? to)\s+" + _NUM, ql)
        if m:
            mode, strike = "touch_dn", _num(m.group(1), m.group(2))
    if mode is None:
        m = re.search(r"\b(?:reach(?:es)?|hit(?:s)?|touch(?:es)?)\s+" + _NUM, ql)
        if m:
            mode, strike = "touch_up", _num(m.group(1), m.group(2))
    if mode is None:
        m = re.search(r"\b(?:above|over|greater than|higher than|exceed(?:s)?)\s+" + _NUM, ql)
        if m:
            mode, lo = "above", _num(m.group(1), m.group(2))
    if mode is None:
        m = re.search(r"\b(?:below|under|less than|lower than)\s+" + _NUM, ql)
        if m:
            mode, hi = "below", _num(m.group(1), m.group(2))
    if mode is None:
        if not _SAMPLE_LOGGED:
            _SAMPLE_LOGGED = True
            print(f"[CRYPTO-SAMPLE] Libellé non reconnu | Q: {q!r} | DESC: {(desc or '')[:200]!r}", flush=True)
        return None

    end_local = datetime.fromtimestamp(end_ts, _ET)
    start_ts = None
    if mode in ("touch_up", "touch_dn"):
        # seule période gérée: "in <mois>" (début = 1er du mois à 00:00 ET); le reste est écarté
        mm = re.search(r"\b(?:in|during)\s+(" + "|".join(_MONTHS) + r")\b", ql)
        if not mm:
            return None
        mon = _MONTHS.index(mm.group(1)) + 1
        ref = datetime.fromtimestamp(end_ts - 60, _ET)             # fin "à minuit" = encore dans le mois
        if ref.month != mon:
            return None
        start_ts = datetime(ref.year, mon, 1, tzinfo=_ET).timestamp()
    else:
        md = re.search(r"\bon\s+([a-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b", ql)
        if not md:
            return None
        mon, day = _month_from_token(md.group(1)), int(md.group(2))
        if mon is None:
            return None
        ok = False
        for y in (end_local.year - 1, end_local.year, end_local.year + 1):
            try:
                if abs((date(y, mon, day) - end_local.date()).days) <= 1:
                    ok = True
            except ValueError:
                pass
        if not ok:                                                  # date de la question != date de fin du marché
            return None
    dl = (desc or "").lower()
    src = next((s for s in ("binance", "coinbase", "chainlink", "kraken", "coingecko") if s in dl), "")
    return {"kind": "crypto", "asset": asset, "mode": mode, "lo": lo, "hi": hi, "strike": strike,
            "end_ts": float(end_ts), "date": end_local.date().isoformat(), "start_ts": start_ts, "src": src}


# ---------- données ----------
def _binance(http_get, asset):
    rows = http_get("https://data-api.binance.vision/api/v3/klines",
                    {"symbol": _SYM[asset][0], "interval": "1h", "limit": 1000})
    return [(r[0] / 1000.0, float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in rows]


def _kraken(http_get, asset):
    d = http_get("https://api.kraken.com/0/public/OHLC", {"pair": _SYM[asset][1], "interval": 60})
    res = (d or {}).get("result") or {}
    key = next((k for k in res if k != "last"), None)
    return [(float(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in res.get(key, [])]


def _coinbase(http_get, asset):
    rows = http_get(f"https://api.exchange.coinbase.com/products/{_SYM[asset][2]}/candles", {"granularity": 3600})
    return sorted((float(r[0]), float(r[3]), float(r[2]), float(r[1]), float(r[4])) for r in rows)     # [t, low, high, open, close]


def _valid(candles, now_ts):
    if not candles or len(candles) < 48:
        return False
    if any(min(c[1:]) <= 0 or not all(math.isfinite(v) for v in c) for c in candles):
        return False
    return now_ts - candles[-1][0] <= 2 * 3600 + 3600           # dernière bougie ouverte il y a <= 3h


def fetch_candles(http_get, asset, now_ts=None):
    """Bougies horaires ascendantes [(t_ouverture, o, h, l, c)], la dernière étant en cours (c = dernier prix).
    Essaie Binance vision, Kraken puis Coinbase; cache 2 min par actif; pause 5 min si tout échoue."""
    now_ts = time.time() if now_ts is None else now_ts
    hit = _CACHE.get(asset)
    if hit and now_ts - hit[0] < CANDLE_TTL_S:
        return hit[1]
    if now_ts < _FAIL_UNTIL.get(asset, 0.0) or asset not in _SYM:
        return None
    errs = []
    for name, fn in (("binance", _binance), ("kraken", _kraken), ("coinbase", _coinbase)):
        try:
            c = fn(http_get, asset)
            c = sorted(c)
            if _valid(c, now_ts):
                _CACHE[asset] = (now_ts, c)
                return c
            errs.append(f"{name}: données invalides")
        except Exception as e:
            errs.append(f"{name}: {str(e)[:60]}")
    _FAIL_UNTIL[asset] = now_ts + 300
    print(f"[CRYPTO] Aucune source de prix pour {asset} ({' | '.join(errs)}): suspendu 5 minutes.")
    return None


def fetch_dvol(http_get, asset, now_ts=None):
    """Volatilité implicite annualisée (décimale, ex. 0.48) de l'indice DVOL de Deribit (BTC et ETH seulement), ou None.
    C'est une vol implicite à 30 jours: à horizon de quelques heures, la structure par terme peut s'en écarter. Cache 10 min,
    pause 10 min après 2 échecs."""
    global _DVOL_DOWN_UNTIL, _DVOL_FAILS
    now_ts = time.time() if now_ts is None else now_ts
    if asset not in ("BTC", "ETH") or now_ts < _DVOL_DOWN_UNTIL:
        return None
    hit = _DVOL.get(asset)
    if hit and now_ts - hit[0] < DVOL_TTL_S:
        return hit[1]
    try:
        d = http_get("https://www.deribit.com/api/v2/public/get_volatility_index_data",
                     {"currency": asset, "start_timestamp": int((now_ts - 6 * 3600) * 1000),
                      "end_timestamp": int(now_ts * 1000), "resolution": "3600"})
        data = ((d or {}).get("result") or {}).get("data") or []
        v = float(data[-1][4]) / 100.0                              # [ts_ms, open, high, low, close] en points de %
        if not (0.10 <= v <= 4.0):
            raise ValueError(f"DVOL hors plage ({v})")
    except Exception as e:
        _DVOL_FAILS += 1
        if _DVOL_FAILS >= 2:
            _DVOL_DOWN_UNTIL = now_ts + 600
            print(f"[CRYPTO] DVOL Deribit indisponible ({str(e)[:60]}): volatilité réalisée seule pendant 10 minutes.")
        return None
    _DVOL_FAILS = 0
    _DVOL[asset] = (now_ts, v)
    return v


def fetch_crypto_raw(http_get, gamma, now=None):
    """Scan des marchés crypto actifs sur Gamma (par tag), dédoublonnés."""
    out = {}
    pat = re.compile(r"\b(?:bitcoin|btc|ethereum|ether|eth|solana|sol|xrp|dogecoin|doge)\b", re.I)
    for tag in ("crypto", "bitcoin", "ethereum"):
        for offset in (0, 100):
            try:
                batch = http_get(f"{gamma}/events", {"active": "true", "closed": "false", "tag_slug": tag,
                                                     "limit": 100, "offset": offset}) or []
            except Exception as e:
                print(f"[CRYPTO-DBG] Erreur scan events ({tag}): {e}")
                break
            for ev in batch:
                for m in ev.get("markets") or []:
                    qq = m.get("question") or ""
                    if "$" in qq and pat.search(qq):
                        m = dict(m)
                        m["events"] = [{"id": ev.get("id")}]
                        out[str(m.get("id"))] = m
            if len(batch) < 100:
                break
    print(f"[CRYPTO-DBG] {len(out)} marchés crypto bruts trouvés sur Gamma.")
    return list(out.values())


# ---------- probabilités ----------
def hourly_vol(candles):
    """Volatilité horaire (log-rendements des clôtures): moitié EWMA 0.94, moitié variance 7 jours. None si trop court."""
    closes = np.array([c[4] for c in candles], float)
    if len(closes) < 48:
        return None
    v = pe.blend_var(np.diff(np.log(closes)), window=168)
    return None if v is None else max(VOL_FLOOR_H, math.sqrt(v))


# alias conservés (tests, compatibilité)
_N = pe.N
_cdf_lnS = pe.cdf_ln
_hit_prob = pe.hit_prob


def crypto_prob(spec, candles, now_ts=None, iv_ann=None):
    """Probabilité YES du marché. None si hors horizon, sans données, ou cas ambigu (jamais deviné).
    iv_ann: vol implicite annualisée (DVOL), mélangée à la vol réalisée avec le poids IV_WEIGHT."""
    now_ts = time.time() if now_ts is None else now_ts
    if not candles or spec.get("kind") != "crypto":
        return None
    tau = (spec["end_ts"] - now_ts) / 3600.0
    if tau < MIN_TAU_H or tau > MAX_TAU_H:
        return None
    sh = hourly_vol(candles)
    if sh is None:
        return None
    used_iv = None
    if iv_ann is not None and 0.10 <= iv_ann <= 4.0:
        used_iv = float(iv_ann)
        sh = (1.0 - IV_WEIGHT) * sh + IV_WEIGHT * used_iv / math.sqrt(8760.0)
    S = candles[-1][4]
    mode = spec["mode"]
    info = {"spot": float(S), "tau_h": round(tau, 2), "sigma_h": round(sh, 5), "vol_ann": round(sh * math.sqrt(8760.0), 3),
            "iv_ann": None if used_iv is None else round(used_iv, 3)}

    if mode in ("touch_up", "touch_dn"):
        K, start = spec["strike"], spec.get("start_ts")
        if not start or candles[0][0] > start + 3600:               # historique insuffisant pour savoir si c'est déjà touché
            return None
        window = [c for c in candles if c[0] >= start - 1]
        if mode == "touch_up":
            hi = max(c[2] for c in window)
            if hi >= K * 1.001:
                return {"p": 0.99, **info}
            if hi >= K:
                return None                                         # touché à moins de 0.1% près: source de résolution décisive
            if K <= S:
                return None
            dist = math.log(K / S)
        else:
            lo = min(c[3] for c in window)
            if lo <= K / 1.001:
                return {"p": 0.99, **info}
            if lo <= K:
                return None
            if K >= S:
                return None
            dist = math.log(S / K)
        p = _hit_prob(dist, sh * TOUCH_VOL_MULT, tau, mode == "touch_up")
        return {"p": float(min(max(p, 0.005), 0.995)), **info}

    s = math.sqrt(sh * sh * tau + BASIS_NOISE ** 2)
    p = pe.terminal_prob(mode, S, s, spec.get("lo"), spec.get("hi"))
    return {"p": float(min(max(p, 0.005), 0.995)), **info}


# ---------- tests internes (sans réseau): python crypto_markets.py ----------
def selftest():
    now = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc).timestamp()
    end = datetime(2026, 11, 30, 12, 0, tzinfo=_ET).timestamp()                      # 30 nov 12:00 ET
    P = lambda q, e=end, d="": parse_crypto_question(q, d, e, now)

    a = P("Will the price of Bitcoin be above $98,000 on November 30?", d="resolves via Binance BTC/USDT")
    assert a and a["mode"] == "above" and a["lo"] == 98000 and a["asset"] == "BTC" and a["src"] == "binance"
    assert P("Bitcoin above $98k on November 30, 12PM ET?")["lo"] == 98000
    b = P("Will the price of Ethereum be between $2,800 and $3,000 on November 30?")
    assert b and b["mode"] == "between" and (b["lo"], b["hi"]) == (2800, 3000) and b["asset"] == "ETH"
    assert P("Will Solana be below $120 on Nov 30?")["mode"] == "below"
    assert P("Will Bitcoin be above $98,000 on November 29?")                         # 1 jour d'écart toléré (UTC / ET)
    assert P("Will Bitcoin be above $98,000 on November 25?") is None                 # date incohérente avec la fin du marché
    assert P("Will Bitcoin be above $98,000?") is None                                # sans date: écarté
    assert P("Will the highest temperature in London be 13°C on November 30?") is None
    assert P("Will Bitcoin be above $98,000 on November 30?", e=None) is None
    end_m = datetime(2026, 12, 1, 0, 0, tzinfo=_ET).timestamp()
    u = P("Will Bitcoin reach $110,000 in November?", e=end_m)
    assert u and u["mode"] == "touch_up" and u["strike"] == 110000
    assert u["start_ts"] == datetime(2026, 11, 1, tzinfo=_ET).timestamp()
    assert P("Will Bitcoin dip to $80,000 in November?", e=end_m)["mode"] == "touch_dn"
    assert P("Will Bitcoin reach $110,000 in December?", e=end_m) is None              # mois != fin du marché
    assert P("Will Bitcoin reach $110,000 by December 15?", e=end_m) is None           # période non gérée

    # bougies synthétiques: marche aléatoire horaire, sigma 0.5%/h, 30 jours, spot ~ 90 000
    rng = np.random.default_rng(7)
    t0 = (now // 3600) * 3600 - 719 * 3600
    px = 90000.0 * np.exp(np.cumsum(rng.normal(0.0, 0.005, 720)))
    px = px * (90000.0 / px[-1])
    cs = []
    for i, c in enumerate(px):
        o = px[i - 1] if i else c
        cs.append((t0 + 3600 * i, o, max(o, c) * 1.001, min(o, c) * 0.999, c))
    sh = hourly_vol(cs)
    assert 0.003 < sh < 0.008, sh
    S = cs[-1][4]
    pa = lambda K, tau=24: crypto_prob({"kind": "crypto", "mode": "above", "lo": K, "end_ts": now + tau * 3600}, cs, now)["p"]
    assert abs(pa(S) - 0.5) < 0.06                                                    # au monnaie: ~50%
    assert pa(S * 0.9) > pa(S) > pa(S * 1.1)
    assert pa(S * 1.5) < 0.05 and pa(S * 0.6) > 0.95
    assert pa(S * 1.05, 6) < pa(S * 1.05, 72)                                         # plus de temps -> plus de chances (hors monnaie)
    below = crypto_prob({"kind": "crypto", "mode": "below", "hi": S, "end_ts": now + 24 * 3600}, cs, now)["p"]
    assert abs(below + pa(S) - 1.0) < 1e-9
    tot = 0.0
    edges = [0.0001, 0.95, 0.97, 0.99, 1.01, 1.03, 1.05, 1000.0]
    for lo, hi in zip(edges[:-1], edges[1:]):
        r = crypto_prob({"kind": "crypto", "mode": "between", "lo": S * lo, "hi": S * hi, "end_ts": now + 24 * 3600}, cs, now)
        tot += r["p"]
    assert 0.97 <= tot <= 1.03, tot                                                   # les tranches se recouvrent à ~100%
    assert crypto_prob({"kind": "crypto", "mode": "above", "lo": S, "end_ts": now + 10 * 86400}, cs, now) is None   # trop loin
    assert crypto_prob({"kind": "crypto", "mode": "above", "lo": S, "end_ts": now + 60}, cs, now) is None           # trop proche

    # touch: formule fermée (limite tau -> infini: S/K) et monotonie
    assert abs(_hit_prob(math.log(1.1), 0.01, 1e9, True) - 1 / 1.1) < 1e-6
    assert abs(_hit_prob(math.log(1.1), 0.01, 1e9, False) - 1.0) < 1e-6
    assert _hit_prob(0.05, 0.01, 100, True) > _hit_prob(0.10, 0.01, 100, True) > _hit_prob(0.15, 0.01, 100, True)
    start = datetime(2026, 11, 20, tzinfo=timezone.utc).timestamp()
    tu = {"kind": "crypto", "mode": "touch_up", "strike": S * 1.10, "start_ts": start, "end_ts": now + 72 * 3600}
    p_touch = crypto_prob(tu, cs, now)["p"]
    p_term = crypto_prob({"kind": "crypto", "mode": "above", "lo": S * 1.10, "end_ts": now + 72 * 3600}, cs, now)["p"]
    assert p_touch > p_term                                                           # toucher >= finir au-dessus
    hi_so_far = max(c[2] for c in cs if c[0] >= start - 1)
    assert crypto_prob({**tu, "strike": hi_so_far * 0.99}, cs, now)["p"] == 0.99     # déjà touché
    assert crypto_prob({**tu, "strike": hi_so_far * 0.9995}, cs, now) is None          # touché à moins de 0.1%: ambigu
    assert crypto_prob({**tu, "start_ts": cs[0][0] - 86400 * 5}, cs, now) is None      # historique insuffisant pour la période
    td = {"kind": "crypto", "mode": "touch_dn", "strike": S * 0.9, "start_ts": start, "end_ts": now + 72 * 3600}
    assert 0.005 <= crypto_prob(td, cs, now)["p"] < 0.5

    # volatilité implicite: mélange et repli
    ps_real = crypto_prob({"kind": "crypto", "mode": "above", "lo": S * 1.05, "end_ts": now + 24 * 3600}, cs, now)
    ps_iv = crypto_prob({"kind": "crypto", "mode": "above", "lo": S * 1.05, "end_ts": now + 24 * 3600}, cs, now, iv_ann=2.0)
    assert ps_iv["iv_ann"] == 2.0 and ps_iv["p"] > ps_real["p"] and ps_real["iv_ann"] is None      # IV élevée -> queue plus grosse
    assert crypto_prob({"kind": "crypto", "mode": "above", "lo": S, "end_ts": now + 24 * 3600}, cs, now, iv_ann=99.0)["iv_ann"] is None
    global _DVOL_DOWN_UNTIL, _DVOL_FAILS
    _DVOL.clear()
    _DVOL_DOWN_UNTIL, _DVOL_FAILS = 0.0, 0
    ok = lambda u, p=None, **kw: {"result": {"data": [[1, 50, 52, 49, 51], [2, 51, 53, 50, 52.5]]}}
    assert fetch_dvol(ok, "BTC", now) == 0.525 and fetch_dvol(ok, "SOL", now) is None             # SOL: pas de DVOL
    _DVOL.clear()
    cnt = []
    def bad_dv(u, p=None, **kw):
        cnt.append(1)
        raise RuntimeError("503")
    assert fetch_dvol(bad_dv, "BTC", now) is None and fetch_dvol(bad_dv, "ETH", now) is None
    n0 = len(cnt)
    assert fetch_dvol(bad_dv, "BTC", now + 5) is None and len(cnt) == n0                          # disjoncteur
    _DVOL_DOWN_UNTIL, _DVOL_FAILS = 0.0, 0
    _DVOL.clear()
    assert fetch_dvol(lambda u, p=None, **kw: {"result": {"data": [[1, 0, 0, 0, 900.0]]}}, "BTC", now) is None   # hors plage
    _DVOL_DOWN_UNTIL, _DVOL_FAILS = 0.0, 0

    # chaîne de sources: Binance bloqué (451) -> Kraken
    _CACHE.clear()
    _FAIL_UNTIL.clear()
    kr = [[c[0], c[1], c[2], c[3], c[4], 0, 0, 0] for c in cs[-200:]]
    seen = []

    def fake(url, params=None, **kw):
        seen.append(url)
        if "binance" in url:
            raise RuntimeError("HTTP 451")
        if "kraken" in url:
            return {"error": [], "result": {"XXBTZUSD": kr, "last": 1}}
        raise AssertionError("coinbase ne devrait pas être appelé")
    got = fetch_candles(fake, "BTC", now)
    assert got and len(got) == 200 and got[-1][4] == S and "kraken" in seen[-1]
    n = len(seen)
    assert fetch_candles(fake, "BTC", now + 30) is got and len(seen) == n               # cache
    # tout échoue: pause
    _CACHE.clear()
    assert fetch_candles(lambda u, p=None, **kw: (_ for _ in ()).throw(RuntimeError("x")), "ETH", now) is None
    assert fetch_candles(fake, "ETH", now + 10) is None                                  # en pause
    _CACHE.clear()
    _FAIL_UNTIL.clear()
    print("crypto_markets selftest OK")


if __name__ == "__main__":
    selftest()
