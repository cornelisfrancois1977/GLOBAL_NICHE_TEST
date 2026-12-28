"""
Observations METAR pour les marchés "Highest temperature in <ville> on <date>?" dont l'échéance est AUJOURD'HUI (lead 0).

Modèle: le maximum final T = max(M, X)
  - M = maximum déjà observé à la station aujourd'hui (jour LOCAL de la station), extrait au 0.1°C près via les
    remarques METAR (groupes TsnTTT et 1snTTT) lorsque disponibles;
  - X = maximum des observations restantes, piloté par la courbe horaire restante (rem_mu / rem_std) et les membres
    d'ensemble Open-Meteo, avec transition lisse vers la dernière température observée en fin d'après-midi.
  Comme M et X sont indépendants: P(T <= x) = 1[x >= M] * P(X <= x). La tranche [lo, hi] a donc pour probabilité
  F(hi + 0.5) - F(lo - 0.5).
"""
import math
import re
import time
from datetime import datetime, timezone

import numpy as np
import weather_markets as wm

METAR_URL = "https://aviationweather.gov/api/data/metar"
MAX_OBS_AGE_S = 3 * 3600            # dernière observation trop ancienne -> on n'utilise pas l'intraday
MIN_OBS = 3                         # nombre minimal d'observations du jour local
PEAK_HOUR = 15.0                    # heure locale typique du maximum (repli si courbe horaire absente)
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


def _parse_precise_temp(row):
    """
    Retourne (temp_instantanee_c, temp_max_obs_c) au 0.1°C près si les remarques RMK sont présentes.
    - Groupe T02560183 -> température exacte = +25.6°C
    - Groupe 10264     -> maximum sur les 6 dernières heures = +26.4°C
    """
    c = row.get("temp")
    inst = float(c) if isinstance(c, (int, float)) and not isinstance(c, bool) else None
    raw = row.get("rawOb") or ""
    if not isinstance(raw, str) or not raw:
        return inst, inst

    # Groupe TsnTTT (température horaire exacte au dixième de °C)
    mt = re.search(r"\bT([01])(\d{3})(?:[01]\d{3})?\b", raw)
    if mt:
        sign = -1.0 if mt.group(1) == "1" else 1.0
        t_exact = sign * int(mt.group(2)) / 10.0
        if -80.0 <= t_exact <= 60.0:
            inst = t_exact

    peak = inst
    # Groupe 1snTTT dans RMK (maximum 6 heures au dixième de °C)
    m6 = re.search(r"\bRMK\b.*?\b1([01])(\d{3})\b", raw)
    if m6:
        sign = -1.0 if m6.group(1) == "1" else 1.0
        t_6h = sign * int(m6.group(2)) / 10.0
        if -80.0 <= t_6h <= 60.0:
            peak = t_6h if peak is None else max(peak, t_6h)

    return inst, peak


def parse_metar_rows(rows, utc_offset_s, local_date_iso, now_ts):
    """Garde les observations du jour LOCAL de la station et retourne un résumé, ou None si trop pauvre / périmé.
    -> {'max_c', 'last_c', 'last_ts', 'n'}"""
    pts = []
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        t = _obs_ts(r)
        inst_c, peak_c = _parse_precise_temp(r)
        if t is None or inst_c is None or not (-80.0 <= inst_c <= 60.0):
            continue
        if t > now_ts + 600:                      # observation "dans le futur": donnée suspecte
            continue
        day = datetime.fromtimestamp(t + utc_offset_s, timezone.utc).date().isoformat()
        if day == local_date_iso:
            pts.append((t, inst_c, peak_c if peak_c is not None else inst_c))
    if len(pts) < MIN_OBS:
        return None
    pts.sort()
    last_ts, last_c, _ = pts[-1]
    if now_ts - last_ts > MAX_OBS_AGE_S:
        return None
    return {
        "max_c": max(p for _, _, p in pts),
        "last_c": last_c,
        "last_ts": last_ts,
        "n": len(pts),
    }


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


