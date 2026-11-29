"""
Observations METAR pour les marchés "Highest temperature in <ville> on <date>?" dont l'échéance est AUJOURD'HUI (lead 0).

Pourquoi: weather_markets.weather_prob ignore le maximum déjà relevé à la station, alors que le prix du marché l'intègre.
Une tranche déjà dépassée par le maximum observé est impossible, et en fin d'après-midi le maximum final est presque connu.

Modèle: le maximum final T = max(M, X)
  - M = maximum déjà observé à la station aujourd'hui (jour LOCAL de la station), connu avec certitude;
  - X = maximum des observations restantes, modélisé par une loi normale dont la moyenne et l'écart-type dépendent de
    l'heure locale (avant 15h: prévision du jour; après 18h: dernière température observée, écart-type faible).
  Comme M et X sont indépendants: P(T <= x) = 1[x >= M] * P(X <= x). La tranche [lo, hi] (arrondi à l'entier) a donc
  pour probabilité F(hi + 0.5) - F(lo - 0.5).

Source: aviationweather.gov (API publique du NOAA, sans clé, JSON). Les METAR sont horaires (+ SPECI): le maximum des
METAR est aussi, à peu de chose près, ce que Wunderground affiche pour l'aéroport, ce qui est la source de résolution.

Limites connues (à lire avant d'interpréter les résultats):
 - Wunderground affiche des degrés entiers convertis depuis le METAR (°C entiers pour les stations hors USA, °F convertis pour
   les USA): l'arrondi de conversion peut décaler le résultat d'un degré F. Les tranches étroites en °F sont donc moins sûres.
 - L'heure du pic (15h locale) est une constante: elle est plus tardive en été et sous les tropiques humides.
 - Le format JSON d'aviationweather.gov n'a pas été vérifié ici (pas de réseau dans l'environnement de développement):
   le parsing est tolérant (obsTime en epoch OU reportTime en ISO, temp en °C) et ne produit RIEN en cas de doute.
 - Si le marché est peu liquide, le prix peut ne pas refléter les observations: c'est justement l'edge visé, mais aussi
   le cas où un METAR erroné coûte le plus cher. Le garde-fou "dernière obs <= 3h" limite le risque de données périmées.
"""
import math
import time
from datetime import datetime, timezone

import weather_markets as wm

METAR_URL = "https://aviationweather.gov/api/data/metar"
MAX_OBS_AGE_S = 3 * 3600            # dernière observation trop ancienne -> on n'utilise pas l'intraday
MIN_OBS = 3                         # nombre minimal d'observations du jour local
PEAK_HOUR = 15.0                    # heure locale typique du maximum
CACHE_TTL_S = 300

_CACHE = {}                         # icao -> (ts, liste d'obs brutes)
_FAIL_STREAK = 0
_DOWN_UNTIL = 0.0


def _conv(c, unit):
    return c * 1.8 + 32.0 if unit == "F" else c


def local_hour(now_ts, utc_offset_s):
    return ((now_ts + utc_offset_s) % 86400.0) / 3600.0


def _obs_ts(row):
    """Epoch (s) d'une observation METAR, tolérant sur le format; None si illisible."""
    v = row.get("obsTime")
    if isinstance(v, (int, float)) and v > 1e9:
        return float(v)
    s = row.get("reportTime") or row.get("obsTime")
    if isinstance(s, str):
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            return None
    return None


def parse_metar_rows(rows, utc_offset_s, local_date_iso, now_ts):
    """Garde les observations du jour LOCAL de la station et retourne un résumé, ou None si trop pauvre / périmé.
    -> {'max_c', 'last_c', 'last_ts', 'n'}"""
    pts = []
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        t, c = _obs_ts(r), r.get("temp")
        if t is None or not isinstance(c, (int, float)) or isinstance(c, bool) or not (-80.0 <= c <= 60.0):
            continue
        if t > now_ts + 600:                      # observation "dans le futur": donnée suspecte
            continue
        day = datetime.fromtimestamp(t + utc_offset_s, timezone.utc).date().isoformat()
        if day == local_date_iso:
            pts.append((t, float(c)))
    if len(pts) < MIN_OBS:
        return None
    pts.sort()
    last_ts, last_c = pts[-1]
    if now_ts - last_ts > MAX_OBS_AGE_S:
        return None
    return {"max_c": max(c for _, c in pts), "last_c": last_c, "last_ts": last_ts, "n": len(pts)}


