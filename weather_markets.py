"""
Module météo optimisé pour polymarket_agent.py — marchés "Highest temperature in <ville> on <date>?"

Améliorations clés:
 - Distribution empirique via l'API Ensemble Open-Meteo (ECMWF IFS 51 membres + GFS 31 + ICON 40)
   avec pondération par précision modèle (ECMWF 50%, ICON 30%, GFS 20%) -> capture asymétrie & queues épaisses.
 - Courbe horaire restante pour lead 0: ne modélise que le maximum sur les heures RESTANTES de la journée locale.
 - Calibration séparée lead 0 vs lead >= 1 + shrink adaptatif.
"""
import csv
import io
import math
import os
import re
import time
from datetime import date, datetime, timedelta, timezone

import numpy as np

OPEN_METEO = "https://open-meteo.com"
OPEN_METEO_ENS = "https://ensemble-api.open-meteo.com/v1/ensemble"
MAX_LEAD_DAYS = 4
BIAS_CLIP_C = 3.0
STRICT_STATION = os.environ.get("WEATHER_STRICT_STATION", "0") == "1"

ICAO_CACHE_FILE = "data/icao_stations.json"
OURAIRPORTS_CSV = "https://github.io"
_ICAO_DB = None

_MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december"]

_BUILTIN_ICAO = {
    "KLGA": [40.7772, -73.8726], "KJFK": [40.6413, -73.7781], "CYYZ": [43.6777, -79.6248],
    "EGLC": [51.5053, 0.0553], "RJTT": [35.5533, 139.7811], "RKSI": [37.4691, 126.4505],
    "EHAM": [52.3105, 4.7683], "ZBAA": [40.0801, 116.5846], "WMKK": [2.7456, 101.7099],
    "DNMM": [6.5774, 3.3212], "ZUUU": [30.5785, 103.9471], "OEJN": [21.6796, 39.1565],
    "VHHH": [22.3089, 113.9146], "KORD": [41.9742, -87.9073], "KMIA": [25.7959, -80.2870],
    "KLAX": [33.9416, -118.4085], "KDFW": [32.8998, -97.0403], "KATL": [33.6407, -84.4277],
    "KSEA": [47.4502, -122.3088], "LFPG": [49.0097, 2.5479], "ZSPD": [31.1443, 121.8083],
    "WSSS": [1.3644, 103.9915], "RCTP": [25.0797, 121.2342], "YSSY": [-33.9399, 151.1753],
    "KDEN": [39.8561, -104.6737], "MMMX": [19.4363, -99.0721], "KAUS": [30.1975, -97.6664],
    "EPWA": [52.1657, 20.9671], "EDDM": [48.3538, 11.7861], "LEMD": [40.4983, -3.5676],
    "KDAL": [32.8471, -96.8518], "MPMG": [8.9733, -79.5556], "KHOU": [29.6454, -95.2789],
    "KSFO": [37.6213, -122.3790], "LFPB": [48.9694, 2.4414], "ZGSZ": [22.6393, 113.8107],
    "VILK": [26.7606, 80.8893], "ZUCK": [29.7192, 106.6417], "EFHK": [60.3172, 24.9633],
    "LTAC": [40.1281, 32.9951], "LLBG": [32.0114, 34.8867], "ZSQD": [36.2661, 120.3744],
    "FACT": [-33.9648, 18.6017], "OPKC": [24.9065, 67.1608], "SAEZ": [-34.8222, -58.5358],
    "UUWW": [55.5915, 37.2615], "NZWN": [-41.3272, 174.8053], "LTFM": [41.2753, 28.7519],
    "ZHHH": [30.7838, 114.2081], "RKPK": [35.1795, 128.9382], "LIMC": [45.6306, 8.7281],
    "SBGR": [-23.4356, -46.4731], "ZGGG": [23.3924, 113.2988], "RCSS": [25.0694, 121.5517],
    "RPLL": [14.5086, 121.0194],
}

# Poids par famille de modèle (ECMWF est nettement plus précis sur les max 2m que GFS)
_MODEL_WEIGHTS = {
    "ecmwf": 0.50,
    "icon": 0.30,
    "gfs": 0.20,
}