def _remaining_max_law(mu_c, k, obs, hour, rem_std_c=None, spread_c=0.0):
    """Loi (moyenne, écart-type) en °C du maximum des observations RESTANTES, selon l'heure locale et la courbe horaire."""
    last = obs["last_c"]
    base_0 = rem_std_c if rem_std_c is not None else (
        wm.prior_sigma_c(0) * min(1.0, max(0.35, (PEAK_HOUR - hour) / 9.0))
    )
    s_morning = max(0.35, k * math.hypot(base_0, 0.7 * spread_c))
    if hour < PEAK_HOUR:
        return mu_c, s_morning
    if hour >= 18.0:
        return last, max(0.25, 0.35 * k)
    w = (18.0 - hour) / (18.0 - PEAK_HOUR)        # 1 à 15h, 0 à 18h
    s_late = max(0.25, (0.35 + 0.15 * w) * k)
    return w * mu_c + (1.0 - w) * last, s_late


def weather_prob_intraday(spec, fc, obs, cal=(0.0, 1.0), now_ts=None):
    """
    Probabilité de la tranche pour un marché dont l'échéance est le jour local de la station (lead 0).
    Utilise la distribution d'ensemble décalée sur le maximum restant si disponible, sinon la loi normale analytique.
    """
    d_str = spec["date"]
    mu_daily = (fc or {}).get("mu", {}).get(d_str)
    off = (fc or {}).get("utc_offset")
    if mu_daily is None or obs is None or off is None or not fc.get("today") or d_str != fc["today"]:
        return None

    now_ts = time.time() if now_ts is None else now_ts
    hour = local_hour(now_ts, off)
    bias, k = cal

    # Moyenne restante (courbe horaire si disponible, sinon max journalier)
    mu_rem = (fc.get("rem_mu") or {}).get(d_str, mu_daily)
    rem_std_c = (fc.get("rem_std") or {}).get(d_str)
    spread_c = (fc.get("spread") or {}).get(d_str, 0.0)

    mean_c, s_c = _remaining_max_law(mu_rem + bias, k, obs, hour, rem_std_c=rem_std_c, spread_c=spread_c)
    unit = spec["unit"]
    scale = 1.8 if unit == "F" else 1.0
    m = _conv(obs["max_c"], unit)

    ens = (fc.get("ens") or {}).get(d_str)
    if ens and len(ens["vals"]) >= 10:
        # Centre les membres d'ensemble autour de mean_c (qui intègre biais, courbe restante et transition fin de journée)
        vals = np.asarray(ens["vals"], float)
        wts = np.asarray(ens["weights"], float)
        wts = wts / np.sum(wts)
        ens_mean = float(np.sum(wts * vals))
        # Atténuation de la dispersion de l'ensemble en fin d'après-midi
        damp = 1.0 if hour < PEAK_HOUR else (0.35 if hour >= 18.0 else 0.35 + 0.65 * (18.0 - hour) / (18.0 - PEAK_HOUR))
        adj_vals = mean_c + (vals - ens_mean) * damp * k
        bw_c = max(0.25, 0.25 * float(np.std(adj_vals)) * k)

        pts_u = adj_vals * scale + (32.0 if unit == "F" else 0.0)
        bw_u = bw_c * scale

        def F(x):
            if x < m:
                return 0.0
            return float(np.sum(wts * np.array([wm._cdf(x, pt, bw_u) for pt in pts_u])))
    else:
        mean, s = _conv(mean_c, unit), s_c * scale

        def F(x):                                  # P(T <= x), T = max(M, X)
            return 0.0 if x < m else wm._cdf(x, mean, s)

    a = 0.0 if spec["lo"] is None else F(spec["lo"] - 0.5)
    b = 1.0 if spec["hi"] is None else F(spec["hi"] + 0.5)
    p = max(0.0, b - a)
    return {
        "p": float(min(max(p, 0.005), 0.995)),
        "mu_c": float(mu_rem),
        "lead": 0,
        "sigma_c": float(s_c),
        "intraday": True,
        "obs_max_c": float(obs["max_c"]),
        "obs_n": int(obs["n"]),
        "local_hour": round(hour, 1),
    }