def fetch_metar(http_get, icao, utc_offset_s, local_date_iso, now_ts=None):
    """Observations METAR du jour local, avec cache 5 min par station et disjoncteur (2 échecs -> pause 10 min)."""
    global _FAIL_STREAK, _DOWN_UNTIL
    now_ts = time.time() if now_ts is None else now_ts
    if now_ts < _DOWN_UNTIL or utc_offset_s is None or not local_date_iso:
        return None
    hit = _CACHE.get(icao)
    if hit and now_ts - hit[0] < CACHE_TTL_S:
        rows = hit[1]
    else:
        try:
            try:
                rows = http_get(METAR_URL, {"ids": icao, "format": "json", "hours": 36}, retries=1, timeout=10)
            except TypeError:                     # http_get sans retries/timeout (tests)
                rows = http_get(METAR_URL, {"ids": icao, "format": "json", "hours": 36})
        except Exception as e:
            _FAIL_STREAK += 1
            if _FAIL_STREAK >= 2:
                _DOWN_UNTIL = now_ts + 600
                print(f"[METAR] aviationweather.gov injoignable ({e}): intraday suspendu 10 minutes.")
            return None
        _FAIL_STREAK = 0
        rows = rows if isinstance(rows, list) else []
        _CACHE[icao] = (now_ts, rows)
    return parse_metar_rows(rows, utc_offset_s, local_date_iso, now_ts)


def _remaining_max_law(mu_c, k, obs, hour):
    """Loi (moyenne, écart-type) en °C du maximum des observations RESTANTES, selon l'heure locale."""
    last = obs["last_c"]
    s_morning = max(0.5, k * wm.prior_sigma_c(0) * min(1.0, max(0.4, (PEAK_HOUR - hour) / 9.0)))
    if hour < PEAK_HOUR:
        return mu_c, s_morning
    if hour >= 18.0:
        return last, 0.4
    w = (18.0 - hour) / (18.0 - PEAK_HOUR)        # 1 à 15h, 0 à 18h
    return w * mu_c + (1.0 - w) * last, 0.4 + 0.1 * w


def weather_prob_intraday(spec, fc, obs, cal=(0.0, 1.0), now_ts=None):
    """Probabilité de la tranche pour un marché dont l'échéance est le jour local de la station (lead 0).
    Même format de retour que weather_markets.weather_prob. None si hors lead 0 ou sans observation exploitable."""
    mu_c = (fc or {}).get("mu", {}).get(spec["date"])
    off = (fc or {}).get("utc_offset")
    if mu_c is None or obs is None or off is None or not fc.get("today") or spec["date"] != fc["today"]:
        return None
    now_ts = time.time() if now_ts is None else now_ts
    hour = local_hour(now_ts, off)
    bias, k = cal
    mean_c, s_c = _remaining_max_law(mu_c + bias, k, obs, hour)
    unit = spec["unit"]
    mean, s = _conv(mean_c, unit), s_c * (1.8 if unit == "F" else 1.0)
    m = _conv(obs["max_c"], unit)

    def F(x):                                      # P(T <= x), T = max(M, X)
        return 0.0 if x < m else wm._cdf(x, mean, s)

    a = 0.0 if spec["lo"] is None else F(spec["lo"] - 0.5)
    b = 1.0 if spec["hi"] is None else F(spec["hi"] + 0.5)
    p = max(0.0, b - a)
    return {"p": float(min(max(p, 0.005), 0.995)), "mu_c": float(mu_c), "lead": 0, "sigma_c": float(s_c),
            "intraday": True, "obs_max_c": float(obs["max_c"]), "obs_n": int(obs["n"]), "local_hour": round(hour, 1)}