def _model_weight(key_name):
    kl = key_name.lower()
    for tag, w in _MODEL_WEIGHTS.items():
        if tag in kl:
            return w
    return 0.25


def _load_icao_db(http_get=None):
    global _ICAO_DB
    if _ICAO_DB is not None:
        return _ICAO_DB
    import json
    if os.path.exists(ICAO_CACHE_FILE):
        try:
            with open(ICAO_CACHE_FILE, encoding="utf-8") as f:
                cached = json.load(f)
            if isinstance(cached, dict) and len(cached) > 1000:
                _ICAO_DB = {**cached, **_BUILTIN_ICAO}
                return _ICAO_DB
        except Exception as e:
            print(f"[WEATHER] Cache ICAO illisible ({e}), retéléchargement.")

    db = dict(_BUILTIN_ICAO)
    try:
        import requests
        r = requests.get(OURAIRPORTS_CSV, timeout=20)
        r.raise_for_status()
        for row in csv.DictReader(io.StringIO(r.text)):
            ident = (row.get("ident") or "").strip().upper()
            if len(ident) == 4 and ident.isalpha():
                try:
                    db.setdefault(ident, [round(float(row["latitude_deg"]), 4), round(float(row["longitude_deg"]), 4)])
                except (TypeError, ValueError, KeyError):
                    pass
        if len(db) > 1000:
            os.makedirs("data", exist_ok=True)
            with open(ICAO_CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(db, f)
    except Exception as e:
        print(f"[WEATHER] Téléchargement base ICAO échoué ({e}), utilisation du repli local.")
    _ICAO_DB = db
    return _ICAO_DB


# ---------- parsing ----------
_DBG_LOGGED = False

_CITY_ICAO_FALLBACK = {
    "nyc": "KLGA", "new york": "KLGA", "new york city": "KLGA",
    "chicago": "KORD", "miami": "KMIA", "los angeles": "KLAX",
    "dallas": "KDAL", "austin": "KAUS", "panama city": "MPMG",
    "jeddah": "OEJN", "kuala lumpur": "WMKK", "atlanta": "KATL", "seattle": "KSEA",
    "denver": "KDEN", "phoenix": "KPHX", "boston": "KBOS", "houston": "KHOU",
    "san francisco": "KSFO", "toronto": "CYYZ", "london": "EGLC", "paris": "LFPG",
    "tokyo": "RJTT", "seoul": "RKSI", "busan": "RKPK", "amsterdam": "EHAM",
    "beijing": "ZBAA", "shanghai": "ZSPD", "shenzhen": "ZGSZ", "guangzhou": "ZGGG",
    "chengdu": "ZUUU", "chongqing": "ZUCK", "wuhan": "ZHHH", "qingdao": "ZSQD",
    "singapore": "WSSS", "hong kong": "VHHH", "taipei": "RCTP", "sydney": "YSSY",
    "melbourne": "YMML", "dubai": "OMDB", "mumbai": "VABB", "lucknow": "VILK",
    "delhi": "VIDP", "sao paulo": "SBGR", "buenos aires": "SAEZ",
    "mexico city": "MMMX", "madrid": "LEMD", "rome": "LIRF", "milan": "LIMC",
    "berlin": "EDDB", "frankfurt": "EDDF", "munich": "EDDM", "helsinki": "EFHK",
    "ankara": "LTAC", "istanbul": "LTFM", "tel aviv": "LLBG", "cape town": "FACT",
    "karachi": "OPKC", "moscow": "UUWW", "wellington": "NZWN", "manila": "RPLL",
}


def _parse_date(q, today):
    m = re.search(r"\bon\s+([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b", q)
    if not m:
        return None
    tok = m.group(1).lower()
    mon = next((i + 1 for i, n in enumerate(_MONTHS) if tok == n or tok == n[:3] or (tok == "sept" and n == "september")), None)
    if mon is None:
        return None
    day = int(m.group(2))
    best = None
    for y in (today.year - 1, today.year, today.year + 1):
        try:
            d = date(y, mon, day)
        except ValueError:
            continue
        if best is None or abs((d - today).days) < abs((best - today).days):
            best = d
    return best.isoformat() if best else None


def parse_weather_question(q, desc="", now=None):
    global _DBG_LOGGED
    ql = (q or "").lower()
    if "highest temperature" not in ql:
        return None
    mc = re.search(r"highest temperature in (.+?)(?:\s+be\b|\s+on\b|\?|$)", ql)
    if not mc:
        return None
    city = mc.group(1).strip()

    ms = re.search(r"wunderground\.com/history/daily/[^\s\"')]*?/([A-Za-z]{4})\b", desc or "")
    mp = re.search(r"\(([A-Z]{4})\)", desc or "")
    if ms:
        icao = ms.group(1).upper()
    elif mp:
        icao = mp.group(1).upper()
    elif not STRICT_STATION and desc != "sans url" and city in _CITY_ICAO_FALLBACK:
        icao = _CITY_ICAO_FALLBACK[city]
    else:
        if not _DBG_LOGGED:
            _DBG_LOGGED = True
            print(f"[WEATHER-SAMPLE] Pas d'ICAO trouvé | Q: {q!r} | DESC: {(desc or '')[:250]!r}", flush=True)
        return None

    db = _load_icao_db()
    if icao not in db:
        print(f"[WEATHER] Station ICAO inconnue ignorée : {icao} ({city})")
        return None

    today = (now or datetime.now(timezone.utc)).date()
    d = _parse_date(q, today)
    if not d:
        return None
    num = r"(-?\d+(?:\.\d+)?)"
    deg = r"\s*(?:°|º)?\s*"
    mr = re.search(r"\bbe\s+(?:between\s+)?" + num + deg + r"(?:-|–|—|to)\s*" + num + deg + r"([cf])\b", q, re.I)
    if mr:
        lo, hi, unit = float(mr.group(1)), float(mr.group(2)), mr.group(3).upper()
        if lo > hi:
            return None
    else:
        m1 = re.search(r"\bbe\s+" + num + deg + r"([cf])\b(?:\s+or\s+(below|lower|less|higher|above|more))?", q, re.I)
        if not m1:
            return None
        v, unit, mod = float(m1.group(1)), m1.group(2).upper(), (m1.group(3) or "").lower()
        lo, hi = (None, v) if mod in ("below", "lower", "less") else (v, None) if mod in ("higher", "above", "more") else (v, v)
    if any(x is not None and x != int(x) for x in (lo, hi)):
        return None
    return {"city": city, "icao": icao, "unit": unit, "date": d,
            "lo": None if lo is None else int(lo), "hi": None if hi is None else int(hi)}


def band_mid_c(spec):
    lo, hi = spec.get("lo"), spec.get("hi")
    conv = (lambda x: (x - 32.0) / 1.8) if spec["unit"] == "F" else (lambda x: float(x))
    if lo is not None and hi is not None:
        return conv((lo + hi) / 2.0)
    mu = spec.get("mu_c")
    if mu is None:
        return None
    if hi is None:
        edge = conv(lo - 0.5)
        return edge if mu < edge else None
    edge = conv(hi + 0.5)
    return edge if mu > edge else None


# ---------- probabilités & ensemble ----------
def prior_sigma_c(lead):
    return 1.05 + 0.42 * max(0, lead)


def _cdf(x, mu, s):
    return 0.5 * (1.0 + math.erf((x - mu) / (s * math.sqrt(2.0))))


def band_prob(lo, hi, mu, s):
    """P(arrondi(T) dans [lo, hi]) pour T ~ N(mu, s): bornes à +/-0.5."""
    a = 0.0 if lo is None else _cdf(lo - 0.5, mu, s)
    b = 1.0 if hi is None else _cdf(hi + 0.5, mu, s)
    return max(0.0, b - a)


def ensemble_band_prob(lo, hi, members_c, weights, unit, bias_c=0.0, k_scale=1.0, obs_floor_c=None):
    """
    Calcule la probabilité de la tranche [lo, hi] à partir d'un mélange pondéré de membres d'ensemble.
    Chaque membre est lissé par un noyau gaussien étroit (kernel smoothing) mis à l'échelle par k_scale.
    Si obs_floor_c est fourni (maximum déjà relevé aujourd'hui), conditionne sur T_max >= obs_floor_c.
    """
    pts = np.asarray(members_c, float) + bias_c
    w = np.asarray(weights, float)
    w = w / np.sum(w)

    # Écart-type inter-membres + noyau de lissage minimal (évite 0% ou 100% si tous les membres tombent dans la même case)
    ens_std = float(np.sqrt(np.sum(w * (pts - np.sum(w * pts)) ** 2)))
    bw_c = max(0.35, 0.30 * ens_std) * k_scale

    if unit == "F":
        pts_u = pts * 1.8 + 32.0
        bw_u = bw_c * 1.8
        floor_u = (obs_floor_c * 1.8 + 32.0) if obs_floor_c is not None else None
    else:
        pts_u = pts
        bw_u = bw_c
        floor_u = obs_floor_c

    # Conditionnement tronqué si un maximum intraday est déjà observé
    if floor_u is not None:
        floor_band = round(floor_u)
        if hi is not None and hi < floor_band:
            return 0.0
        eff_lo = max(lo, floor_band) if lo is not None else floor_band

        # P(T >= floor_u - 0.5) pour chaque membre
        p_above = np.array([1.0 - _cdf(floor_u - 0.5, m, bw_u) for m in pts_u])
        denom = float(np.sum(w * p_above))
        if denom < 1e-6:
            return 1.0 if (eff_lo <= floor_band and (hi is None or hi >= floor_band)) else 0.0
        num = sum(wi * band_prob(eff_lo, hi, m, bw_u) for wi, m in zip(w, pts_u))
        return float(np.clip(num / denom, 0.0, 1.0))

    p = sum(wi * band_prob(lo, hi, m, bw_u) for wi, m in zip(w, pts_u))
    return float(np.clip(p, 0.0, 1.0))


def calibration(residuals, shrink=6.0, lead=None):
    """
    Calibre (biais °C, facteur d'échelle k).
    Si les résolutions contiennent l'horizon [res, prior_sig, lead], filtre sur lead==0 vs lead>=1
    afin d'éviter que le bruit J+3 ne pollue la précision du jour même.
    """
    arr = residuals[-60:]
    if lead is not None:
        sub = [a for a in arr if len(a) >= 3 and ((a[2] == 0) == (lead == 0))]
        if len(sub) >= 5:
            arr = sub
    n = len(arr)
    if n == 0:
        return 0.0, 1.0
    res = np.array([a[0] for a in arr], float)
    ps = np.array([a[1] for a in arr], float)
    bias = float(np.clip(res.mean() * n / (n + shrink), -BIAS_CLIP_C, BIAS_CLIP_C))
    k2 = float(np.mean(((res - bias) / ps) ** 2))
    k = math.sqrt((n * k2 + shrink * 1.0) / (n + shrink))
    return bias, float(np.clip(k, 0.55, 1.85))


def weather_prob(spec, fc, cal=(0.0, 1.0), obs_max_c=None):
    """
    Calcule la probabilité de la tranche. Utilise la distribution d'ensemble si disponible,
    sinon repli sur la loi normale pondérée (avec troncature si obs_max_c est fourni).
    """
    d_str = spec["date"]
    mu_c = (fc or {}).get("mu", {}).get(d_str)
    if mu_c is None or not fc.get("today"):
        return None
    lead = (date.fromisoformat(d_str) - date.fromisoformat(fc["today"])).days
    if lead < 0 or lead > MAX_LEAD_DAYS:
        return None

    bias, k = cal
    ens = (fc.get("ens") or {}).get(d_str)
    rem_std_c = (fc.get("rem_std") or {}).get(d_str)

    if ens and len(ens["vals"]) >= 10:
        vals = list(ens["vals"])
        wts = list(ens["weights"])
        if lead == 0 and fc.get("rem_mu") and d_str in fc["rem_mu"]:
            shift = fc["rem_mu"][d_str] - mu_c
            vals = [v + shift for v in vals]
            mu_c = fc["rem_mu"][d_str]
        p = ensemble_band_prob(
            spec["lo"], spec["hi"], vals, wts, spec["unit"],
            bias_c=bias, k_scale=k, obs_floor_c=obs_max_c
        )
        sig_c = float(np.std(vals)) * k
        return {
            "p": float(min(max(p, 0.005), 0.995)),
            "mu_c": float(mu_c),
            "lead": lead,
            "sigma_c": max(0.35, sig_c),
            "n_members": len(vals),
        }

    # Repli analytique pondéré (si l'API ensemble est indisponible)
    if lead == 0 and fc.get("rem_mu") and d_str in fc["rem_mu"]:
        mu_c = fc["rem_mu"][d_str]
    base_sig = rem_std_c if (lead == 0 and rem_std_c is not None) else prior_sigma_c(lead)
    spread_c = (fc.get("spread") or {}).get(d_str, 0.0)
    sig_c = max(0.35, k * math.hypot(base_sig, 0.8 * spread_c))
    mu_c_adj = mu_c + bias

    if spec["unit"] == "F":
        mu, s = mu_c_adj * 1.8 + 32.0, sig_c * 1.8
        floor_u = (obs_max_c * 1.8 + 32.0) if obs_max_c is not None else None
    else:
        mu, s = mu_c_adj, sig_c
        floor_u = obs_max_c

    if floor_u is not None:
        floor_band = round(floor_u)
        if spec["hi"] is not None and spec["hi"] < floor_band:
            p = 0.0
        else:
            eff_lo = max(spec["lo"], floor_band) if spec["lo"] is not None else floor_band
            denom = 1.0 - _cdf(floor_u - 0.5, mu, s)
            if denom < 1e-6:
                p = 1.0 if (eff_lo <= floor_band and (spec["hi"] is None or spec["hi"] >= floor_band)) else 0.0
            else:
                p = band_prob(eff_lo, spec["hi"], mu, s) / denom
    else:
        p = band_prob(spec["lo"], spec["hi"], mu, s)

    return {
        "p": float(min(max(p, 0.005), 0.995)),
        "mu_c": float(mu_c),
        "lead": lead,
        "sigma_c": float(sig_c),
    }


# ---------- données ----------
_OM_FAIL_STREAK = 0
_OM_DOWN_UNTIL = 0.0


def fetch_forecast(http_get, icao):
    """
    Récupère:
    1) Les prévisions déterministes pondérées (ECMWF 50%, ICON 30%, GFS 20%) + courbe horaire pour lead 0.
    2) Les membres d'ensemble Open-Meteo (~120 scénarios) pour construire la densité empirique réelle.
    """
    global _OM_FAIL_STREAK, _OM_DOWN_UNTIL
    if time.time() < _OM_DOWN_UNTIL:
        return None
    db = _load_icao_db()
    if icao not in db:
        return None
    lat, lon = db[icao]

    base = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_max",
        "hourly": "temperature_2m",
        "timezone": "auto",
        "forecast_days": 5,
        "models": "ecmwf_ifs025,gfs_seamless,icon_seamless",
    }
    try:
        d = http_get(OPEN_METEO, base)
    except Exception as e:
        _OM_FAIL_STREAK += 1
        if _OM_FAIL_STREAK >= 2:
            _OM_DOWN_UNTIL = time.time() + 600
            print(f"[WEATHER] Open-Meteo injoignable ({e}): prévisions suspendues 10 minutes.")
        return None

    daily = (d or {}).get("daily", {}) or {}
    times = daily.get("time", [])
    keys = [k for k in daily if k.startswith("temperature_2m_max")]
    mu, spread = {}, {}
    for i, t in enumerate(times):
        pairs = [(daily[k][i], _model_weight(k)) for k in keys if i < len(daily[k]) and daily[k][i] is not None]
        if pairs:
            vals, wts = zip(*pairs)
            w_arr = np.asarray(wts, float) / sum(wts)
            v_arr = np.asarray(vals, float)
            mu[t] = float(np.sum(w_arr * v_arr))
            spread[t] = float(np.sqrt(np.sum(w_arr * (v_arr - mu[t]) ** 2)))

    if not mu:
        return None
    _OM_FAIL_STREAK = 0

    # Courbe horaire pour calculer le maximum RESTANT de la journée locale (lead 0)
    utc_off = int((d or {}).get("utc_offset_seconds") or 0)
    local_now = datetime.now(timezone.utc) + timedelta(seconds=utc_off)
    today_str = times[0]
    rem_mu, rem_std = {}, {}

    hourly = (d or {}).get("hourly", {}) or {}
    h_times = hourly.get("time", [])
    h_keys = [k for k in hourly if k.startswith("temperature_2m")]
    if h_times and h_keys:
        cutoff_str = (local_now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:00")
        day_prefix = today_str + "T"
        rem_idx = [i for i, ht in enumerate(h_times) if ht.startswith(day_prefix) and ht >= cutoff_str]
        if rem_idx:
            model_maxes, model_wts = [], []
            for k in h_keys:
                arr = [hourly[k][i] for i in rem_idx if i < len(hourly[k]) and hourly[k][i] is not None]
                if arr:
                    model_maxes.append(max(arr))
                    model_wts.append(_model_weight(k))
            if model_maxes:
                w_arr = np.asarray(model_wts, float) / sum(model_wts)
                v_arr = np.asarray(model_maxes, float)
                rem_mu[today_str] = float(np.sum(w_arr * v_arr))
                rem_std[today_str] = 0.45 if local_now.hour >= 16 else (0.75 if local_now.hour >= 13 else 1.05)

    # Appel secondaire: membres d'ensemble pour distribution non-gaussienne
    ens_by_day = {}
    try:
        ens_params = {
            "latitude": lat,
            "longitude": lon,
            "daily": "temperature_2m_max",
            "timezone": "auto",
            "forecast_days": 5,
            "models": "ecmwf_ifs025,gfs_seamless,icon_seamless",
        }
        ed = http_get(OPEN_METEO_ENS, ens_params, retries=1, timeout=10)
        edaily = (ed or {}).get("daily", {}) or {}
        etimes = edaily.get("time", [])
        ekeys = [k for k in edaily if k.startswith("temperature_2m_max") and "member" in k]
        fam_counts = {}
        for k in ekeys:
            fam = "ecmwf" if "ecmwf" in k else ("icon" if "icon" in k else "gfs")
            fam_counts[fam] = fam_counts.get(fam, 0) + 1
        for i, t in enumerate(etimes):
            vals, wts = [], []
            for k in ekeys:
                if i < len(edaily[k]) and edaily[k][i] is not None:
                    fam = "ecmwf" if "ecmwf" in k else ("icon" if "icon" in k else "gfs")
                    vals.append(float(edaily[k][i]))
                    wts.append(_MODEL_WEIGHTS[fam] / max(1, fam_counts[fam]))
            if len(vals) >= 10:
                ens_by_day[t] = {"vals": vals, "weights": wts}
    except Exception:
        pass

    return {
        "mu": mu,
        "spread": spread,
        "rem_mu": rem_mu,
        "rem_std": rem_std,
        "ens": ens_by_day,
        "today": today_str,
        "n_models": len(keys),
        "utc_offset": utc_off,
    }


def fetch_weather_raw(http_get, gamma, now):
    out = {}
    for params in (
        {"active": "true", "closed": "false", "tag_slug": "weather", "limit": 100},
        {"active": "true", "closed": "false", "limit": 200, "order": "volume24hr", "ascending": "false"},
    ):
        try:
            batch = http_get(f"{gamma}/events", params) or []
            for ev in batch:
                for m in ev.get("markets") or []:
                    if "highest temperature" in (m.get("question") or "").lower():
                        m = dict(m)
                        m["events"] = [{"id": ev.get("id")}]
                        out[str(m.get("id"))] = m
        except Exception as e:
            print(f"[WEATHER-DBG] Erreur scan events: {e}")

    print(f"[WEATHER-DBG] {len(out)} marchés 'highest temperature' bruts trouvés sur Gamma.")
    return list(out.values())