# ---------- tests internes (sans réseau): python metar_obs.py ----------
def selftest():
    off = -5 * 3600                                # New York en hiver
    now = datetime(2026, 11, 29, 20, 55, tzinfo=timezone.utc).timestamp()      # 15h55 locale
    day = "2026-11-29"

    def row(h_utc, t, raw=None):
        d = {"obsTime": int(datetime(2026, 11, 29, h_utc, 51, tzinfo=timezone.utc).timestamp()), "temp": t}
        if raw is not None:
            d["rawOb"] = raw
        return d

    rows = [row(h, t) for h, t in [(5, 3), (9, 4), (13, 8), (15, 12), (17, 14), (19, 15), (20, 14)]]
    rows.append({"obsTime": int(datetime(2026, 11, 28, 22, 51, tzinfo=timezone.utc).timestamp()), "temp": 30})  # hier: exclu
    rows.append({"obsTime": int(now) + 7200, "temp": 40})                                                       # futur: exclu
    rows.append({"obsTime": "n/a", "temp": 40})                                                                 # illisible
    rows.append({"reportTime": "2026-11-29T20:00:00Z", "temp": None})                                           # sans temp
    ob = parse_metar_rows(rows, off, day, now)
    assert ob and ob["max_c"] == 15 and ob["last_c"] == 14 and ob["n"] == 7, ob

    # Test précision RMK (T0156 = 15.6°C, 10162 = max 6h 16.2°C)
    rmk_rows = rows[:6] + [row(20, 15, "KLGA 292051Z 18010KT 10SM CLR 15/05 A3012 RMK AO2 T01560050 10162")]
    ob_rmk = parse_metar_rows(rmk_rows, off, day, now)
    assert ob_rmk and abs(ob_rmk["last_c"] - 15.6) < 1e-6 and abs(ob_rmk["max_c"] - 16.2) < 1e-6, ob_rmk

    assert parse_metar_rows(rows[:2], off, day, now) is None
    assert parse_metar_rows(rows[:7], off, day, now + 5 * 3600) is None
    assert parse_metar_rows([{"reportTime": "2026-11-29T19:00:00Z", "temp": 7}] * 3, off, day, now)["max_c"] == 7

    fc = {"mu": {day: 15.0}, "today": day, "utc_offset": off}

    def spec(lo, hi, unit="C"):
        return {"date": day, "unit": unit, "lo": lo, "hi": hi}

    bands = [spec(None, 12), spec(13, 13), spec(14, 14), spec(15, 15), spec(16, 16), spec(17, 17), spec(18, None)]
    ps = [weather_prob_intraday(b, fc, ob, now_ts=now) for b in bands]
    assert all(p and p["intraday"] and p["lead"] == 0 for p in ps)
    assert ps[0]["p"] == 0.005 and ps[1]["p"] == 0.005 and ps[2]["p"] == 0.005
    tot = sum(p["p"] for p in ps)
    assert 0.98 <= tot <= 1.05, tot
    assert ps[3]["p"] > ps[4]["p"] > ps[5]["p"]

    late = datetime(2026, 11, 30, 1, 30, tzinfo=timezone.utc).timestamp()               # 20h30 locale le 29
    ob2 = dict(ob, last_ts=late - 1800)
    p_late = weather_prob_intraday(spec(15, 15), fc, ob2, now_ts=late)
    assert p_late["p"] > 0.85, p_late

    pf = [weather_prob_intraday(spec(lo, hi, "F"), fc, ob2, now_ts=late)["p"] for lo, hi in [(56, 57), (58, 59), (60, 61)]]
    assert pf[0] == 0.005 and pf[1] > pf[2]
    assert weather_prob_intraday({**spec(15, 15), "date": "2026-11-30"}, fc, ob, now_ts=now) is None
    assert weather_prob_intraday(spec(15, 15), {**fc, "utc_offset": None}, ob, now_ts=now) is None

    global _FAIL_STREAK, _DOWN_UNTIL
    _CACHE.clear()
    _FAIL_STREAK, _DOWN_UNTIL = 0, 0.0
    calls = []

    def bad(u, q, **kw):
        calls.append(1)
        raise RuntimeError("down")

    assert fetch_metar(bad, "KLGA", off, day, now) is None and fetch_metar(bad, "KJFK", off, day, now) is None
    n = len(calls)
    assert fetch_metar(bad, "KORD", off, day, now) is None and len(calls) == n
    _FAIL_STREAK, _DOWN_UNTIL = 0, 0.0
    _CACHE.clear()
    assert fetch_metar(lambda u, q, **kw: rows, "KLGA", off, day, now)["max_c"] == 15
    _CACHE.clear()
    print("metar_obs selftest OK")


if __name__ == "__main__":
    selftest()