# ---------- tests internes (sans réseau): python metar_obs.py ----------
def selftest():
    off = -5 * 3600                                # New York en hiver
    now = datetime(2026, 11, 29, 20, 55, tzinfo=timezone.utc).timestamp()      # 15h55 locale
    day = "2026-11-29"

    def row(h_utc, t):
        return {"obsTime": int(datetime(2026, 11, 29, h_utc, 51, tzinfo=timezone.utc).timestamp()), "temp": t}

    rows = [row(h, t) for h, t in [(5, 3), (9, 4), (13, 8), (15, 12), (17, 14), (19, 15), (20, 14)]]
    rows.append({"obsTime": int(datetime(2026, 11, 28, 22, 51, tzinfo=timezone.utc).timestamp()), "temp": 30})  # hier: exclu
    rows.append({"obsTime": int(now) + 7200, "temp": 40})                                                       # futur: exclu
    rows.append({"obsTime": "n/a", "temp": 40})                                                                 # illisible
    rows.append({"reportTime": "2026-11-29T20:00:00Z", "temp": None})                                           # sans temp
    ob = parse_metar_rows(rows, off, day, now)
    assert ob and ob["max_c"] == 15 and ob["last_c"] == 14 and ob["n"] == 7, ob
    assert parse_metar_rows(rows[:2], off, day, now) is None                                   # < MIN_OBS
    assert parse_metar_rows(rows[:7], off, day, now + 5 * 3600) is None                            # dernière obs périmée
    assert parse_metar_rows([{"reportTime": "2026-11-29T19:00:00Z", "temp": 7}] * 3, off, day, now)["max_c"] == 7

    fc = {"mu": {day: 15.0}, "today": day, "utc_offset": off}
    def spec(lo, hi, unit="C"):
        return {"date": day, "unit": unit, "lo": lo, "hi": hi}

    bands = [spec(None, 12), spec(13, 13), spec(14, 14), spec(15, 15), spec(16, 16), spec(17, 17), spec(18, None)]
    ps = [weather_prob_intraday(b, fc, ob, now_ts=now) for b in bands]
    assert all(p and p["intraday"] and p["lead"] == 0 for p in ps)
    assert ps[0]["p"] == 0.005 and ps[1]["p"] == 0.005 and ps[2]["p"] == 0.005         # sous le max observé (15): impossible
    tot = sum(p["p"] for p in ps)
    assert 0.98 <= tot <= 1.05, tot                                                    # (planchers 0.005 compris)
    assert ps[3]["p"] > ps[4]["p"] > ps[5]["p"]                                        # 15 (max déjà atteint) > 16 > 17
    # 20h locale: le max est quasi figé
    late = datetime(2026, 11, 30, 1, 30, tzinfo=timezone.utc).timestamp()               # 20h30 locale le 29
    ob2 = dict(ob, last_ts=late - 1800)
    p_late = weather_prob_intraday(spec(15, 15), fc, ob2, now_ts=late)
    assert p_late["p"] > 0.85, p_late
    # °F: max 15 °C = 59 °F; la tranche 56-57 °F est impossible, 58-59 °F est la plus probable
    pf = [weather_prob_intraday(spec(lo, hi, "F"), fc, ob2, now_ts=late)["p"] for lo, hi in [(56, 57), (58, 59), (60, 61)]]
    assert pf[0] == 0.005 and pf[1] > pf[2]
    # autre jour que 'today' ou sans offset: pas d'intraday
    assert weather_prob_intraday({**spec(15, 15), "date": "2026-11-30"}, fc, ob, now_ts=now) is None
    assert weather_prob_intraday(spec(15, 15), {**fc, "utc_offset": None}, ob, now_ts=now) is None
    # disjoncteur
    global _FAIL_STREAK, _DOWN_UNTIL
    _CACHE.clear()
    _FAIL_STREAK, _DOWN_UNTIL = 0, 0.0
    calls = []

    def bad(u, q, **kw):
        calls.append(1)
        raise RuntimeError("down")
    assert fetch_metar(bad, "KLGA", off, day, now) is None and fetch_metar(bad, "KJFK", off, day, now) is None
    n = len(calls)
    assert fetch_metar(bad, "KORD", off, day, now) is None and len(calls) == n          # suspendu
    _FAIL_STREAK, _DOWN_UNTIL = 0, 0.0
    _CACHE.clear()
    assert fetch_metar(lambda u, q, **kw: rows, "KLGA", off, day, now)["max_c"] == 15
    _CACHE.clear()
    print("metar_obs selftest OK")


if __name__ == "__main__":
    selftest()
