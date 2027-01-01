"""
Polymarket Paper Agent — v0.1 (paper trading uniquement, aucun ordre réel, aucune clé de portefeuille)

Architecture reprise de growth_agent.py :
  stat (calibration Platt du prix) + ML (régression logistique / gradient boosting) + Gemini (probabilité "à l'aveugle")
  -> poids appris sur la performance RÉELLE (Brier battu contre le prix du marché) -> sizing Kelly fractionné
  -> portefeuille de paris papier -> règlement à la résolution -> apprentissage -> commit GitHub.

Usage:
    python polymarket_agent.py              # un cycle: règlement, scan, signaux, décisions, rapport
    python polymarket_agent.py --bootstrap  # construit data/train.csv depuis des marchés déjà résolus
    python polymarket_agent.py --report     # réaffiche le rapport à partir de l'état
    python polymarket_agent.py --selftest   # tests internes (sans réseau)

Variables d'environnement:
    GEMINI_API_KEY                         (optionnel)
    GEMINI_MODE=off|shadow|blend           (shadow par défaut: Gemini est mesuré mais ne décide pas)
    GEMINI_MODEL                           (défaut: gemini-flash-latest)
    DRY_RUN=1                              (calcule et affiche, n'écrit rien)
    PAPER_BANKROLL                         (défaut 1000)
    EMAIL_SENDER, EMAIL_PASSWORD, EMAIL_RECIPIENT   (optionnel)

Principe clé: le prix du marché est le benchmark. Une source (stat, ML, Gemini) ne reçoit un poids
que si elle bat le prix en Brier score sur des marchés résolus. Sans preuve, le poids est nul.
Ceci n'est pas un conseil financier.
"""
import os
import re
import sys
import csv
import json
import math
import time
import traceback
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import daily_report as dr
import crypto_markets as cm
import equity_markets as em
import family_ml as fm
import metar_obs as mo
import niche_markets as nm
import weather_markets as wm
import shared_bot_rules as sbr
import family_gate as fg
import analysis_context as ac
from dataclasses import replace as _dc_replace

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = types = None

# ==========================================
# 0. CONFIGURATION
# ==========================================
GAMMA = "https://gamma-api.polymarket.com"
CLOB = "https://clob.polymarket.com"

DRY_RUN = os.environ.get("DRY_RUN", "0") == "1"
BANKROLL0 = float(os.environ.get("PAPER_BANKROLL", "1000"))
STRATEGY_VERSION = os.environ.get("STRATEGY_VERSION", "2027-01-01-opt1")   # étiquette portée par chaque pari: permet de comparer avant/après un changement
# Exploration = collecte de données: par défaut RIEN n'y est retiré (zones « à éviter » et quarantaine ne s'appliquent qu'au livre principal). 1 pour les activer.
REAL_MONEY = os.environ.get("REAL_MONEY", "0") == "1"      # passer à 1 en argent réel: active les filtres d'exploration ci-dessous
EXPLORE_ANTI_NICHE = os.environ.get("EXPLORE_ANTI_NICHE", "1") == "1"
EXPLORE_QUARANTINE = os.environ.get("EXPLORE_QUARANTINE", "1") == "1"
EXPLORE_BANDIT = os.environ.get("EXPLORE_BANDIT", "1") == "1"   # coupe/favorise les familles d'exploration selon les bornes d'ROI (family_gate.py)
EXPLORE_BREAKER = os.environ.get("EXPLORE_BREAKER", "1") == "1"   # frein de sécurité: pas de nouvelles positions d'exploration si les pertes dépassent 5 % du capital sur 30 j
PROFILE = _dc_replace(sbr.BOT_3_PROFILE, bankroll=BANKROLL0)   # règles communes: shared_bot_rules.py
STATE_FILE = "state/polymarket_state.json"
TRAIN_FILE = "data/train.csv"
SNAP_FILE = "data/snapshots.jsonl"
TRADES_FILE = "data/trades.csv"
REPORT_FILE = "data/report.md"

# Univers (filtres de liquidité et d'horizon)
GENERIC_ENABLED = os.environ.get("GENERIC", "1") == "1"
SCAN_MAX = 300                 # marchés lus par cycle (triés par volume 24h)
HIST_MAX = 25                  # marchés avec historique de prix (coûte 1 appel chacun)
MIN_LIQ, MIN_VOL = 5_000.0, 20_000.0
DAYS_MIN, DAYS_MAX = 1.0, 14.0 # résolution rapide = apprentissage rapide, capital qui tourne (était 45)
PRICE_MIN, PRICE_MAX = 0.05, 0.95
MAX_SPREAD = 0.04

# Coûts du paper trading (volontairement pessimistes)
SLIPPAGE = 0.005               # ajouté au prix d'achat / retiré au prix de vente
FEE = 0.0                      # frais par part; la plupart des marchés n'en ont pas, à régler si besoin

# Décision et risque
EDGE_MIN = float(os.environ.get("EDGE_MIN", str(PROFILE.min_main_edge)))   # 0.08: élimine la zone bruitée 0.05-0.10 (malédiction du gagnant)
YES_EDGE_MULT = float(os.environ.get("YES_EDGE_MULT", "1.25"))  # stricter threshold on YES side (historically worse ROI)
EDGE_SUSPECT = float(os.environ.get("EDGE_SUSPECT", str(PROFILE.max_main_edge)))   # toutes familles, livre principal: edge > 15 pts = probable erreur de parsing/modèle (forts edges météo L0 -> poche signal de l'exploration)
EXIT_MARGIN = 0.08             # vend si la valeur estimée de la position < prix de sortie - marge (était 0.03: churn spread+slippage)
KELLY_FRAC = 0.25
MAX_POS_FRAC = 0.02            # par pari
MAX_EVENT_FRAC = 0.05          # par événement (marchés corrélés)
MAX_TOTAL_FRAC = 0.50          # exposition totale
MAX_OPEN = int(os.environ.get("MAX_OPEN_BETS", "30"))
MAX_NEW_PER_CYCLE = int(os.environ.get("MAX_NEW_BETS_PER_CYCLE", "6"))
MIN_BET = 5.0

# --- Laboratoire contrefactuel (SIM) + livre d'exploration (EXPLORE) ---
# SIM: à chaque résolution, rejoue le PREMIER instantané du marché avec chaque source et chaque seuil d'edge (sans argent):
#      mesure ce qu'aurait donné la stratégie "pari à edge >= x" -> choisit les seuils/sources qui méritent plus de paris.
# EXPLORE: petits paris réels (papier) hors portefeuille principal, tagués "explore_<source>": plus de paris, plus de données,
#      P&L séparé du livre principal dans le rapport.
SIM_EDGES = (0.02, 0.03, 0.05, 0.08, 0.12, 0.25)
SIM_MIN_N = 30                 # observations avant de juger une cellule (source, seuil)
SIM_MIN_ROI = 0.03             # ROI contrefactuel minimal pour déclarer une cellule "prouvée"
SIM_MIN_T = 1.0                # et t-stat minimal (les tranches d'un même événement sont corrélées: rester prudent)
EXPLORE_ENABLED = os.environ.get("EXPLORE_BETS", "1") == "1"
EXPLORE_FRAC = float(os.environ.get("EXPLORE_FRAC", "0.002"))   # mise = 0.2% de l'equity (plancher EXPLORE_MIN_BET, plafond PROFILE.max_explore_stake)
EXPLORE_MIN_BET = float(os.environ.get("EXPLORE_MIN_BET", "2.0"))   # plancher propre à l'exploration (MIN_BET=5 interdisait la poche signal météo à 2 $)
EXPLORE_EDGE_MIN = float(os.environ.get("EXPLORE_EDGE_MIN", "0.14"))  # configurable via env
EXPLORE_EDGE_MAX = 0.25        # au-delà: probable erreur de données, pas un edge
EXPLORE_MAX_OPEN = int(os.environ.get("EXPLORE_MAX_OPEN", "30"))
EXPLORE_MAX_NEW = int(os.environ.get("EXPLORE_MAX_NEW", "8"))            # par cycle
EXPLORE_MAX_FRAC = float(os.environ.get("EXPLORE_MAX_FRAC", "0.08"))        # exposition totale du livre d'exploration, en part de l'equity
EXPLORE_MIN_Q, EXPLORE_MIN_COST = 0.25, 0.25
WEATHER_REQUIRE_INTRADAY = os.environ.get("WEATHER_REQUIRE_INTRADAY", "1") == "1"   # lead 0 sans METAR = simple prévision, déjà dans le prix
MAIN_BOOK_ENABLED = os.environ.get("MAIN_BOOK", "0") == "1"  # V2: désactivé par défaut sur Bot 3 (ROI main -52.1%)
GENERIC_BET = os.environ.get("GENERIC_BET", "0") == "1"   # force les paris génériques même sans skill LIVE prouvé (ml/gemini)
WEATHER_BET_LEADS = {int(x) for x in os.environ.get("WEATHER_BET_LEADS", "0").split(",") if x.strip()}   # horizons météo autorisés (0 = jour même, METAR)
WEATHER_MIN_RECS = 50          # tranches météo (à horizon autorisé) nécessaires avant de juger le skill
ML_UNPROVEN_CAP = 0.10         # poids max du ML tant qu'il n'a pas LIVE_MIN_N résolutions live
COOLDOWN_DAYS = 7

# Apprentissage
FEATURES = ["logit_p", "chg_1d", "chg_7d", "std_7d", "log_days"]   # uniquement des variables reconstruisibles à l'identique en historique
MIN_TRAIN, MIN_TRAIN_MARKETS = 300, 150
ML_MIN_SKILL = 0.003           # le ML doit battre le prix de >= 0.3% en Brier hors-échantillon pour entrer
LIVE_MIN_N = 25                # résolutions live nécessaires avant de juger Gemini / réévaluer le ML
SKILL_FULL = 0.03              # skill pour lequel le poids d'une source atteint son plafond
W_STAT, W_ML_MAX, W_GEM_MAX = 0.35, 0.5, 0.5
W_TOTAL_MAX = 0.70             # le prix du marché garde toujours >= 30% du poids
EVAL_KEEP = 500

# Gemini
GEMINI_MODE = os.environ.get("GEMINI_MODE", "shadow")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "auto")
_FLAG_TRUE = {"1", "true", "yes", "on", "oui"}
_FLAG_FALSE = {"0", "false", "no", "off", "non"}


def _flag(name, default="0"):
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default.strip().lower() in _FLAG_TRUE
    v = raw.strip().lower()
    if v in _FLAG_TRUE:
        return True
    if v in _FLAG_FALSE:
        return False
    print(f"[CFG] ATTENTION: {name}={raw!r} non reconnu -> défaut {default!r} appliqué")
    return default.strip().lower() in _FLAG_TRUE


GEMINI_PROBS = _flag("GEMINI_PROBS", "0")   # 0 = plus d'appels de probabilité (veto/audit reste actif, aligné Bot 1/2)
GEMINI_N, GEMINI_EXPLORE, GEMINI_TTL_DAYS = 12, 4, 3
EXPLORE_AUDIT = os.environ.get("EXPLORE_AUDIT", "1") == "1"            # veto Gemini aussi sur certaines familles d'exploration
EXPLORE_AUDIT_SRCS = set(os.environ.get("EXPLORE_AUDIT_SRCS", "weather,equity,crypto,gemini,ml").split(","))
EXPLORE_AUDIT_MAX = int(os.environ.get("EXPLORE_AUDIT_MAX", "8"))          # aligné sur EXPLORE_MAX_NEW (veto très rentable)
GEMINI_HARM_SKILL = float(os.environ.get("GEMINI_HARM_SKILL", "-0.30"))     # skill live sous ce seuil (n >= GEMINI_HARM_N): plus d'appels de probabilité
GEMINI_HARM_N = int(os.environ.get("GEMINI_HARM_N", "30"))
WEATHER_BLOCK_SKILL = float(os.environ.get("WEATHER_BLOCK_SKILL", "-0.15"))   # skill météo live sous ce seuil (n >= 100): pas de pari météo au livre principal (aligné Bot 1)
GEMINI_AUDIT = _flag("GEMINI_AUDIT", "1")   # Gemini peut OPPOSER SON VETO à un pari (jamais en ajouter)
AUDIT_MAX_PER_CYCLE = int(os.environ.get("AUDIT_MAX_PER_CYCLE", "10"))
AUDIT_FAIL_CLOSED = os.environ.get("AUDIT_FAIL_CLOSED", "1") == "1"   # Gemini configuré mais audit indisponible: PAS de pari
FAM_ML_ENABLED = os.environ.get("FAM_ML", "1") == "1"                  # ML correcteur des familles météo/crypto/actions
FAM_ML_FILE = "data/train_fam.csv"
EMAIL_HOUR_UTC = int(os.environ.get("EMAIL_HOUR_UTC", "23"))     # 23h UTC = 18h EST
FORCE_EMAIL = os.environ.get("FORCE_EMAIL", "0") == "1"

BOOT_MARKETS, BOOT_MONTHS, BOOT_MIN_VOL = 250, 6, 50_000.0

# Météo (marchés "Highest temperature in <ville> on <date>?")
WEATHER_ENABLED = os.environ.get("WEATHER", "0") == "1"  # V2: désactivé par défaut (skill météo négatif)
WEATHER_MIN_LIQ = 50.0        # les tranches météo sont peu profondes: seuil bien plus bas que l'univers générique
WEATHER_MAX_SPREAD = 0.12
WEATHER_EXPLORE_W = float(os.environ.get("WEATHER_EXPLORE_W", "0.45"))   # poids d'exploration (paper) avant d'avoir LIVE_MIN_N événements résolus
W_WEATHER_MAX = 0.80
WEATHER_MIN_Q = 0.25           # pas de pari sur une issue que le modèle juge < 10% (queues de loi normale peu fiables)
METAR_ENABLED = os.environ.get("METAR", "1") == "1"     # marchés météo du jour même: tient compte du maximum déjà observé (METAR)

# Crypto (marchés de prix BTC/ETH/SOL/XRP/DOGE) — OPT-IN: CRYPTO=1. Les marchés les plus arbitrés: poids bas au départ.
CRYPTO_ENABLED = os.environ.get("CRYPTO", "0") == "1"
CRYPTO_MIN_LIQ = 300.0
CRYPTO_MAX_SPREAD = 0.06
CRYPTO_EXPLORE_W = float(os.environ.get("CRYPTO_EXPLORE_W", "0.35"))
W_CRYPTO_MAX = 0.50

# Actions / indices (clôtures à une date) — OPT-IN: EQUITY=1 (matières premières: en plus EQUITY_COMMODITIES=1, approximatif)
EQUITY_ENABLED = os.environ.get("EQUITY", "0") == "1"
EQUITY_MIN_LIQ = 100.0
EQUITY_MAX_SPREAD = 0.10
EQUITY_EXPLORE_W = float(os.environ.get("EQUITY_EXPLORE_W", "0.35"))
W_EQUITY_MAX = 0.50

# Niches (tournoi) — OPT-IN: NICHE=1, NICHE_LIST=econ,baserate. Une niche = un module de niche_markets.py.
# Poids d'exploration bas, mises minuscules, règle d'élimination appliquée sur le Skill LIVE (voir niche_verdict).
NICHE_ENABLED = os.environ.get("NICHE", "0") == "1"
NICHE_LIST = [n.strip() for n in os.environ.get("NICHE_LIST", "econ").split(",") if n.strip()]
NICHE_MIN_LIQ = 100.0
NICHE_MAX_SPREAD = 0.10
NICHE_EXPLORE_W = float(os.environ.get("NICHE_EXPLORE_W", "0.35"))
W_NICHE_MAX = 0.50
NICHE_MAX_POS_FRAC = float(os.environ.get("NICHE_MAX_POS_FRAC", "0.01"))   # mise max par pari en phase de tournoi
NICHE_KILL_N = 40              # unités résolues (échéances distinctes) avant verdict
NICHE_KEEP_SKILL = 0.015       # skill LIVE minimal pour être candidate
NICHE_KEEP_T = 1.65            # et statistique t minimale (4 niches testées: évite de couronner un coup de chance)


# ==========================================
# 1. UTILITAIRES
# ==========================================
def now_utc():
    return datetime.now(timezone.utc)


def logit(p):
    p = min(max(float(p), 1e-3), 1 - 1e-3)
    return math.log(p / (1 - p))


def sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z))


def _jl(x):
    """Gamma renvoie outcomes / outcomePrices / clobTokenIds comme des chaînes JSON (double encodage)."""
    if isinstance(x, list):
        return x
    try:
        return json.loads(x) if x else []
    except (TypeError, ValueError):
        return []


def _num(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def parse_ts(s):
    if not s:
        return None
    s = str(s).strip().replace(" ", "T")
    if re.search(r"[+-]\d{2}$", s):
        s += ":00"
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def http_get(url, params=None, retries=2, timeout=20):
    last = RuntimeError(f"http_get: échec après {retries} tentatives ({url})")   # évite `raise None` si 3x 429
    for i in range(retries):
        try:
            r = requests.get(url, params=params, timeout=timeout, headers={"User-Agent": "pm-paper-agent/0.1"})
            if r.status_code == 429:
                last = RuntimeError(f"HTTP 429 (rate limit) sur {url}")
                time.sleep(2 ** (i + 1))
                continue
            r.raise_for_status()
            return r.json()
        except requests.HTTPError as e:
            last = e
            if e.response is not None and e.response.status_code < 500:
                raise                      # 4xx hors 429: inutile de réessayer
            time.sleep(1.5 * (i + 1))
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    raise last


# Open-Meteo: cache disque 30 min + repli sur la dernière réponse valide (< 6 h) si 429/5xx/corps vide/JSON invalide.
# Lambda: résolution tardive de http_get (le selftest le remplace).
http_forecast = sbr.resilient_get(lambda *a, **k: http_get(*a, **k), cache_dir=os.environ.get("HTTP_CACHE_DIR", ".cache_http"))


# ==========================================
# 2. DONNÉES POLYMARKET (lecture seule, sans authentification)
# ==========================================
def parse_market(m):
    """Normalise un marché Gamma. Seuls les marchés binaires Yes/No sont gérés (chaque candidat d'un événement multiple est un marché Yes/No)."""
    outcomes = [str(o).strip().lower() for o in _jl(m.get("outcomes"))]
    prices = _jl(m.get("outcomePrices"))
    tokens = _jl(m.get("clobTokenIds"))
    if outcomes != ["yes", "no"] or len(prices) != 2 or len(tokens) != 2:
        return None
    p = _num(prices[0], None)
    if p is None:
        return None
    bid, ask = _num(m.get("bestBid"), None), _num(m.get("bestAsk"), None)
    if bid is None or ask is None or ask <= bid:
        sp = _num(m.get("spread"), 0.02)
        bid, ask = max(0.01, p - sp / 2), min(0.99, p + sp / 2)
    end_ts = parse_ts(m.get("endDate"))
    ev = (m.get("events") or [{}])[0] if isinstance(m.get("events"), list) and m.get("events") else {}
    return {
        "id": str(m.get("id")), "q": m.get("question") or "", "slug": m.get("slug") or "",
        "desc": m.get("description") or "", "event": str(ev.get("id") or m.get("slug") or m.get("id")),
        "yes_token": str(tokens[0]), "no_token": str(tokens[1]),
        "p": p, "bid": bid, "ask": ask, "spread": ask - bid,
        "end_ts": end_ts, "end_iso": m.get("endDate") or "",
        "days_left": (end_ts - now_utc().timestamp()) / 86400.0 if end_ts else 0.0,
        "closed_ts": parse_ts(m.get("closedTime")),
        "vol": _num(m.get("volumeNum") or m.get("volume")), "liq": _num(m.get("liquidityNum") or m.get("liquidity")),
        "closed": bool(m.get("closed")), "accepting": m.get("acceptingOrders") is not False,
        "prices": [_num(prices[0]), _num(prices[1])],
    }


def resolved_outcome(mk):
    """'YES' / 'NO' une fois le marché clos ET payé (prix >= 0.99), sinon None (en attente, litige ou 50/50)."""
    if not mk or not mk["closed"]:
        return None
    if mk["prices"][0] >= 0.99:
        return "YES"
    if mk["prices"][1] >= 0.99:
        return "NO"
    return None

def tradable(mk):
    return bool(mk and mk["accepting"] and not mk["closed"] and mk["liq"] >= MIN_LIQ and mk["vol"] >= MIN_VOL
                and DAYS_MIN <= mk["days_left"] <= DAYS_MAX and PRICE_MIN <= mk["p"] <= PRICE_MAX
                and mk["spread"] <= MAX_SPREAD)


def fetch_open_markets(n=SCAN_MAX):
    out, off, t0 = [], 0, now_utc()
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    while len(out) < n:
        params = {"active": "true", "closed": "false", "limit": 100, "offset": off,
                  "order": "volume24hr", "ascending": "false",
                  "liquidity_num_min": MIN_LIQ, "volume_num_min": MIN_VOL,
                  "end_date_min": (t0 + timedelta(days=DAYS_MIN)).strftime(fmt),
                  "end_date_max": (t0 + timedelta(days=DAYS_MAX)).strftime(fmt)}
        batch = http_get(f"{GAMMA}/markets", params)
        if not batch:
            break
        out += batch
        off += 100
        if len(batch) < 100:
            break
        time.sleep(0.3)
    return out


def _fetch_one_market(mid):
    try:
        m = http_get(f"{GAMMA}/markets/{mid}")
        if isinstance(m, list):
            m = m[0] if m else None
        return parse_market(m) if m else None
    except Exception as e:
        print(f"[WARN] Lecture marché {mid} échouée ({e})")
        return None


def fetch_markets_by_ids(ids):
    """Lecture en parallèle (6 threads): le règlement séquentiel prenait ~65 s pour ~35 marchés."""
    ids = list(ids)
    out = {}
    if not ids:
        return out
    with ThreadPoolExecutor(max_workers=6) as ex:
        for mk in ex.map(_fetch_one_market, ids):
            if mk:
                out[mk["id"]] = mk
    return out


def fetch_history(token, start_ts, end_ts, fidelity=60):
    """Historique de prix du token YES, par tranches de 14 jours (les longues plages renvoient du vide)."""
    pts, cur = [], int(start_ts)
    while cur < end_ts:
        nxt = min(cur + 14 * 86400, int(end_ts))
        try:
            d = http_get(f"{CLOB}/prices-history", {"market": token, "startTs": cur, "endTs": nxt, "fidelity": fidelity})
        except Exception:
            d = {}
        pts += [(int(x["t"]), float(x["p"])) for x in (d or {}).get("history", [])]
        cur = nxt
        time.sleep(0.15)
    return sorted(dict(sorted(pts)).items())   # un seul point par timestamp


# ==========================================
# 3. FEATURES, STAT, ML
# ==========================================
def feature_vector(hist, snap_ts, days_left, p_now=None):
    h = [(t, p) for t, p in hist if t <= snap_ts]
    if len(h) < 8:
        return None
    ts = np.array([t for t, _ in h], float)
    ps = np.array([p for _, p in h], float)
    p = float(p_now if p_now is not None else ps[-1])

    def ago(sec):
        i = int(np.searchsorted(ts, snap_ts - sec, side="right")) - 1
        return float(ps[max(i, 0)])

    w7 = ps[ts >= snap_ts - 7 * 86400]
    return {"logit_p": logit(p), "chg_1d": p - ago(86400), "chg_7d": p - ago(7 * 86400),
            "std_7d": float(np.std(w7)) if len(w7) >= 5 else 0.0, "log_days": math.log1p(max(days_left, 0.0))}


CANDS = {
    "platt": (["logit_p"], lambda: LogisticRegression(C=10.0)),
    "logit": (FEATURES, lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.5))),
    "hgb": (FEATURES, lambda: HistGradientBoostingClassifier(max_depth=3, max_iter=120, learning_rate=0.05,
                                                             l2_regularization=1.0, min_samples_leaf=40, random_state=0)),
}


def _brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def load_train():
    if not os.path.exists(TRAIN_FILE):
        return None
    df = pd.read_csv(TRAIN_FILE)
    return df.dropna(subset=FEATURES + ["y", "t_end", "market_id"]) if len(df) else None


def fit_models(df, n_splits=4):
    """Validation temporelle PAR MARCHÉ (aucun marché à cheval train/val). Skill = 1 - Brier(modèle) / Brier(prix)."""
    if df is None or len(df) < MIN_TRAIN or df["market_id"].nunique() < MIN_TRAIN_MARKETS:
        return None
    df = df.sort_values("t_end").reset_index(drop=True)
    mids = df.drop_duplicates("market_id")["market_id"].tolist()
    p_mkt = 1.0 / (1.0 + np.exp(-df["logit_p"].values))
    b_mkt, b_mod = [], {k: [] for k in CANDS}
    for tr, va in TimeSeriesSplit(n_splits=n_splits).split(mids):
        itr = df["market_id"].isin({mids[i] for i in tr}).values
        iva = df["market_id"].isin({mids[i] for i in va}).values
        if iva.sum() < 50 or itr.sum() < 100 or df.loc[itr, "y"].nunique() < 2:
            continue
        b_mkt.append(_brier(df.loc[iva, "y"], p_mkt[iva]))
        for k, (cols, mk_) in CANDS.items():
            m = mk_().fit(df.loc[itr, cols], df.loc[itr, "y"])
            b_mod[k].append(_brier(df.loc[iva, "y"], m.predict_proba(df.loc[iva, cols])[:, 1]))
    if not b_mkt:
        return None
    skill = {k: float(1 - np.mean(v) / np.mean(b_mkt)) for k, v in b_mod.items()}
    ml_name = max(("logit", "hgb"), key=lambda k: skill[k]) if os.environ.get("ENABLE_HGB", "0") == "1" else "logit"  # V2: hgb écarté par défaut
    fitted = {k: CANDS[k][1]().fit(df[CANDS[k][0]], df["y"]) for k in ("platt", ml_name)}
    return {"fitted": fitted, "ml_name": ml_name, "skill": skill, "n_rows": int(len(df)), "n_markets": len(mids)}


def predict(models, name, x):
    cols = CANDS[name][0]
    return float(models["fitted"][name].predict_proba(pd.DataFrame([x])[cols])[0, 1])


# ==========================================
# 4. GEMINI (probabilité à l'aveugle + sélection automatique du modèle gratuit)
# ==========================================
_gc = None
_ACTIVE_MODEL = None

def resolve_best_free_model(client):
    """Interroge l'API Google pour sélectionner le modèle récent gratuit et compatible."""
    global _ACTIVE_MODEL
    if _ACTIVE_MODEL:
        return _ACTIVE_MODEL
    env_model = os.environ.get("GEMINI_MODEL")
    if env_model and env_model != "auto":
        _ACTIVE_MODEL = env_model
        return _ACTIVE_MODEL

    # Liste de priorité (du plus performant au plus léger, incluant les modèles gratuits actifs)
    preferred = [
        "gemini-4-hydrogen",
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash-lite",
    ]
    try:
        # Récupère tous les modèles accessibles avec votre clé API
        available = []
        for m in client.models.list():
            name = m.name.replace("models/", "")
            methods = getattr(m, "supported_generation_methods", []) or []
            if "generateContent" in methods or not methods:
                # Exclut les variantes spécialisées (audio, image, vidéo, live, tts)
                if not any(x in name for x in ("image", "tts", "live", "transcribe", "omni", "embedding", "lyria", "robotics")):
                    available.append(name)

        # 1. Cherche le meilleur modèle de notre liste de priorité
        for p in preferred:
            if p in available:
                _ACTIVE_MODEL = p
                print(f"[GEMINI] Modèle sélectionné automatiquement : {_ACTIVE_MODEL}")
                return _ACTIVE_MODEL

        # 2. Sinon, prend le modèle 'hydrogen' ou 'flash' le plus récent disponible
        dynamic = sorted(
            [a for a in available if ("hydrogen" in a or "flash" in a) and "preview" not in a],
            key=lambda n: (0 if "lite" in n.lower() else 1, [int(x) for x in re.findall(r"\d+", n)]),
            reverse=True
        )
        if dynamic:
            _ACTIVE_MODEL = dynamic[0]
            print(f"[GEMINI] Nouveau modèle détecté automatiquement : {_ACTIVE_MODEL}")
            return _ACTIVE_MODEL
    except Exception as e:
        print(f"[GEMINI] Détection auto échouée ({e}), repli par défaut.")

    _ACTIVE_MODEL = "gemini-3.8-flash"
    return _ACTIVE_MODEL

def get_gemini():
    global _gc
    if GEMINI_MODE == "off" or genai is None or not os.environ.get("GEMINI_API_KEY"):
        return None
    if _gc is None:
        _gc = genai.Client(
            api_key=os.environ["GEMINI_API_KEY"],
            http_options=types.HttpOptions(timeout=15000),  # 15 secondes max par requête
        )
        resolve_best_free_model(_gc)
    return _gc


# ==========================================
# MULTI-LLM PARALLEL BENCHMARK (Gemini vs Groq vs OpenRouter Free)
# Env:
#   GROQ_API_KEY, GROQ_MODEL (default: openai/gpt-oss-120b), GROQ_FALLBACK_MODEL (default: openai/gpt-oss-20b)
#   GROQ_PROBS (default: 1 if key present), GROQ_AUDIT (default: 1 if key present)
#   OPENROUTER_API_KEY, OPENROUTER_MODEL (default: openrouter/free)
#   OPENROUTER_PROBS (default: 1 if key present), OPENROUTER_AUDIT (default: 1 if key present)
#   LLM_SHADOW_TTL_DAYS (default: uses GEMINI_TTL_DAYS)
# Note: Groq & OpenRouter run in SHADOW mode alongside Gemini: their probabilities and audits
# are logged in state["eval"], state["pending_eval"], state["skill_log"], and state["llm_usage"]
# so compare_bots_llm_arena.py can compare Brier skill, calls/day, and audit verdicts side by side.
# ==========================================
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_FALLBACK_MODEL = os.environ.get("GROQ_FALLBACK_MODEL", "openai/gpt-oss-20b")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODEL = os.environ.get("OPENROUTER_MODEL", "openrouter/free")
OPENROUTER_FALLBACK_MODEL = os.environ.get("OPENROUTER_FALLBACK_MODEL", "google/gemma-4-31b-it:free")
_LLM_CFG = {
    "groq": (GROQ_URL, "GROQ_API_KEY", GROQ_MODEL, GROQ_FALLBACK_MODEL),
    "openrouter": (OPENROUTER_URL, "OPENROUTER_API_KEY", OPENROUTER_MODEL, OPENROUTER_FALLBACK_MODEL),
}


def _llm_flag_on(provider: str, kind: str) -> bool:
    _, key_env, _, _ = _LLM_CFG[provider]
    has_key = bool((os.environ.get(key_env) or "").strip())
    if not has_key:
        return False
    env_name = f"{provider.upper()}_{kind.upper()}"
    raw = os.environ.get(env_name)
    if raw is None or raw.strip() == "":
        return True
    return raw.strip().lower() in {"1", "true", "yes", "on", "oui"}


def _llm_usage_log(state, provider: str, kind: str, status: str, today: str):
    u = state.setdefault("llm_usage", {}).setdefault(provider, {}).setdefault(today, {})
    k = f"{kind}:{status}"
    u[k] = u.get(k, 0) + 1


def _call_openai_compat(provider: str, prompt: str, json_mode: bool = False,
                        temperature: float = 0.0, timeout: int = 30) -> str | None:
    url, key_env, primary, fallback = _LLM_CFG[provider]
    key = (os.environ.get(key_env) or "").strip()
    if not key:
        return None
    sys_msg = "Reply strictly with valid JSON." if json_mode else "Be concise and accurate."
    payload = {
        "messages": [
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "max_tokens": int(os.environ.get("LLM_MAX_TOKENS", "2048")),
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    for m in dict.fromkeys([primary, fallback]):
        if provider == "openrouter" and m != "openrouter/free" and not m.endswith(":free"):
            print(f"[OPENROUTER] Refusing non-free model {m!r}; forcing openrouter/free")
            m = "openrouter/free"
        payload_m = {**payload, "model": m}
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (compatible; bot-llm/1.0)",
        }
        if provider == "openrouter":
            headers["HTTP-Referer"] = "https://github.com/cornelisfrancois1977"
            headers["X-Title"] = "Trading-Bot-LLM"
        try:
            r = requests.post(url, headers=headers, json=payload_m, timeout=max(1, int(timeout)))
            if r.status_code == 400 and "response_format" in payload_m:
                payload_no_rf = {k: v for k, v in payload_m.items() if k != "response_format"}
                r = requests.post(url, headers=headers, json=payload_no_rf, timeout=max(1, int(timeout)))
            if r.status_code in (429, 500, 502, 503, 504):
                ra = r.headers.get("Retry-After")
                try:
                    delay = min(10.0, max(0.0, float(ra))) if ra is not None else 1.5
                except (TypeError, ValueError):
                    delay = 1.5
                time.sleep(delay)
                continue
            if not r.ok:
                print(f"[{provider.upper()}] {m} HTTP {r.status_code}: {(r.text or '').replace(chr(10), ' ')[:200]}")
                continue
            msg = ((r.json().get("choices") or [{}])[0].get("message") or {})
            txt = (msg.get("content") or "").strip()
            if not txt:
                alt = (msg.get("reasoning") or msg.get("reasoning_content") or "").strip()
                if alt and (not json_mode or ("{" in alt and "}" in alt)):
                    txt = alt
            if txt:
                return txt
            print(f"[{provider.upper()}] {m} empty content")
            continue
        except Exception as e:
            print(f"[{provider.upper()}] {m} erreur ({e})")
            continue
    return None


def _ask_llm_prob(provider: str, mk, today: str):
    prompt = (
        f"Today is {today}. Estimate the probability that this prediction market resolves YES.\n"
        "Do NOT try to recall or guess the current market price. Reason from evidence: base rates, current news, "
        "and the resolution rules.\n"
        f"Question: {mk['q']}\nResolution rules (may be truncated): {mk['desc'][:1200]}\nMarket closes: {mk['end_iso']}\n"
        'Reply with ONLY a JSON object: {"p_yes": <float between 0.02 and 0.98>, '
        '"confidence": "low|medium|high", "reason": "<max 25 words>"}')
    txt = _call_openai_compat(provider, prompt, json_mode=True, temperature=0.0)
    if not txt:
        raise RuntimeError(f"{provider} returned empty response")
    m = re.search(r"\{.*\}", txt, re.S)
    d = json.loads(m.group(0))
    return float(np.clip(float(d["p_yes"]), 0.02, 0.98)), str(d.get("confidence", ""))


def llm_probs(provider: str, state, mks, today: str) -> dict:
    if not _llm_flag_on(provider, "probs"):
        return {}
    cache_key = f"{provider}_cache"
    cache, out = state.setdefault(cache_key, {}), {}
    t = datetime.fromisoformat(today)
    ttl = int(os.environ.get("LLM_SHADOW_TTL_DAYS", str(GEMINI_TTL_DAYS)))
    for mk in mks:
        c = cache.get(mk["id"])
        if c and (t - datetime.fromisoformat(c["date"])).days < ttl and c.get("q", mk["q"]) == mk["q"]:
            out[mk["id"]] = c["p"]
            _llm_usage_log(state, provider, "probs", "CACHE", today)
            continue
        try:
            p, conf = _ask_llm_prob(provider, mk, today)
            cache[mk["id"]] = {"date": today, "p": p, "conf": conf, "q": mk["q"]}
            out[mk["id"]] = p
            _llm_usage_log(state, provider, "probs", "OK", today)
        except Exception as e:
            _llm_usage_log(state, provider, "probs", "ERR", today)
            print(f"[{provider.upper()}] {mk['id']} ignoré ({e})")
        time.sleep(0.5)
    state[cache_key] = {k: v for k, v in cache.items() if (t - datetime.fromisoformat(v["date"])).days < 30}
    return out


def shadow_llm_audit(provider: str, state, ctx: dict, today: str) -> dict | None:
    if not _llm_flag_on(provider, "audit"):
        return None
    prompt = ("You are a skeptical risk auditor for a prediction-market paper-trading bot. "
              "Should this candidate trade be APPROVED or REJECTED? Look for stale news, ambiguous resolution rules, "
              "inverted YES/NO wording, or obvious mismodeling.\n"
              'Reply strictly with JSON: {"verdict": "APPROVE|REJECT", "reason": "<max 25 words>"}\n'
              + json.dumps(ctx, ensure_ascii=False))
    try:
        txt = _call_openai_compat(provider, prompt, json_mode=True, temperature=0.0)
        m = re.search(r"\{.*\}", txt or "", re.S)
        d = json.loads(m.group(0))
        v = str(d.get("verdict", "SKIP")).upper()
        if v not in ("APPROVE", "REJECT"):
            v = "SKIP"
        _llm_usage_log(state, provider, "audit", v, today)
        return {"verdict": v, "reason": str(d.get("reason", ""))[:160]}
    except Exception as e:
        _llm_usage_log(state, provider, "audit", "ERR", today)
        print(f"[{provider.upper()}-AUDIT] erreur ({e})")
        return None

_FALLBACK_MODELS = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"]

# Throttle Gemini Free Tier (5 req/min → ~13 s entre appels)
GEMINI_MIN_INTERVAL_S = float(os.environ.get("GEMINI_MIN_INTERVAL_S", "13.0"))

def _call_gemini(client, prompt, config_fn):
    candidates = [_ACTIVE_MODEL] + [m for m in _FALLBACK_MODELS if m != _ACTIVE_MODEL]
    last_err = None
    for idx, model_name in enumerate(candidates):
        try:
            return client.models.generate_content(model=model_name, contents=prompt, config=config_fn())
        except Exception as e:
            last_err = e
            msg = str(e)
            if any(code in msg for code in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED")) and idx + 1 < len(candidates):
                time.sleep(min(2 ** idx, 8))  # 1s, 2s, 4s
                continue
            raise
    raise last_err


def _ask_gemini(client, mk, today):
    prompt = (
        f"Today is {today}. Estimate the probability that this prediction market resolves YES.\n"
        "Do NOT try to recall or guess the current market price. Reason from evidence: base rates, current news, "
        "and the resolution rules.\n"
        f"Question: {mk['q']}\nResolution rules (may be truncated): {mk['desc'][:1200]}\nMarket closes: {mk['end_iso']}\n"
        'Reply with ONLY a JSON object: {"p_yes": <float between 0.02 and 0.98>, '
        '"confidence": "low|medium|high", "reason": "<max 25 words>"}')

    def cfg_with_search():
        return types.GenerateContentConfig(
            temperature=0.0,
            tools=[types.Tool(google_search=types.GoogleSearch())],
        )

    def cfg_plain():
        return types.GenerateContentConfig(temperature=0.0)

    # 1) Tentative avec Google Search (profite du fallback _call_gemini)
    try:
        resp = _call_gemini(client, prompt, cfg_with_search)
    except Exception:
        # 2) Repli sans search grounding (certains modèles Lite ne le supportent pas)
        resp = _call_gemini(client, prompt, cfg_plain)

    m = re.search(r"\{.*\}", resp.text or "", re.S)
    d = json.loads(m.group(0))
    return float(np.clip(float(d["p_yes"]), 0.02, 0.98)), str(d.get("confidence", ""))


def gemini_probs(state, mks, today):
    if not GEMINI_PROBS or gemini_harmful(state):
        return {}
    client = get_gemini()
    if not client:
        return {}
    cache, out = state.setdefault("gemini_cache", {}), {}
    t = datetime.fromisoformat(today)
    _last_call = [0.0]  # dernier appel API (monotonic)

    def _throttle():
        elapsed = time.monotonic() - _last_call[0]
        if elapsed < GEMINI_MIN_INTERVAL_S:
            time.sleep(GEMINI_MIN_INTERVAL_S - elapsed)
        _last_call[0] = time.monotonic()

    for mk in mks:
        c = cache.get(mk["id"])
        if c and (t - datetime.fromisoformat(c["date"])).days < GEMINI_TTL_DAYS and c.get("q", mk["q"]) == mk["q"]:
            out[mk["id"]] = c["p"]
            sbr.gemini_usage(state, "probs", "CACHE", today)
            continue
        try:
            _throttle()
            p, conf = _ask_gemini(client, mk, today)
            cache[mk["id"]] = {"date": today, "p": p, "conf": conf, "q": mk["q"]}
            out[mk["id"]] = p
            sbr.gemini_usage(state, "probs", "OK", today)
        except Exception as e:
            sbr.gemini_usage(state, "probs", "ERR", today)
            print(f"[GEMINI] {mk['id']} ignoré ({e})")
    state["gemini_cache"] = {k: v for k, v in cache.items() if (t - datetime.fromisoformat(v["date"])).days < 30}
    return out

# ==========================================
# 5. POIDS APPRIS, BLEND, EDGE, SIZING
# ==========================================
def _gemini_json(client, prompt, search=False):
    kw = {"tools": [types.Tool(google_search=types.GoogleSearch())]} if search else {}
    resp = client.models.generate_content(model=_ACTIVE_MODEL, contents=prompt,
                                          config=types.GenerateContentConfig(temperature=0.0, **kw))
    m = re.search(r"\{.*\}", resp.text or "", re.S)
    return json.loads(m.group(0))


def audit_context(state, mk, si, stake, srcs, wts, wsp):
    ctx = {"question": mk["q"], "rules": mk["desc"][:800], "market_yes_price": round(mk["p"], 3),
           "spread": round(mk["spread"], 3), "liquidity_usd": round(mk["liq"]), "days_left": round(mk["days_left"], 1),
           "proposed_side": si[0], "entry_price": round(si[1], 3), "model_prob_of_side": round(si[2], 3),
           "edge": round(si[3], 3), "stake_usd": stake, "family": fam_of(wsp),
           "source_probs_yes": {k: round(v, 3) for k, v in srcs.items() if v is not None}, "source_weights": wts,
           "open_positions_same_event": sum(1 for q in state["positions"].values() if q.get("event") == mk["event"])}
    if wsp:
        fam_ = fam_of(wsp)
        r3 = lambda v: None if v is None else round(v, 3)
        px_side = mk["p"] if si[0] == "YES" else 1.0 - mk["p"]
        ctx["quant_checks"] = {"model_minus_market_prob_of_side": round(si[2] - px_side, 3),
                               "raw_model_prob_yes": r3(srcs.get(fam_ + "_raw", srcs.get(fam_))),
                               "ml_corrected_prob_yes": r3(srcs.get(fam_ + "_ml")),
                               "ml_correction_is_active": bool(wsp.get("ml_active")),
                               "open_positions_same_family": sum(1 for q in state["positions"].values() if q.get("family") == fam_)}
    if wsp and wsp.get("kind") == "crypto":
        ctx["crypto"] = {"asset": wsp["asset"], "mode": wsp["mode"], "lo": wsp["lo"], "hi": wsp["hi"], "strike": wsp["strike"],
                         "resolution_date": wsp["date"], "spot_now": round(wsp.get("spot", 0.0), 2), "hours_left": wsp.get("tau_h"),
                         "annualized_vol": wsp.get("vol_ann"), "deribit_implied_vol": wsp.get("iv_ann"),
                         "rules_source_hint": wsp.get("src")}
    elif wsp and wsp.get("kind") == "equity":
        ctx["equity"] = {"asset": wsp["asset"], "type": wsp.get("atype"), "mode": wsp["mode"], "lo": wsp["lo"], "hi": wsp["hi"],
                         "resolution_date": wsp["date"], "spot_now": round(wsp.get("spot", 0.0), 2),
                         "trading_days_of_variance": wsp.get("n_days"), "daily_vol": wsp.get("sigma_d"),
                         "price_source": wsp.get("px_source"), "rules_source_hint": wsp.get("src")}
    elif wsp and wsp.get("kind") == "niche":
        ctx["niche"] = {k: v for k, v in wsp.items() if k not in ("kind", "ml_active")}
    elif wsp:
        ctx["weather"] = {"intraday_obs_used": bool(wsp.get("intraday")), "observed_max_c_today": wsp.get("obs_max_c"),
                          "station": wsp["icao"], "unit": wsp["unit"], "band": [wsp["lo"], wsp["hi"]],
                          "target_date": wsp["date"], "forecast_mean_c": round(wsp["mu_c"], 1), "lead_days": wsp["lead"],
                          "sigma_c": round(wsp.get("sigma_c", 0.0), 2)}
    return ctx


def gemini_audit(ctx):
    """Veto des ABERRATIONS uniquement (question mal lue, unité / date / station incohérentes, edge peu crédible vu la liquidité,
    règles ambiguës, doublon corrélé). Gemini ne rejette pas parce qu'il aurait une autre probabilité. Échec = on laisse passer."""
    client = get_gemini()
    if not client or not GEMINI_AUDIT:
        return {"verdict": "SKIP", "comment": ""}
    prompt = (
        f"Today is {now_utc():%Y-%m-%d}. You are the risk reviewer of a PAPER-trading bot on Polymarket. "
        "A quantitative model proposes the bet below. Your only job is to catch obvious data bugs: "
        "stale spot price off by >10%, wrong temperature unit (C vs F), or contradictory intraday weather obs. "
        "Do NOT reject because of the year 2026, short time left, or because you disagree with the probability. "
        'Reply ONLY with JSON: {"verdict": "APPROVE" or "REJECT", "comment": "<in French, max 35 words>"}\n'
        + json.dumps(ctx, ensure_ascii=False))
    last = None
    for attempt in range(2):                         # une relance: une erreur réseau ponctuelle ne doit pas suspendre l'audit
        try:
            d = _gemini_json(client, prompt)
            v = str(d.get("verdict", "")).upper()
            return {"verdict": v if v in ("APPROVE", "REJECT") else "SKIP", "comment": str(d.get("comment", ""))[:400]}
        except Exception as e:
            last = e
            if attempt == 0:
                time.sleep(1.0)
    print(f"[GEMINI-AUDIT] Indisponible ({last}).")
    return {"verdict": "SKIP", "comment": ""}




# ==========================================
# V2: COMITÉ DE VETO MULTI-LLM INDÉPENDANT + APIs GRATUITES
# ==========================================
VETO_COMMITTEE_MIN_REJECT = int(os.environ.get("VETO_COMMITTEE_MIN_REJECT", "2"))
VETO_COMMITTEE_PROVIDERS = [
    p.strip() for p in os.environ.get("VETO_COMMITTEE_PROVIDERS", "gemini,groq,openrouter").split(",")
    if p.strip()
]
ENABLE_HGB = os.environ.get("ENABLE_HGB", "0") == "1"


def fetch_deribit_index(currency: str = "BTC") -> float | None:
    """Prix d'indice spot public Deribit (sans clé API)."""
    try:
        r = requests.get(
            "https://www.deribit.com/api/v2/public/get_index_price",
            params={"index_name": f"{currency.lower()}_usd"},
            timeout=6,
        )
        if r.status_code == 200:
            return float(r.json().get("result", {}).get("index_price"))
    except Exception:
        pass
    return None


def fetch_clob_imbalance(token_id: str) -> float | None:
    """Déséquilibre bid/ask du carnet CLOB Polymarket (-1 à +1, sans clé API)."""
    if not token_id:
        return None
    try:
        r = requests.get(
            "https://clob.polymarket.com/book",
            params={"token_id": str(token_id)},
            timeout=6,
        )
        if r.status_code != 200:
            return None
        d = r.json()
        bids = sum(float(x.get("size", 0)) for x in (d.get("bids") or [])[:5])
        asks = sum(float(x.get("size", 0)) for x in (d.get("asks") or [])[:5])
        tot = bids + asks
        return round((bids - asks) / tot, 4) if tot > 0 else None
    except Exception:
        return None


def fetch_binance_spot(symbol: str = "BTCUSDT") -> float | None:
    """Prix spot public Binance (sans clé API)."""
    try:
        r = requests.get(
            "https://api.binance.com/api/v3/ticker/price",
            params={"symbol": symbol.upper()},
            timeout=6,
        )
        if r.status_code == 200:
            return float(r.json().get("price"))
    except Exception:
        pass
    return None


def _has_any_audit_llm() -> bool:
    """True si au moins un LLM du comité de veto (Gemini, Groq, OpenRouter...) est configuré."""
    if GEMINI_AUDIT and get_gemini() is not None:
        return True
    if not GEMINI_AUDIT:
        return False
    return any(p in _LLM_CFG and _llm_flag_on(p, "audit") for p in VETO_COMMITTEE_PROVIDERS)


def _format_consensus_label(verdict: str, n_approve: int, n_reject: int, n_votes: int) -> str:
    if n_votes <= 0:
        return "SKIP"
    if verdict == "REJECT":
        return f"STRONG REJECT ({n_reject}/{n_votes})" if n_reject == n_votes and n_votes >= 2 else f"REJECT ({n_reject}/{n_votes})"
    return f"STRONG APPROVE ({n_approve}/{n_votes})" if n_approve == n_votes and n_votes >= 2 else f"APPROVE ({n_approve}/{n_votes})"


def _query_committee_router(prov: str, ctx: dict, timeout: int = 35) -> dict | None:
    """Interroge un fournisseur indépendamment via llm_router (pattern Alpaca multi-LLM)."""
    try:
        import llm_router
    except Exception:
        return None
    prompt = (
        f"Today is {now_utc():%Y-%m-%d}. You are an independent skeptical risk auditor for a Polymarket paper-trading bot. "
        "Decide whether this candidate bet should be APPROVED or REJECTED. Focus on obvious data bugs, stale spot prices, "
        "wrong temperature units (C vs F), contradictory intraday obs, ambiguous resolution rules, or inverted YES/NO wording. "
        "Do NOT reject merely because of the year 2026 or short time left.\n"
        'Reply strictly with JSON: {"verdict": "APPROVE|REJECT", "conviction": 1-5, "reason": "<max 25 words>"}\n'
        + json.dumps(ctx, ensure_ascii=False)
    )
    try:
        txt = llm_router.generate_text(
            prompt, task="reasoning", json_mode=True, temperature=0.0,
            timeout=timeout, provider_order=[prov],
        )
        m = re.search(r"\{.*\}", txt or "", re.S)
        if not m:
            return None
        d = json.loads(m.group(0))
        v = str(d.get("verdict", "SKIP")).upper().strip()
        if v not in ("APPROVE", "REJECT"):
            return None
        try:
            conv = max(1, min(5, int(d.get("conviction", 3))))
        except (TypeError, ValueError):
            conv = 3
        reason = str(d.get("reason") or d.get("comment") or "")[:160]
        return {"verdict": v, "conviction": conv, "reason": reason}
    except Exception as e:
        print(f"[COMMITTEE:{prov.upper()}] erreur router ({e})")
        return None


def multi_llm_veto_committee(state, ctx: dict, today: str, max_voters: int = 3) -> dict:
    """Comité de veto parallèle et INDÉPENDANT (aucun LLM ne voit la réponse des autres).
    Règle: REJECT si >= VETO_COMMITTEE_MIN_REJECT votes REJECT (ou 1/1 si un seul votant disponible)."""
    ctx_enriched = dict(ctx)
    tok = ctx.get("token_id") or ctx.get("yes_token")
    if tok and "clob_imbalance" not in ctx_enriched:
        imb = fetch_clob_imbalance(tok)
        if imb is not None:
            ctx_enriched["clob_imbalance"] = imb

    eligible = []
    for prov in VETO_COMMITTEE_PROVIDERS:
        if len(eligible) >= max_voters:
            break
        if prov == "gemini":
            if GEMINI_AUDIT and get_gemini():
                eligible.append(prov)
        elif prov in _LLM_CFG and _llm_flag_on(prov, "audit"):
            eligible.append(prov)

    if not eligible:
        return {
            "verdict": "SKIP", "consensus": "SKIP", "comment": "aucun LLM disponible",
            "votes": {}, "n_approve": 0, "n_reject": 0, "n_votes": 0, "avg_conviction": 0.0,
        }

    def _vote_one(prov: str):
        # Priorité au pattern unifié llm_router quand disponible et hors mocks unitaires
        res = None
        if prov == "gemini":
            res = _query_committee_router(prov, ctx_enriched)
            if res is None:
                raw = gemini_audit(ctx_enriched)
                if raw and raw.get("verdict") in ("APPROVE", "REJECT"):
                    res = {"verdict": raw["verdict"], "conviction": 3, "reason": raw.get("comment", "")}
        else:
            res = _query_committee_router(prov, ctx_enriched)
            if res is None:
                raw = shadow_llm_audit(prov, state, ctx_enriched, today)
                if raw and raw.get("verdict") in ("APPROVE", "REJECT"):
                    res = {"verdict": raw["verdict"], "conviction": 3, "reason": raw.get("reason", "")}
            else:
                _llm_usage_log(state, prov, "audit", res["verdict"], today)
        return prov, res

    votes = {}
    convictions = []
    reasons = []
    with ThreadPoolExecutor(max_workers=len(eligible)) as ex:
        for prov, res in ex.map(_vote_one, eligible):
            if res and res.get("verdict") in ("APPROVE", "REJECT"):
                v = res["verdict"]
                c = int(res.get("conviction", 3))
                votes[prov] = v
                convictions.append(c)
                txt_r = (res.get("reason") or "")[:60]
                reasons.append(f"{prov}:{v}(c{c}:{txt_r})" if txt_r else f"{prov}:{v}(c{c})")

    if not votes:
        return {
            "verdict": "SKIP", "consensus": "SKIP", "comment": "aucun LLM disponible",
            "votes": {}, "n_approve": 0, "n_reject": 0, "n_votes": 0, "avg_conviction": 0.0,
        }

    n_votes = len(votes)
    n_reject = sum(1 for v in votes.values() if v == "REJECT")
    n_approve = n_votes - n_reject
    avg_conv = round(sum(convictions) / len(convictions), 2) if convictions else 0.0
    quorum = 1 if n_votes == 1 else min(VETO_COMMITTEE_MIN_REJECT, n_votes)
    verdict = "REJECT" if n_reject >= quorum else "APPROVE"
    consensus = _format_consensus_label(verdict, n_approve, n_reject, n_votes)
    summary = f"[{consensus}] " + " | ".join(reasons)
    print(f"[COMMITTEE] {consensus} avg_c={avg_conv:.1f} {summary[:160]}")
    return {
        "verdict": verdict, "consensus": consensus, "comment": summary[:400],
        "votes": votes, "n_approve": n_approve, "n_reject": n_reject,
        "n_votes": n_votes, "avg_conviction": avg_conv,
    }


def gemini_postmortem(c):
    client = get_gemini()
    if not client:
        return None
    ctx = {k: c.get(k) for k in ("q", "side", "kind", "outcome", "entry", "exit", "cost", "pnl", "p_final", "edge", "srcs",
                                  "why", "family")}
    prompt = ("You review a closed PAPER trade on Polymarket. Reply ONLY with JSON "
              '{"comment": "<in French, max 40 words: bad luck or model error (calibration, unit, station, news)? One concrete lesson>"}\n'
              + json.dumps(ctx, ensure_ascii=False))
    try:
        return str(_gemini_json(client, prompt).get("comment", ""))[:400] or None
    except Exception as e:
        print(f"[GEMINI-POSTMORTEM] Indisponible ({e})")
        return None


def gemini_brief(ctx):
    client = get_gemini()
    if not client:
        return ""
    prompt = ("Tu es l'analyste d'un fonds en paper trading sur Polymarket. Rédige 3 puces courtes en français (25 mots max chacune): "
              "1) performance et risque, 2) ce que les résultats disent de l'utilité du ML, de la météo et de Gemini par rapport au "
              "prix du marché (reste prudent: petit échantillon), 3) un point d'attention. Données JSON:\n"
              + json.dumps(ctx, ensure_ascii=False))
    try:
        resp = client.models.generate_content(model=_ACTIVE_MODEL, contents=prompt,
                                              config=types.GenerateContentConfig(temperature=0.3))
        return (resp.text or "").strip()
    except Exception as e:
        print(f"[GEMINI-BRIEF] Indisponible ({e})")
        return ""


def live_skill(state, src):
    arr = state.get("eval", {}).get(src, [])[-EVAL_KEEP:]
    if len(arr) < 5:
        return None, len(arr)
    bs, bm = sum(a[0] for a in arr), sum(a[1] for a in arr)
    return (1 - bs / bm if bm > 0 else None), len(arr)


def gemini_harmful(state):
    sk, n = live_skill(state, "gemini")
    return sk is not None and n >= GEMINI_HARM_N and sk < GEMINI_HARM_SKILL


def weather_blocked(state, ws):
    if ((ws or {}).get("kind") or "weather") != "weather":
        return False
    sk, n = live_skill(state, "weather")
    return sk is not None and n >= 100 and sk < WEATHER_BLOCK_SKILL


def source_weights(state, models):
    """stat: plancher si la calibration ne dégrade pas le prix. ML: porte backtest, puis corrigé par le live.
    Gemini: exploration 10% tant que < LIVE_MIN_N résolutions live, puis poids selon skill positif."""
    w = {"stat": 0.0, "ml": 0.0, "gemini": 0.0}
    if models and models["skill"].get("platt", -1) >= 0:
        w["stat"] = W_STAT
    if models:
        bt = models["skill"][models["ml_name"]]
        if bt >= ML_MIN_SKILL:
            base = W_ML_MAX * min(1.0, bt / SKILL_FULL)
            sk, n = live_skill(state, "ml")
            if n >= LIVE_MIN_N and sk is not None:
                base *= max(0.0, min(1.0, sk / SKILL_FULL))
            else:
                base = min(base, ML_UNPROVEN_CAP)      # backtest seul = fragile: poids plafonné tant que pas de preuve live
            w["ml"] = base
    if GEMINI_MODE == "blend":
        sk, n = live_skill(state, "gemini")
        if n < LIVE_MIN_N:
            w["gemini"] = 0.0                          # mesuré (snapshots) mais ne mise pas tant que non prouvé
        elif sk is not None and sk > 0:
            w["gemini"] = W_GEM_MAX * min(1.0, sk / SKILL_FULL)
    tot = sum(w.values())
    if tot > W_TOTAL_MAX:
        w = {k: v * W_TOTAL_MAX / tot for k, v in w.items()}
    return w


def weather_records(state):
    """Enregistrements [brier_modèle, brier_prix, lead] dont l'horizon est autorisé à miser. Les anciens enregistrements
    (sans horizon) sont exclus: leur skill global (-137%) est dominé par les longs horizons."""
    arr = state.get("eval", {}).get("weather", [])[-EVAL_KEEP:]
    return [a for a in arr if len(a) >= 3 and a[2] in WEATHER_BET_LEADS]


def weather_lead_skill(state, lead):
    arr = [a for a in state.get("eval", {}).get("weather", [])[-EVAL_KEEP:] if len(a) >= 3 and a[2] == lead]
    if len(arr) < 5:
        return None, len(arr)
    bs, bm = sum(a[0] for a in arr), sum(a[1] for a in arr)
    return (1 - bs / bm if bm > 0 else None), len(arr)


def weather_weights(state):
    """Aucune mise tant que le skill LIVE (aux horizons autorisés) n'est pas prouvé positif: l'évaluation se fait sur les
    instantanés, pas sur les paris, donc l'exploration n'a pas besoin de miser."""
    if state.get("weather_events", 0) < LIVE_MIN_N:
        return {"weather": 0.0}
    arr = weather_records(state)
    if len(arr) < WEATHER_MIN_RECS:
        return {"weather": 0.0}
    bs, bm = sum(a[0] for a in arr), sum(a[1] for a in arr)
    sk = 1 - bs / bm if bm > 0 else None
    if sk is None or sk <= 0:
        return {"weather": 0.0}
    return {"weather": W_WEATHER_MAX * min(1.0, sk / SKILL_FULL)}


def _days_weights(state, src, days_key, explore, wmax):
    """Poids 0 tant que < LIVE_MIN_N jours résolus ET skill LIVE > 0. `explore` n'est plus utilisé pour miser."""
    sk, _ = live_skill(state, src)
    if len(state.get(days_key, [])) < LIVE_MIN_N or sk is None or sk <= 0:
        return {src: 0.0}
    return {src: wmax * min(1.0, sk / SKILL_FULL)}


def equity_weights(state):
    """Comme la crypto: unité de preuve = jour d'échéance résolu (les strikes d'un même jour sont corrélés)."""
    return _days_weights(state, "equity", "equity_days", EQUITY_EXPLORE_W, W_EQUITY_MAX)


def fam_of(wsp):
    """Étiquette de famille: generic / weather / crypto / equity / niche_<nom>."""
    if not wsp:
        return "generic"
    k = wsp.get("kind") or "weather"
    return "niche_" + wsp["niche"] if k == "niche" else k


def niche_weights(state):
    """Une entrée par niche active: exploration à poids bas tant que < LIVE_MIN_N échéances résolues, puis poids ∝ skill LIVE."""
    out = {}
    for n in NICHE_LIST:
        src = "niche_" + n
        if len(state.get("niche_units", {}).get(n, [])) < LIVE_MIN_N:
            out[src] = 0.0
            continue
        sk, _ = live_skill(state, src)
        out[src] = 0.0 if (sk is None or sk <= 0) else W_NICHE_MAX * min(1.0, sk / SKILL_FULL)
    return out


def niche_verdict(state, name):
    """Règle du tournoi. Retourne (étiquette, skill, n_unités, t). Unité de preuve = échéance résolue."""
    units = len(state.get("niche_units", {}).get(name, []))
    arr = state.get("eval", {}).get("niche_" + name, [])
    sk, _ = live_skill(state, "niche_" + name)
    d = [a[1] - a[0] for a in arr]           # >0: la niche bat le prix sur ce marché
    t = None
    if len(d) >= 10:
        m = sum(d) / len(d)
        sd = math.sqrt(sum((x - m) ** 2 for x in d) / (len(d) - 1))
        t = m / (sd / math.sqrt(len(d))) if sd > 0 else None
    if units < NICHE_KILL_N or sk is None:
        return f"COLLECTE {units}/{NICHE_KILL_N}", sk, units, t
    if sk < 0:
        return "ÉLIMINÉE", sk, units, t
    if sk > NICHE_KEEP_SKILL and t is not None and t >= NICHE_KEEP_T:
        return "CANDIDATE", sk, units, t
    return "PROMETTEUSE (non prouvée)" if sk > NICHE_KEEP_SKILL else "NEUTRE", sk, units, t


def crypto_weights(state):
    """Même logique que la météo, mais l'unité de preuve est le JOUR D'ÉCHÉANCE résolu (toutes les tranches d'un même jour
    sont corrélées): exploration à poids bas tant que < LIVE_MIN_N jours, puis poids proportionnel au skill LIVE."""
    return _days_weights(state, "crypto", "crypto_days", CRYPTO_EXPLORE_W, W_CRYPTO_MAX)


def generic_bets_allowed(state):
    """Les marchés génériques n'ont que des variables dérivées du prix: pari seulement si ML ou Gemini a un skill LIVE > 0."""
    if GENERIC_BET:
        return True
    for src in ("ml", "gemini"):
        sk, n = live_skill(state, src)
        if n >= LIVE_MIN_N and sk is not None and sk > 0:
            return True
    return False


def blend(p_mkt, srcs, w):
    """Mélange en espace logit: le prix du marché est le point d'ancrage, chaque source le déplace selon son poids."""
    z0 = logit(p_mkt)
    z = z0
    for k, v in srcs.items():
        if v is not None and w.get(k, 0) > 0:
            z += w[k] * (logit(v) - z0)
    return sigmoid(z)


def best_side(mk, p_yes):
    """Coût d'entrée réaliste (ask + slippage), edge net par côté. Retourne le meilleur côté."""
    c_yes = min(0.99, mk["ask"] + SLIPPAGE + FEE)
    c_no = min(0.99, (1.0 - mk["bid"]) + SLIPPAGE + FEE)
    e_yes, e_no = p_yes - c_yes, (1.0 - p_yes) - c_no
    if e_yes >= e_no:
        return "YES", c_yes, p_yes, e_yes
    return "NO", c_no, 1.0 - p_yes, e_no


def kelly_fraction(q, cost):
    """Contrat binaire payant 1 acheté au prix `cost`: f* = (q - c) / (1 - c)."""
    return max(0.0, (q - cost) / (1.0 - cost)) if cost < 1 else 0.0


def exposure(state, key=None, val=None):
    return sum(p["cost"] for p in state["positions"].values() if key is None or p.get(key) == val)


MIN_SIDE_PROB = 0.18           # pas de pari si notre modèle estime < 25% de chance de gagner

def stake_for(state, mk, side_info, equity, pos_frac=None):
    side, cost, q, edge = side_info
    # Anti-loterie : évite les cotes extrêmes (< 12 centimes)
    if q < MIN_SIDE_PROB or cost < 0.12:
        return 0.0

    f = kelly_fraction(q, cost) * KELLY_FRAC
    # Plafond progressif : si cost < 0.50, on réduit proportionnellement la mise max autorisée
    dynamic_pos_cap = (MAX_POS_FRAC if pos_frac is None else pos_frac) * equity * min(1.0, cost / 0.50)

    stake = min(f * equity, dynamic_pos_cap, 0.02 * mk["liq"], state["cash"],
                MAX_EVENT_FRAC * equity - exposure(state, "event", mk["event"]),
                MAX_TOTAL_FRAC * equity - exposure(state))
    stake = max(0.0, stake)
    return round(stake, 2) if stake >= MIN_BET else 0.0


# ==========================================
# 6. ÉTAT, JOURNAUX, BROKER PAPIER
# ==========================================
def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            s = json.load(f)
    else:
        s = {"cash": BANKROLL0, "bankroll0": BANKROLL0}
    for k, v in (("positions", {}), ("closed", []), ("pending_eval", {}), ("cooldown", {}), ("equity_log", []),
                 ("eval", {"stat": [], "ml": [], "gemini": [], "groq": [], "openrouter": [], "final": []}), ("gemini_cache", {}), ("groq_cache", {}), ("openrouter_cache", {}), ("llm_usage", {}), ("model_info", {}),
                 ("journal", []), ("vetoes_open", {}), ("veto_results", []), ("skill_log", {}), ("sim", {})):
        s.setdefault(k, v)
    return s


def save_state(state):
    state.setdefault("versions", {}).setdefault(STRATEGY_VERSION, now_utc().strftime("%Y-%m-%d"))
    if DRY_RUN:
        print("[DRY-RUN] État non sauvegardé.")
        return
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    state["closed"] = state["closed"][-2000:]
    state["equity_log"] = state["equity_log"][-3000:]
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, STATE_FILE)


def log_trade(kind, mid, q, side, shares, price, pnl=None, p_final=None, edge=None):
    if DRY_RUN:
        return
    os.makedirs("data", exist_ok=True)
    new = not os.path.exists(TRADES_FILE)
    with open(TRADES_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["ts", "kind", "market_id", "question", "side", "shares", "price", "pnl", "p_final", "edge"])
        w.writerow([now_utc().isoformat(timespec="seconds"), kind, mid, q[:120], side, round(shares, 4),
                    round(price, 4), "" if pnl is None else round(pnl, 4),
                    "" if p_final is None else round(p_final, 4), "" if edge is None else round(edge, 4)])


def log_snapshots(rows):
    if DRY_RUN or not rows:
        return
    os.makedirs("data", exist_ok=True)
    with open(SNAP_FILE, "a") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


    try:
        _snap_max = int(os.environ.get("SNAP_MAX_BYTES", str(40 * 1024 * 1024)))
        if os.path.exists(SNAP_FILE) and os.path.getsize(SNAP_FILE) > _snap_max:
            from collections import deque as _deque
            with open(SNAP_FILE, "rb") as _sf:
                _tail = _deque(_sf, maxlen=40000)
            _tmp = SNAP_FILE + ".tmp"
            with open(_tmp, "wb") as _tf:
                _tf.writelines(_tail)
            os.replace(_tmp, SNAP_FILE)
            print(f"[SNAP] Trimmed {SNAP_FILE} to {len(_tail)} recent lines (cap {_snap_max // (1024*1024)} MB)")
    except Exception as _e:
        print(f"[SNAP] trim skipped: {_e}")
def append_train_rows(rows):
    if DRY_RUN or not rows:
        return
    os.makedirs("data", exist_ok=True)
    cols = ["market_id", "t_snap", "t_end", "y"] + FEATURES + ["src"]
    new = not os.path.exists(TRAIN_FILE)
    with open(TRAIN_FILE, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in cols})


def journal(state, kind, **kw):
    state.setdefault("journal", []).append({"ts": now_utc().timestamp(), "kind": kind, **kw})
    state["journal"] = state["journal"][-500:]


def mark_price(pos, mk):
    """Valeur de liquidation prudente: bid du côté détenu."""
    if mk is None:
        return pos.get("mark", pos["entry_price"])
    return mk["bid"] if pos["side"] == "YES" else 1.0 - mk["ask"]


def open_position(state, mk, side_info, stake, p_final, extra=None):
    side, cost, q, edge = side_info
    shares = stake / cost
    state["cash"] -= stake
    pos = {"side": side, "shares": shares, "cost": stake, "entry_price": cost, "q": mk["q"], "event": mk["event"],
           "end_ts": mk["end_ts"], "opened": now_utc().strftime("%Y-%m-%d"), "p_final": p_final, "edge": edge, "mark": cost, "ver": STRATEGY_VERSION}
    pos.update(extra or {})
    state["positions"][mk["id"]] = pos
    log_trade("open", mk["id"], mk["q"], side, shares, cost, p_final=p_final, edge=edge)
    journal(state, "open", id=mk["id"], q=mk["q"], side=side, stake=round(stake, 2), price=round(cost, 3), p_side=round(q, 4),
            p_mkt_side=round(mk["p"] if side == "YES" else 1.0 - mk["p"], 4), edge=round(edge, 4),
            comment=pos.get("why"), family=pos.get("family", "generic"))


def close_position(state, mid, price, kind, outcome=None):
    pos = state["positions"].pop(mid)
    if kind == "settle":
        payout = pos["shares"] if outcome == pos["side"] else 0.0
        price = 1.0 if outcome == pos["side"] else 0.0
    else:
        price = max(0.0, price - SLIPPAGE - FEE)
        payout = pos["shares"] * price
    state["cash"] += payout
    pnl = payout - pos["cost"]
    state["closed"].append({"id": mid, "q": pos["q"], "side": pos["side"], "cost": round(pos["cost"], 2),
                            "pnl": round(pnl, 2), "kind": kind, "p_final": pos["p_final"], "edge": pos["edge"],
                            "opened": pos["opened"], "closed": now_utc().strftime("%Y-%m-%d"),
                            "ts": now_utc().timestamp(), "family": pos.get("family", "generic"), "entry": round(pos["entry_price"], 3),
                            "exit": round(price, 3), "srcs": pos.get("srcs"), "why": pos.get("why"), "audit": pos.get("audit"), "ver": pos.get("ver"), "tier": pos.get("tier"), "outcome": outcome,
                            "comment": None})
    sbr.quarantine_update(state, state["closed"][-1], PROFILE, now_utc().timestamp(), state.get("bankroll0", BANKROLL0))
    log_trade(kind, mid, pos["q"], pos["side"], pos["shares"], price, pnl=pnl)
    return pnl


def _sim_side(snap, p_yes):
    """Même règle que best_side, à partir de l'instantané (ask/bid; repli: prix ± 1 point si absents)."""
    ask, bid = snap.get("ask"), snap.get("bid")
    if ask is None or bid is None:
        ask, bid = min(0.99, snap["p_mkt"] + 0.01), max(0.01, snap["p_mkt"] - 0.01)
    c_yes, c_no = min(0.99, ask + SLIPPAGE + FEE), min(0.99, (1.0 - bid) + SLIPPAGE + FEE)
    e_yes, e_no = p_yes - c_yes, (1.0 - p_yes) - c_no
    if e_yes >= e_no:
        return "YES", c_yes, p_yes, e_yes
    return "NO", c_no, 1.0 - p_yes, e_no


def sim_record(state, snap, y):
    """Contrefactuel: pour chaque source brute et chaque seuil d'edge, que rapporte 1$ misé jusqu'au règlement?"""
    sim = state.setdefault("sim", {})
    ws = snap.get("wspec")
    for src in ("weather", "crypto", "equity", "ml", "gemini", "stat", "final") + tuple(k for k in snap if k.startswith("niche_")):
        p = snap.get(src)
        if p is None:
            continue
        side, cost, q, edge = _sim_side(snap, p)
        if q < MIN_SIDE_PROB or cost < 0.08 or cost >= 0.99:
            continue
        if src == "weather" and q < WEATHER_MIN_Q:
            continue
        win = (y == 1.0) == (side == "YES")
        ret = (1.0 / cost - 1.0) if win else -1.0
        keys = [src]
        if src == "weather" and ws and ws.get("lead") is not None:
            keys.append(f"weather_L{min(int(ws['lead']), 3)}")
            if ws.get("intraday"):
                keys.append("weather_intraday")            # météo du jour même AVEC observation METAR: le seul cas informé
        for thr in SIM_EDGES:
            if edge < thr:
                continue
            for k in keys:
                d = sim.setdefault(f"{k}|{thr}", {"n": 0, "w": 0, "pnl": 0.0, "sq": 0.0})
                d["n"] += 1
                d["w"] += int(win)
                d["pnl"] += ret
                d["sq"] += ret * ret
        if edge >= SIM_EDGES[0]:                      # labo de niches: cellules (source × côté/prix/edge/liquidité/spread/échéance/horizon)
            sbr.niche_record(state, keys, sbr.candidate_features(src, (side, cost, q, edge), snap, ws), ret, event=snap.get("ev"))


def sim_stats(d):
    """(n, taux de réussite, ROI par $ misé, t-stat) d'une cellule."""
    n = d["n"]
    mean = d["pnl"] / n
    var = max(0.0, d["sq"] / n - mean * mean) * n / (n - 1) if n > 1 else 0.0
    t = mean / math.sqrt(var / n) if var > 0 else None
    return n, d["w"] / n, mean, t


def sim_proven_threshold(state, key):
    """Plus petit seuil d'edge dont la cellule (key|seuil) est prouvée (n, ROI, t), sinon None."""
    for thr in SIM_EDGES:
        d = state.get("sim", {}).get(f"{key}|{thr}")
        if d and d["n"] >= SIM_MIN_N:
            n, wr, roi, t = sim_stats(d)
            if roi >= SIM_MIN_ROI and t is not None and t >= SIM_MIN_T:
                return thr
    return None


def evaluate_snapshot(state, mid, outcome):
    """Apprentissage: Brier de chaque source contre le prix du marché sur le PREMIER instantané du marché (observations indépendantes)."""
    snap = state["pending_eval"].pop(mid, None)
    if not snap:
        return
    y = 1.0 if outcome == "YES" else 0.0
    bm = (snap["p_mkt"] - y) ** 2
    for src in ("stat", "ml", "gemini", "groq", "openrouter", "weather", "crypto", "equity", "final",
                "weather_raw", "weather_ml", "crypto_raw", "crypto_ml", "equity_raw", "equity_ml") \
            + tuple(k for k in snap if k.startswith("niche_")):
        v = snap.get(src)
        if v is not None:
            lst = state["eval"].setdefault(src, [])
            rec = [round((v - y) ** 2, 6), round(bm, 6)]
            _ld = (snap.get("wspec") or {}).get("lead")
            if src == "weather" and _ld is not None:
                rec.append(int(_ld))                       # horizon: permet de mesurer le skill par lead
            lst.append(rec)
            state["eval"][src] = lst[-EVAL_KEEP:]
    sim_record(state, snap, y)
    ws = snap.get("wspec")
    if ws and ws.get("kind") == "niche":                  # unité de preuve = échéance résolue (marchés d'une même échéance corrélés)
        units = state.setdefault("niche_units", {}).setdefault(ws["niche"], [])
        if ws.get("unit") and ws["unit"] not in units:
            units.append(ws["unit"])
            state["niche_units"][ws["niche"]] = units[-200:]
    elif ws and ws.get("kind") in ("crypto", "equity"):    # unité de preuve = jour d'échéance (strikes d'un même jour corrélés)
        dk = ws["kind"] + "_days"
        days = state.setdefault(dk, [])
        if ws.get("date") and ws["date"] not in days:
            days.append(ws["date"])
            state[dk] = days[-200:]
    elif ws and outcome == "YES":          # la tranche gagnante donne la température observée (à +/- 1 degré)
        state["weather_events"] = state.get("weather_events", 0) + 1
        obs_c = wm.band_mid_c(ws)
        if obs_c is not None:
            cal = state.setdefault("weather_cal", {}).setdefault(ws["icao"], [])
            cal.append([round(obs_c - ws["mu_c"], 3), round(wm.prior_sigma_c(ws["lead"]), 3), int(ws["lead"])])
            state["weather_cal"][ws["icao"]] = cal[-60:]
    if ws:
        kind_ = ws.get("kind") or "weather"
        raw_, ml_ = snap.get(kind_ + "_raw"), snap.get(kind_ + "_ml")
        if raw_ is not None and ml_ is not None:       # comparaison live brut vs ML (même en mode ombre): sert de coupe-circuit
            lv = state.setdefault("fam_live", {}).setdefault(kind_, [])
            lv.append([round((raw_ - y) ** 2, 6), round((ml_ - y) ** 2, 6), round(bm, 6)])
            state["fam_live"][kind_] = lv[-200:]
        if FAM_ML_ENABLED and kind_ != "niche":
            row_ = fm.row_from_snapshot(kind_, mid, snap, y)
            if row_:
                fm.append_rows([row_], FAM_ML_FILE, dry=DRY_RUN)
    if snap.get("x"):
        append_train_rows([{"market_id": mid, "t_snap": snap["ts"], "t_end": now_utc().timestamp(), "y": int(y),
                            "src": "live", **snap["x"]}])


def settle_all(state):
    ids = set(state["positions"]) | set(state["pending_eval"]) | set(state["vetoes_open"])
    if not ids:
        return
    fresh = fetch_markets_by_ids(ids)
    n = 0
    for mid in list(ids):
        out = resolved_outcome(fresh.get(mid))
        if not out:
            continue
        if mid in state["positions"]:
            pnl = close_position(state, mid, 0.0, "settle", out)
            print(f"[SETTLE] {mid} -> {out} | P&L {pnl:+.2f}")
        v = state["vetoes_open"].pop(mid, None)
        if v:   # contrefactuel: que serait-il arrivé sans le veto de Gemini (par dollar misé)
            win = out == v["side"]
            state["veto_results"].append({"id": mid, "side": v["side"], "date": now_utc().strftime("%Y-%m-%d"),
                                          "pnl_per_dollar": round((1.0 / v["cost"] - 1.0) if win else -1.0, 4), "explore": bool(v.get("explore"))})
            state["veto_results"] = state["veto_results"][-300:]
        evaluate_snapshot(state, mid, out)
        n += 1
    cutoff = now_utc().timestamp() - 45 * 86400
    state["pending_eval"] = {k: v for k, v in state["pending_eval"].items() if v["ts"] > cutoff}
    old = (now_utc() - timedelta(days=60)).strftime("%Y-%m-%d")
    state["vetoes_open"] = {k: v for k, v in state["vetoes_open"].items() if v["date"] > old}
    print(f"[SETTLE] {n} marchés résolus ce cycle.")


# ==========================================
# 7. CYCLE
# ==========================================
def score_market(mk, models, now_ts):
    try:
        d = http_get(f"{CLOB}/prices-history",
                     {"market": mk["yes_token"], "startTs": int(now_ts - 8 * 86400), "endTs": int(now_ts), "fidelity": 60},
                     retries=1, timeout=6)
        hist = sorted((int(x["t"]), float(x["p"])) for x in (d or {}).get("history", []))
    except Exception:
        hist = []
    x = feature_vector(hist, now_ts, mk["days_left"], mk["p"])
    if x is None:
        # Repli minimal si CLOB/prices-history est bloqué/lent : utilise uniquement logit_p (suffisant pour Platt / Gemini)
        x = {"logit_p": logit(mk["p"]), "chg_1d": 0.0, "chg_7d": 0.0, "std_7d": 0.0, "log_days": math.log1p(max(mk["days_left"], 0.0))}
    out = {"x": x, "srcs": {"stat": None, "ml": None}}
    if models:
        out["srcs"]["stat"] = predict(models, "platt", x)
        out["srcs"]["ml"] = predict(models, models["ml_name"], x)
    return out


def apply_fam_ml(fits, mk, s):
    """ML de famille: apprend sur les résolutions (family_ml.py) et AGIT seulement s'il est validé (sinon: mode ombre).
    La probabilité de la famille devient la probabilité corrigée; la brute et la corrigée sont conservées pour mesure."""
    ws = s.get("wspec") or {}
    kind = ws.get("kind") or "weather"
    p_raw = s["srcs"].get(kind)
    r = (fits or {}).get(kind)
    if p_raw is None or not r or r.get("model") is None:
        return
    p_ml = fm.predict(r, kind, ws, p_raw, mk["p"])
    if p_ml is None:
        return
    active = bool(r.get("active"))
    s["srcs"][kind + "_raw"], s["srcs"][kind + "_ml"] = p_raw, p_ml
    s["srcs"][kind] = fm.act_prob(p_raw, p_ml, active)
    s["wspec"] = {**ws, "ml_active": active}


def audit_fail_closed(verdict):
    """Gemini est configuré mais l'audit n'a pas abouti (erreur, quota, plafond d'audits): on ne mise pas. Le veto de Gemini est
    la seule garantie contre une aberration (mauvaise lecture des règles, unité, station...): sans lui, pas de pari."""
    return bool(AUDIT_FAIL_CLOSED and _has_any_audit_llm() and verdict == "SKIP")


def score_crypto(spec, cache):
    key, dkey = "crypto:" + spec["asset"], "dvol:" + spec["asset"]
    if key not in cache:
        cache[key] = cm.fetch_candles(http_get, spec["asset"])
    if dkey not in cache:
        cache[dkey] = cm.fetch_dvol(http_get, spec["asset"])          # vol implicite Deribit (BTC/ETH), None sinon
    r = cm.crypto_prob(spec, cache[key], now_utc().timestamp(), iv_ann=cache[dkey])
    if r is None:
        return None
    return {"x": None, "srcs": {"crypto": r["p"]},
            "wspec": {**spec, "spot": r["spot"], "tau_h": r["tau_h"], "vol_ann": r["vol_ann"], "iv_ann": r.get("iv_ann")}}


def score_equity(spec, cache):
    key = "equity:" + spec["asset"]
    if key not in cache:
        cache[key] = em.fetch_quote(spec["asset"])
    r = em.equity_prob(spec, cache[key], now_utc().timestamp())
    if r is None:
        return None
    return {"x": None, "srcs": {"equity": r["p"]},
            "wspec": {**spec, "spot": r["spot"], "n_days": r["n_days"], "sigma_d": r["sigma_d"], "px_source": r["source"]}}


def score_niche(spec, cache):
    r = nm.niche_prob(spec, cache, http_get, now_utc().timestamp())
    if r is None:
        return None
    return {"x": None, "srcs": {"niche_" + spec["niche"]: r["p"]}, "wspec": {**spec, **r.get("detail", {})}}


def score_weather(mk, spec, state, fc_cache):
    if spec.get("kind") == "niche":
        return score_niche(spec, fc_cache)
    if spec.get("kind") == "crypto":
        return score_crypto(spec, fc_cache)
    if spec.get("kind") == "equity":
        return score_equity(spec, fc_cache)
    icao = spec["icao"]
    if icao not in fc_cache:
        fc_cache[icao] = wm.fetch_forecast(http_forecast, icao)
    fc = fc_cache[icao]
    lead_est = (datetime.fromisoformat(spec["date"]).date() - datetime.fromisoformat(fc["today"]).date()).days if fc and fc.get("today") else None
    cal = wm.calibration(state.get("weather_cal", {}).get(icao, []), lead=lead_est)
    r = wm.weather_prob(spec, fc, cal)
    if r is None:
        return None
    if METAR_ENABLED and r["lead"] == 0 and fc.get("utc_offset") is not None:
        # échéance aujourd'hui: le maximum déjà relevé à la station est connu (le prix du marché l'intègre)
        obs = mo.fetch_metar(http_get, icao, fc["utc_offset"], fc["today"])
        r_in = mo.weather_prob_intraday(spec, fc, obs, cal) if obs else None
        if r_in:
            r = r_in
    return {"x": None, "srcs": {"weather": r["p"]},
            "wspec": {**spec, "mu_c": r["mu_c"], "lead": r["lead"], "sigma_c": r["sigma_c"],
                      "intraday": bool(r.get("intraday")), "obs_max_c": r.get("obs_max_c")}}


def _scan_family(label, fetch, parse, min_liq, max_spread, wmks, wspec, dedupe=False):
    """Scan d'une famille de marchés spécialisée (météo/crypto/actions/niche): parsing déterministe puis filtres
    liquidité/spread. Remplit wmks/wspec en place et journalise les rejets ([<FAMILLE>-WHY])."""
    reasons = {"no_mk": 0, "no_spec": 0, "closed": 0, "liq": 0, "spread": 0}
    if dedupe:
        reasons["dup"] = 0
    n0 = len(wmks)
    try:
        for m in fetch():
            mk = parse_market(m)
            if not mk:
                reasons["no_mk"] += 1
                continue
            spec = parse(mk)
            if not spec:
                reasons["no_spec"] += 1
            elif dedupe and mk["id"] in wmks:
                reasons["dup"] += 1
            elif not mk["accepting"] or mk["closed"]:
                reasons["closed"] += 1
            elif mk["liq"] < min_liq:
                reasons["liq"] += 1
            elif mk["spread"] > max_spread:
                reasons["spread"] += 1
            else:
                wmks[mk["id"]], wspec[mk["id"]] = mk, spec
    except Exception as e:
        print(f"[{label}] Scan échoué ({e}): ignoré.")
    print(f"[{label}-WHY] Rejets sur {sum(reasons.values()) + len(wmks) - n0}: {reasons}", flush=True)


def run_cycle():
    state, today, now_ts = load_state(), now_utc().strftime("%Y-%m-%d"), now_utc().timestamp()
    settle_all(state)

    models = fit_models(load_train())
    fam_fits = fm.fit_all(FAM_ML_FILE, state) if FAM_ML_ENABLED else {}
    state["fam_ml"] = fm.summary(fam_fits) if fam_fits else {}
    for k_, r_ in state["fam_ml"].items():
        if r_["n"]:
            print(f"[MLFAM] {k_}: {r_['n']} lignes / {r_['n_dates']} dates | Brier hors échantillon: brut {r_['b_raw']}, "
                  f"ML {r_['b_ml']}, prix {r_['b_mkt']} | {'ACTIF' if r_['active'] else 'ombre'} ({r_['reason']})")
    if models:
        state["model_info"] = {"skill": {k: round(v, 4) for k, v in models["skill"].items()}, "ml": models["ml_name"],
                               "n_rows": models["n_rows"], "n_markets": models["n_markets"], "date": today}
        print(f"[ML] skill vs prix: {state['model_info']['skill']} (ML retenu: {models['ml_name']}, {models['n_markets']} marchés)")
    else:
        print("[ML] Pas assez de données d'entraînement (lance --bootstrap). Seul le prix du marché est utilisé: aucun pari.")
    weights = source_weights(state, models)
    print(f"[WEIGHTS] {weights} | Gemini mode: {GEMINI_MODE}")
    print(f"[CFG] GENERIC_ENABLED={GENERIC_ENABLED} | HIST_MAX={HIST_MAX} | GEMINI_PROBS={GEMINI_PROBS} | GEMINI_AUDIT={GEMINI_AUDIT} | GEMINI_HARM_SKILL={GEMINI_HARM_SKILL} | WEATHER_BLOCK_SKILL={WEATHER_BLOCK_SKILL}")

    raw = fetch_open_markets() if GENERIC_ENABLED else []
    cands = [mk for mk in (parse_market(m) for m in raw) if tradable(mk)]
    cands.sort(key=lambda m: -m["liq"])
    cands = cands[:HIST_MAX]
    held = fetch_markets_by_ids(state["positions"].keys()) if state["positions"] else {}
    pool = {mk["id"]: mk for mk in cands}
    pool.update(held)
    print(f"[SCAN] {len(raw)} marchés lus, {len(cands)} candidats retenus, {len(held)} positions suivies.")
    ac.record_cycle(state, raw=len(raw), cands=len(cands))

    # --- Familles spécialisées: tranches météo, crypto, actions, niches (voir _scan_family) ---
    wspec, wmks = {}, {}
    if WEATHER_ENABLED:
        _scan_family("WEATHER", lambda: wm.fetch_weather_raw(http_get, GAMMA, now_utc()),
                     lambda mk: wm.parse_weather_question(mk["q"], mk["desc"], now_utc()),
                     WEATHER_MIN_LIQ, WEATHER_MAX_SPREAD, wmks, wspec)
    n_weather = len(wmks)
    if CRYPTO_ENABLED:
        _scan_family("CRYPTO", lambda: cm.fetch_crypto_raw(http_get, GAMMA, now_utc()),
                     lambda mk: cm.parse_crypto_question(mk["q"], mk["desc"], mk["end_ts"], now_utc()),
                     CRYPTO_MIN_LIQ, CRYPTO_MAX_SPREAD, wmks, wspec)
    n_weather_crypto = len(wmks)
    if EQUITY_ENABLED:
        _scan_family("EQUITY", lambda: em.fetch_equity_raw(http_get, GAMMA, now_utc()),
                     lambda mk: em.parse_equity_question(mk["q"], mk["desc"], mk["end_ts"], now_utc()),
                     EQUITY_MIN_LIQ, EQUITY_MAX_SPREAD, wmks, wspec)
    n_before_niche = len(wmks)
    if NICHE_ENABLED:
        _scan_family("NICHE", lambda: nm.fetch_niche_raw(http_get, GAMMA, now_utc(), NICHE_LIST, min_liq=NICHE_MIN_LIQ),
                     lambda mk: nm.parse_niche_question(mk["q"], mk["desc"], mk["end_ts"], now_utc(), NICHE_LIST),
                     NICHE_MIN_LIQ, NICHE_MAX_SPREAD, wmks, wspec, dedupe=True)

    pool.update({k: v for k, v in wmks.items() if k not in held})
    w_weights = {**weather_weights(state), **crypto_weights(state), **equity_weights(state),
                 **(niche_weights(state) if NICHE_ENABLED else {})}
    print(f"[WEATHER] {n_weather} tranches éligibles | poids {w_weights['weather']:.0%} | "
          f"événements résolus: {state.get('weather_events', 0)}")
    if CRYPTO_ENABLED:
        print(f"[CRYPTO] {n_weather_crypto - n_weather} marchés éligibles | poids {w_weights['crypto']:.0%} | "
              f"jours résolus: {len(state.get('crypto_days', []))}")
    if EQUITY_ENABLED:
        print(f"[EQUITY] {n_before_niche - n_weather_crypto} marchés éligibles | poids {w_weights['equity']:.0%} | "
              f"jours résolus: {len(state.get('equity_days', []))}")

    if NICHE_ENABLED:
        for n_ in NICHE_LIST:
            print(f"[NICHE] {n_}: {sum(1 for s_ in wspec.values() if s_.get('niche') == n_ and s_.get('kind') == 'niche')} marchés | "
                  f"poids {w_weights.get('niche_' + n_, 0):.0%} | verdict {niche_verdict(state, n_)[0]}")

    print(f"[SCORE] Début scoring de {len(pool)} marchés...", flush=True)
    scored, fc_cache = {}, {}
    # 1. Pré-remplir wspec pour tous les marchés
    for mid, mk in pool.items():
        if mid not in wspec and WEATHER_ENABLED:
            spec = wm.parse_weather_question(mk["q"], mk["desc"], now_utc())
            if spec:
                wspec[mid] = spec
        if mid not in wspec and CRYPTO_ENABLED:
            spec = cm.parse_crypto_question(mk["q"], mk["desc"], mk["end_ts"], now_utc())
            if spec:
                wspec[mid] = spec
        if mid not in wspec and EQUITY_ENABLED:
            spec = em.parse_equity_question(mk["q"], mk["desc"], mk["end_ts"], now_utc())
            if spec:
                wspec[mid] = spec
        if mid not in wspec and NICHE_ENABLED:
            spec = nm.parse_niche_question(mk["q"], mk["desc"], mk["end_ts"], now_utc(), NICHE_LIST)
            if spec:
                wspec[mid] = spec

    # 2. Scorer la météo (très rapide, avec cache par station ICAO)
    for mid, mk in pool.items():
        if mid in wspec:
            s = score_weather(mk, wspec[mid], state, fc_cache)
            if s:
                apply_fam_ml(fam_fits, mk, s)
                scored[mid] = s
    print(f"[SCORE] Météo terminée ({len(scored)} scorés). Scoring générique en parallèle...", flush=True)

    # 3. Scorer les marchés génériques en parallèle (8 threads au lieu de 80 appels séquentiels)
    gen_items = [(mid, mk) for mid, mk in pool.items() if mid not in wspec]
    ex = ThreadPoolExecutor(max_workers=8)
    gen_err, gen_first_err = 0, None
    try:
        futs = {ex.submit(score_market, mk, models, now_ts): mid for mid, mk in gen_items}
        for fut in as_completed(futs, timeout=float(os.environ.get("SCORE_TIMEOUT", "90"))):
            mid = futs[fut]
            try:
                s = fut.result(timeout=1)
                if s:
                    scored[mid] = s
            except Exception as _e:
                gen_err += 1
                if gen_first_err is None:
                    gen_first_err = f"{type(_e).__name__}: {_e}"
    except TimeoutError:
        print("[SCORE] Timeout partiel sur le scoring générique, poursuite du cycle...", flush=True)
    finally:
        ex.shutdown(wait=False, cancel_futures=True)
    if gen_err:
        print(f"[SCORE] {gen_err} erreur(s) sur le scoring générique (ex: {gen_first_err})", flush=True)
    print(f"[SCORE] Total scorés : {len(scored)}/{len(pool)}", flush=True)
    ac.record_cycle(state, scored_total=len(scored), pool=len(pool), gen_items=len(gen_items),
                    gen_scored=sum(1 for _m in scored if _m not in wspec))

    # Gemini: les marchés où le quant voit un edge + quelques marchés tirés au hasard (sinon la mesure de Gemini est biaisée).
    # Les marchés météo en sont exclus: un modèle de prévision numérique est la bonne source, pas un LLM.
    g, ms_p, ds_p = {}, {}, {}
    if get_gemini() and GEMINI_PROBS and not gemini_harmful(state):
        def gap(mid):
            p0 = pool[mid]["p"]
            return max([abs(v - p0) for v in scored[mid]["srcs"].values() if v is not None] or [0.0])
        ids = sorted((i for i in scored if i not in held and i not in wspec), key=lambda i: -gap(i))
        pick = ids[:GEMINI_N]
        rest = [i for i in ids[GEMINI_N:]]
        rng = np.random.default_rng(int(now_ts) // 86400)
        if rest:
            pick += list(rng.choice(rest, size=min(GEMINI_EXPLORE, len(rest)), replace=False))
        _llm_mks = [pool[i] for i in pick] + [pool[i] for i in held if i in scored and i not in wspec]
        g = gemini_probs(state, _llm_mks, today)
        ms_p = llm_probs("groq", state, _llm_mks, today)
        ds_p = llm_probs("openrouter", state, _llm_mks, today)

    snaps, finals = [], {}
    for mid, s in scored.items():
        mk = pool[mid]
        wts = w_weights if mid in wspec else weights
        srcs = {**s["srcs"], "gemini": None if mid in wspec else g.get(mid), "groq": None if mid in wspec else ms_p.get(mid), "openrouter": None if mid in wspec else ds_p.get(mid)}
        p_final = blend(mk["p"], srcs, wts)
        finals[mid] = p_final
        snaps.append({"ts": now_ts, "id": mid, "q": mk["q"][:100], "p_mkt": round(mk["p"], 4),
                      **{k: (None if v is None else round(v, 4)) for k, v in srcs.items()},
                      "final": round(p_final, 4), "x": s["x"], "wspec": s.get("wspec")})
        if mid not in state["pending_eval"] and mid not in held:
            state["pending_eval"][mid] = {"ts": now_ts, "p_mkt": mk["p"], **srcs, "final": p_final, "x": s["x"],
                                          "wspec": s.get("wspec"), "ask": mk["ask"], "bid": mk["bid"],
                                          "liq": mk.get("liq"), "spread": mk.get("spread"), "dl": mk.get("days_left"), "ev": mk.get("event")}
    log_snapshots(snaps)

    # --- Sorties: on vend si la valeur estimée de la position est sous le prix de sortie moins une marge ---
    for mid in list(state["positions"]):
        pos, mk = state["positions"][mid], held.get(mid)
        if mk is None:
            continue
        pos["mark"] = mark_price(pos, mk)
        if pos.get("explore"):
            continue                       # livre d'exploration: tenu jusqu'au règlement
        if mid not in finals:
            print(f"[WARN] Pas d'estimation pour la position {mid} (historique insuffisant): mark mis à jour, sortie par le modèle impossible ce cycle.")
            continue
        p_side = finals[mid] if pos["side"] == "YES" else 1.0 - finals[mid]
        if p_side < pos["mark"] - EXIT_MARGIN:
            close_position(state, mid, pos["mark"], "exit")
            state["cooldown"][mid] = (now_utc() + timedelta(days=COOLDOWN_DAYS)).strftime("%Y-%m-%d")
            print(f"[EXIT] {mid} {mk['q'][:60]}")

    # --- Entrées (poids propres à chaque famille de marché; sans poids positif, aucun pari) ---
    equity = state["cash"] + sum(p["shares"] * mark_price(p, held.get(m)) for m, p in state["positions"].items())
    opened = 0
    niche_found = sbr.discover_niches(state)
    main_frac = sbr.main_pos_frac(state, PROFILE, MAX_POS_FRAC)   # 1% tant que le livre principal n'a pas prouvé un ROI >= 0
    entry_ids = {c["id"] for c in cands} | set(wmks)
    ranked = []
    gen_ok = generic_bets_allowed(state)
    print(f"[GATE] paris génériques {'autorisés' if gen_ok else 'bloqués (ml/gemini sans skill LIVE prouvé)'} | "
          f"météo: horizons {sorted(WEATHER_BET_LEADS)} | edge min {EDGE_MIN} | edge suspect > {EDGE_SUSPECT}", flush=True)
    for mid, mk in pool.items():
        if mid in state["positions"] or mid not in finals or mid not in entry_ids:
            continue
        kind_ = ((wspec[mid].get("kind") or "weather") if mid in wspec else "generic")
        if kind_ == "generic" and not gen_ok:
            continue
        if kind_ == "weather":
            ld_ = (scored[mid].get("wspec") or {}).get("lead")
            if ld_ is None or int(ld_) not in WEATHER_BET_LEADS:
                continue
            if WEATHER_REQUIRE_INTRADAY and int(ld_) == 0 and not (scored[mid].get("wspec") or {}).get("intraday"):
                continue                       # METAR indisponible: le "jour même" n'a alors aucun avantage d'information
        if state["cooldown"].get(mid, "0") > today:
            continue
        wts = w_weights if mid in wspec else weights
        if not any(v > 0 for v in wts.values()):
            continue
        if mid in wspec and weather_blocked(state, wspec[mid]):
            continue                       # skill météo live très négatif: on n'expose plus le livre principal (le labo continue)
        si = best_side(mk, finals[mid])
        _edge_min = EDGE_MIN * (YES_EDGE_MULT if si[0] == "YES" else 1.0)
        if si[3] < _edge_min or (mid in wspec and si[2] < WEATHER_MIN_Q):
            continue
        # Garde-fou de consensus: aucune source active ne doit contredire le côté choisi
        srcs = {**scored[mid]["srcs"], "gemini": None if mid in wspec else g.get(mid)}
        sign = 1 if si[0] == "YES" else -1
        if any(v is not None and wts.get(k, 0) > 0 and sign * (v - mk["p"]) <= 0 for k, v in srcs.items()):
            continue
        if si[3] > EDGE_SUSPECT:
            print(f"[SKIP-EDGE] {mk['q'][:60]} | edge {si[3]:+.3f} > {EDGE_SUSPECT}: probable erreur de parsing/modèle")
            continue
        ranked.append((si[3], mid, si))
    ranked_sorted = sorted(ranked, reverse=True)
    print(f"[RANKED] {len(ranked_sorted)} candidats passent EDGE_MIN ({EDGE_MIN}): " +
          ", ".join(f"{pool[m]['q'][:35]} ({s[0]} edge={s[3]:+.3f})" for _, m, s in ranked_sorted[:5]), flush=True)
    audits = 0
    for _, mid, si in ranked_sorted:

        if opened >= MAX_NEW_PER_CYCLE or len(state["positions"]) >= MAX_OPEN:
            break
        mk, is_w = pool[mid], mid in wspec

        # --- AJOUT 1 : Blocage dur des doublons sur le même événement ---
        if any(p.get("event") == mk["event"] for p in state["positions"].values()):
            print(f"[SKIP-CORR] {mk['q'][:60]} (événement {mk['event']} déjà en portefeuille)")
            continue
        is_niche = is_w and (scored[mid].get("wspec") or {}).get("kind") == "niche"
        stake = stake_for(state, mk, si, equity, pos_frac=min(NICHE_MAX_POS_FRAC, main_frac) if is_niche else main_frac)
        if stake <= 0:
            continue
        corr_ = sbr.correlation_error(mk["q"], mk["event"], stake, state["positions"].values(), equity, PROFILE, skip_event=True, end_ts=mk.get("end_ts"))
        if corr_:
            print(f"[SKIP-CORR] {mk['q'][:60]} ({corr_})")
            continue
        fam = fam_of(scored[mid].get("wspec")) if is_w else "generic"
        q_ok, q_cap, q_why = sbr.quarantine_gate(state, fam, PROFILE, now_utc().timestamp())
        if not q_ok:
            print(f"[SKIP-QUARANTINE] {mk['q'][:60]} | {q_why}")
            continue
        if q_cap:
            stake = min(stake, q_cap)
        _s_ok, _s_cap, _s_why = sbr.skill_gate(state, fam, PROFILE)
        if _s_cap and stake > _s_cap:
            print(f"[SKILL-GATE] {mk['q'][:60]} | {_s_why}")
            stake = min(stake, _s_cap)
        _w = scored[mid].get("wspec")
        tier, tier_why = sbr.evidence_tier(state, fam, _w, sbr.candidate_features(fam, si, mk, _w), niche_found)
        if tier < 0:
            print(f"[SKIP-NICHE] {mk['q'][:60]} | zone à éviter: {tier_why}")
            continue
        tier_cap = {0: max(MIN_BET, PROFILE.max_explore_stake), 1: max(MIN_BET, 0.005 * equity)}.get(tier)   # la mise suit la preuve
        if tier_cap is not None and stake > tier_cap:
            stake = round(tier_cap, 2)
        _st0 = stake
        stake = sbr.high_px_cap(si[1], stake, equity)      # prix > 0.75: gain max ~+15 %, perte max -100 % -> mise <= 0.5 % de l'equity
        if stake < _st0:
            print(f"[CAP-PRIX-ELEVE] {mk['q'][:60]} | prix {si[1]:.2f} > {sbr.HIGH_PX}: mise ${_st0:.2f} -> ${stake:.2f}")
        if stake < MIN_BET:
            continue
        wts = w_weights if is_w else weights
        srcs_m = {**scored[mid]["srcs"], "gemini": None if is_w else g.get(mid)}
        audit = {"verdict": "SKIP", "comment": ""}
        if audits < AUDIT_MAX_PER_CYCLE and _has_any_audit_llm():
            audits += 1
            _actx = audit_context(state, mk, si, stake, srcs_m, wts, scored[mid].get("wspec"))
            audit = multi_llm_veto_committee(state, _actx, today, max_voters=3)
            sbr.gemini_usage(state, "audit", audit["verdict"], today)
            time.sleep(0.5)
        elif _has_any_audit_llm():
            sbr.gemini_usage(state, "audit", "CAP", today)          # plafond d'audits par cycle atteint
        if audit["verdict"] == "REJECT":
            journal(state, "veto", id=mid, q=mk["q"], side=si[0], stake=stake, price=round(si[1], 3), edge=round(si[3], 4),
                    comment=audit["comment"], family=fam)
            state["vetoes_open"][mid] = {"side": si[0], "cost": si[1], "q": mk["q"][:100], "date": today}
            state["cooldown"][mid] = (now_utc() + timedelta(days=1)).strftime("%Y-%m-%d")
            print(f"[VETO] {mk['q'][:60]} | {audit['comment']}")
            continue

        # --- AJOUT 2 : Sécurité Fail-Safe si Gemini est indisponible (SKIP) ---
        if audit["verdict"] == "SKIP":
            if audit_fail_closed(audit["verdict"]):
                print(f"[SKIP-NOAUDIT] {mk['q'][:60]} | audit Gemini indisponible: pas de pari sans audit (fail-closed)")
                continue
            if si[3] < 0.10:  # Si l'edge est < 10%, on n'ouvre pas à l'aveugle sans audit
                print(f"[SKIP-NOAUDIT] {mk['q'][:60]} | edge {si[3]:+.3f} < 0.10 sans audit Gemini")
                continue
            stake = round(stake * 0.5, 2)  # Sinon on divise la mise par 2 par prudence
            if stake < MIN_BET:
                continue
            audit["comment"] = "(audit Gemini indisponible - mise réduite 50%)"

        open_position(state, mk, si, stake, finals[mid], extra={
            "why": audit["comment"] or "(audit Gemini indisponible)", "family": fam, "audit": audit["verdict"], "tier": tier,
            "srcs": {k: round(v, 4) for k, v in srcs_m.items() if v is not None}})
        opened += 1
        print(f"[OPEN] {si[0]} {mk['q'][:60]} | mise ${stake:.2f} @ {si[1]:.3f} | edge {si[3]:+.3f} | {audit['verdict']}")
    n_x = explore_cycle(state, pool, scored, wspec, g, entry_ids, today, equity) if EXPLORE_ENABLED else 0
    print(f"[CYCLE] {opened} nouveaux paris (principal) + {n_x} (exploration).")
    ac.record_cycle(state, opened=opened, explored=n_x,
                    flags={k: (sorted(v) if isinstance(v, (set, frozenset)) else v) for k, v in ((k, globals().get(k)) for k in ac.FLAG_NAMES)})

    equity = state["cash"] + sum(p["shares"] * mark_price(p, held.get(m)) for m, p in state["positions"].items())
    state["equity_log"].append({"date": today, "equity": round(equity, 2), "cash": round(state["cash"], 2),
                                "open": len(state["positions"])})
    fill_postmortems(state)
    log_skill(state, equity, weights, w_weights, today)
    report = build_report(state, equity, weights)
    print(report)
    if not DRY_RUN:
        os.makedirs("data", exist_ok=True)
        with open(REPORT_FILE, "w") as f:
            f.write(report)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
                f.write(report)
    maybe_send_daily_email(state, equity, weights, w_weights, today, now_ts)
    save_state(state)


def explore_cycle(state, pool, scored, wspec, g, entry_ids, today, equity):
    """Petits paris papier sur les sources brutes (météo; ML/Gemini en générique), hors blend et hors audit Gemini.
    Le seuil d'edge vient du laboratoire SIM quand la cellule est prouvée (mise doublée), sinon EXPLORE_EDGE_MIN.
    Tenus jusqu'au règlement (pas de sortie par le modèle). Un seul pari par événement."""
    if EXPLORE_BREAKER:
        br_ = sbr.explore_breaker(state, PROFILE, now_utc().timestamp(), state.get("bankroll0", BANKROLL0))
        if br_["tripped"]:
            print(f"[EXPLORE-BREAKER] exploration en pause: P&L {br_['pnl']:+.2f}$ sur {PROFILE.explore_breaker_days} j (limite -{br_['limit']:.2f}$). Le labo contrefactuel continue.")
            return 0
    open_x = [p for p in state["positions"].values() if p.get("explore")]
    for _l in fg.summary(state["closed"]):
        print(f"[FAMILLES] {_l}")
    exp_x = sum(p["cost"] for p in open_x)
    cands = []
    for mid, mk in pool.items():
        if mid in state["positions"] or mid not in scored or mid not in entry_ids:
            continue
        if state["cooldown"].get(mid, "0") > today:
            continue
        s_ = scored[mid]
        if mid in wspec:
            kind = (wspec[mid].get("kind") or "weather")
            lead = (s_.get("wspec") or {}).get("lead")
            src_ = ("niche_" + wspec[mid]["niche"]) if kind == "niche" else kind
            if kind == "weather":
                if lead is None or int(lead) not in WEATHER_BET_LEADS:
                    continue
                if WEATHER_REQUIRE_INTRADAY and int(lead) == 0 and not (s_.get("wspec") or {}).get("intraday"):
                    continue                              # METAR indisponible: pas d'information supplémentaire sur le jour même
                keys_ = (["weather_intraday"] if (s_.get("wspec") or {}).get("intraday") else []) + [f"weather_L{min(int(lead), 3)}", "weather"]
            else:
                keys_ = [src_]
            options = [(src_, s_["srcs"].get(src_), keys_)]
            min_q = WEATHER_MIN_Q if kind == "weather" else EXPLORE_MIN_Q
        else:
            options = [("ml", s_["srcs"].get("ml"), ["ml"]), ("gemini", g.get(mid), ["gemini"])]
            min_q = EXPLORE_MIN_Q
        best = None
        for src, p, keys in options:
            if p is None:
                continue
            si = best_side(mk, p)
            proven = next((t for t in (sim_proven_threshold(state, k) for k in keys) if t is not None), None)
            thr = (proven if proven is not None else EXPLORE_EDGE_MIN) * (YES_EDGE_MULT if si[0] == "YES" else 1.0)
            wsig = sbr.is_weather_signal(keys, si[3], PROFILE)   # poche signal: météo L0/intraday à fort edge, mise <= 2 $
            edge_cap = PROFILE.weather_signal_max_edge if wsig else EXPLORE_EDGE_MAX
            if thr <= si[3] <= edge_cap and si[2] >= max(min_q, EXPLORE_MIN_Q) and si[1] >= EXPLORE_MIN_COST:
                if best is None or si[3] > best[3][3]:
                    best = (si[3], src, p, si, proven is not None, wsig)
        if best:
            cands.append((best[0], mid, best[1], best[2], best[3], best[4], best[5]))
    opened = 0
    x_audits = 0
    niche_found = sbr.discover_niches(state)      # niches confirmées d'abord, puis edge décroissant
    for edge, mid, src, p, si, proven, wsig in sorted(
            cands, reverse=True,
            key=lambda c: sbr.explore_rank(state, c, pool, scored, niche_found)):
        if opened >= EXPLORE_MAX_NEW or len(open_x) + opened >= EXPLORE_MAX_OPEN:
            break
        mk = pool[mid]
        if any(q.get("event") == mk["event"] for q in state["positions"].values()):
            continue
        _w = scored[mid].get("wspec")
        if src == "weather" and weather_blocked(state, _w):
            continue
        anti = sbr.in_anti_niche(state, src, _w, sbr.candidate_features(src, si, mk, _w), niche_found) if EXPLORE_ANTI_NICHE else None
        if anti:
            print(f"[SKIP-NICHE] {mk['q'][:60]} | zone à éviter: {anti}")
            continue
        q_ok, q_cap, _ = sbr.quarantine_gate(state, f"explore_{src}", PROFILE, now_utc().timestamp()) if EXPLORE_QUARANTINE else (True, None, "")
        if not q_ok:
            continue
        q_cap = sbr.merge_caps(q_cap, sbr.skill_gate(state, f"explore_{src}", PROFILE)[1])      # skill live négatif => mise plafonnée
        g_dec, g_mult, g_info = fg.decide(state["closed"], f"explore_{src}") if EXPLORE_BANDIT else ("keep", 1.0, "")
        if g_dec == "cut":
            print(f"[SKIP-FAMILLE] explore_{src} coupée: {g_info}")
            continue
        stake = sbr.explore_stake(PROFILE, equity, EXPLORE_MIN_BET, EXPLORE_FRAC, proven, wsig)
        stake = sbr.high_px_cap(si[1], stake, equity)
        stake = min(stake, q_cap) if q_cap else stake
        if g_mult > 1.0:
            stake = min(stake * g_mult, max(stake, PROFILE.max_explore_stake))
            print(f"[BOOST-FAMILLE] explore_{src} x{g_mult}: {g_info}")
        stake = round(min(stake, state["cash"], 0.02 * mk["liq"]), 2)
        if stake < EXPLORE_MIN_BET or exp_x + stake > EXPLORE_MAX_FRAC * equity:
            continue
        if sbr.correlation_error(mk["q"], mk["event"], stake, state["positions"].values(), equity, PROFILE, skip_event=True, end_ts=mk.get("end_ts")):
            continue
        _x_audit_v = "NONE"
        if EXPLORE_AUDIT and src in EXPLORE_AUDIT_SRCS and x_audits < EXPLORE_AUDIT_MAX and _has_any_audit_llm():
            x_audits += 1
            _au = multi_llm_veto_committee(state, audit_context(state, mk, si, stake, {src: p}, {}, scored[mid].get("wspec")), today, max_voters=3)
            _x_audit_v = _au["verdict"]
            sbr.gemini_usage(state, "audit", _au["verdict"], today)
            if _au["verdict"] == "REJECT":
                state["vetoes_open"][mid] = {"side": si[0], "cost": si[1], "q": mk["q"][:100], "date": today, "explore": True}   # suivi contrefactuel: le veto est-il utile ?
                print(f"[VETO-EXPLORE] {mk['q'][:60]} | {_au['comment']}")
                continue
            if _au["verdict"] == "SKIP":
                if audit_fail_closed(_au["verdict"]):
                    print(f"[SKIP-NOAUDIT-EXPLORE] {mk['q'][:60]} | audit comité indisponible (fail-closed)")
                    continue
                stake = round(stake * 0.5, 2)
                if stake < EXPLORE_MIN_BET:
                    continue
        open_position(state, mk, si, stake, p, extra={
            "family": f"explore_{src}", "explore": True, "audit": _x_audit_v,
            "why": f"exploration {src} edge {si[3]:+.3f}" + (" (cellule SIM prouvée, mise x2)" if proven else ""),
            "srcs": {src: round(p, 4)}})
        exp_x += stake
        opened += 1
        print(f"[EXPLORE] {si[0]} {mk['q'][:60]} | {src} | mise ${stake:.2f} @ {si[1]:.3f} | edge {si[3]:+.3f}")
    return opened


def fill_postmortems(state, max_n=10):
    """Commentaire Gemini sur chaque pari clos récemment (réussite = chance ou compétence? erreur de modèle?)."""
    cutoff, n = now_utc().timestamp() - 3 * 86400, 0
    for c in state["closed"][-40:]:
        if c.get("comment") is None and c.get("ts", 0) > cutoff and n < max_n and get_gemini():
            c["comment"] = gemini_postmortem(c)
            sbr.gemini_usage(state, "postmortem", "OK" if c["comment"] else "EMPTY")
            n += 1
            time.sleep(0.5)


def log_skill(state, equity, weights, w_weights, today):
    srcs = ("stat", "ml", "weather", "crypto", "equity", "gemini", "groq", "openrouter", "final") + tuple(sorted(
        {"niche_" + n for n in NICHE_LIST} | {k for k in state.get("eval", {}) if k.startswith("niche_")}))
    sk = {k: live_skill(state, k) for k in srcs}
    state["skill_log"][today] = {
        "equity": round(equity, 2), "skill": {k: (None if v[0] is None else round(v[0], 4)) for k, v in sk.items()},
        "n": {k: v[1] for k, v in sk.items()}, "w": {**{k: round(v, 3) for k, v in weights.items()},
                                                      **{k: round(v, 3) for k, v in w_weights.items()}}}
    for d in sorted(state["skill_log"])[:-400]:
        state["skill_log"].pop(d)


def maybe_send_daily_email(state, equity, weights, w_weights, today, now_ts):
    """Un seul email par jour (le cycle tourne 4 fois par jour): à partir de EMAIL_HOUR_UTC, ou si FORCE_EMAIL=1."""
    if not (FORCE_EMAIL or (now_utc().hour >= EMAIL_HOUR_UTC and state.get("last_email_date") != today)):
        return None
    b0 = state.get("bankroll0", BANKROLL0)
    st = dr.stats(state["closed"])
    brief = gemini_brief({
        "capital": round(equity, 2), "depart": b0, "paris_clos": st["n"], "taux_reussite": st["win_rate"],
        "prix_moyen_paye": st["avg_entry"], "pnl_realise": round(st["pnl"], 2), "roi_sur_mises": st["roi"],
        "skill_live_vs_prix": {k: dr.skill(state, k)[0] for k in ("stat", "ml", "weather", "gemini", "groq", "openrouter", "final")},
        "observations": {k: dr.skill(state, k)[1] for k in ("stat", "ml", "weather", "gemini", "groq", "openrouter", "final")},
        "poids_generique": weights, "poids_meteo": w_weights["weather"], "evenements_meteo": state.get("weather_events", 0),
        "vetos_resolus": len(state.get("veto_results", []))})
    png = dr.make_chart(state, b0)
    subject, plain, html_body = dr.build_email(state, equity, weights, w_weights, today, brief,
                                               state.get("last_email_ts", 0.0), b0, has_chart=png is not None)
    if DRY_RUN:
        print(f"[DRY-RUN] Email non envoyé: {subject}")
        return subject, html_body
    os.makedirs("data", exist_ok=True)
    with open("data/daily_email.html", "w", encoding="utf-8") as f:
        f.write(html_body)
    if png:
        with open("data/evolution.png", "wb") as f:
            f.write(png)
    if dr.send_email_html(subject, plain, html_body, png) is not False:
        state["last_email_ts"], state["last_email_date"] = now_utc().timestamp(), today   # après la création des journaux du cycle
        save_state(state)
    return subject, html_body


# ==========================================
# 8. RAPPORT
# ==========================================
def _report_books_and_lab(state):
    out = [""]
    closed = state["closed"]
    for label, sel in (("principal", lambda c: not str(c.get("family", "")).startswith("explore")),
                       ("exploration", lambda c: str(c.get("family", "")).startswith("explore"))):
        cs = [c for c in closed if sel(c)]
        if cs:
            st_ = sum(c["cost"] for c in cs) or 1.0
            out.append(f"**Livre {label}:** {len(cs)} clos | réussite {sum(c['pnl'] > 0 for c in cs) / len(cs):.0%} | "
                       f"P&L ${sum(c['pnl'] for c in cs):+.2f} | ROI {sum(c['pnl'] for c in cs) / st_:+.1%}")
        else:
            out.append(f"**Livre {label}:** 0 clos")
    op_x = [p for p in state["positions"].values() if p.get("explore")]
    out.append(f"Exploration ouverte: {len(op_x)} paris, ${sum(p['cost'] for p in op_x):,.2f} exposés")
    bk = [("<0.05", 0.0, 0.05), ("0.05-0.10", 0.05, 0.10), (">=0.10", 0.10, 9.0)]
    parts = []
    for name, lo, hi in bk:
        cs = [c for c in closed if lo <= (c.get("edge") or 0) < hi]
        if cs:
            parts.append(f"{name}: n={len(cs)}, ROI {sum(c['pnl'] for c in cs) / (sum(c['cost'] for c in cs) or 1):+.1%}")
    if parts:
        out.append("**ROI réalisé par edge d'entrée:** " + " | ".join(parts))
    sim = state.get("sim", {})
    if sim:
        out += ["", "**Laboratoire contrefactuel** (1$ par marché résolu, premier instantané, jusqu'au règlement; "
                "✔ VALIDÉ = n≥%d, ROI≥%.0f%%, t≥%.1f; ⚡ SIGNAL = ROI≥15%%, n≥5, edge≥0.12)" % (SIM_MIN_N, SIM_MIN_ROI * 100, SIM_MIN_T),
                "", "| Source | Edge ≥ | n | Réussite | ROI | t | |", "|---|---|---|---|---|---|---|"]
        for key in sorted(sim):
            name, thr = key.rsplit("|", 1)
            n, wr, roi, t = sim_stats(sim[key])
            ok = n >= SIM_MIN_N and roi >= SIM_MIN_ROI and t is not None and t >= SIM_MIN_T
            out.append(f"| {name} | {thr} | {n} | {wr:.0%} | {roi:+.1%} | {'n/a' if t is None else format(t, '.1f')} | {sbr.sim_badge(name, thr, n, roi, t, ok, SIM_MIN_N, SIM_MIN_T)} |")
    out += sbr.quarantine_report(state, now_utc().timestamp())
    out += sbr.niche_report(state)
    return out


def build_report(state, equity, weights):
    b0 = state.get("bankroll0", BANKROLL0)
    closed = state["closed"]
    wins = [c for c in closed if c["pnl"] > 0]
    staked = sum(c["cost"] for c in closed) or 1.0
    lines = [f"## Polymarket paper — {now_utc():%Y-%m-%d %H:%M} UTC", "",
             f"Equity ${equity:,.2f} (départ ${b0:,.0f}, {equity / b0 - 1:+.1%}) | cash ${state['cash']:,.2f} | "
             f"{len(state['positions'])} paris ouverts | exposition ${exposure(state):,.2f}",
             f"Paris clos: {len(closed)} | taux de réussite {len(wins) / len(closed):.0%} | ROI sur mises {sum(c['pnl'] for c in closed) / staked:+.1%}"
             if closed else "Paris clos: 0",
             "", "**Poids appris:** " + ", ".join(f"{k} {v:.0%}" for k, v in weights.items()) + f" (le prix garde {1 - sum(weights.values()):.0%})"]
    mi = state.get("model_info") or {}
    if mi:
        lines.append(f"**Skill backtest vs prix (Brier):** {mi['skill']} sur {mi['n_markets']} marchés")
    ev = []
    for src in ("stat", "ml", "gemini", "groq", "openrouter", "weather", "crypto", "equity", "final",
                "weather_raw", "weather_ml", "crypto_raw", "crypto_ml", "equity_raw", "equity_ml") \
            + tuple(sorted(k for k in state.get("eval", {}) if k.startswith("niche_"))):
        sk, n = live_skill(state, src)
        ev.append(f"{src}: " + (f"{sk:+.1%} (n={n})" if sk is not None else f"n={n}, trop tôt"))
    lines.append("**Skill LIVE vs prix (résolutions réelles):** " + " | ".join(ev))
    cal = state.get("weather_cal", {})
    lines.append(f"**Météo:** poids {weather_weights(state)['weather']:.0%} | {state.get('weather_events', 0)} événements résolus "
                 f"(preuve requise: {LIVE_MIN_N})" + (" | biais °C / échelle sigma: " + ", ".join(
                     f"{c} {b:+.1f}/x{k:.2f}" for c, (b, k) in ((c, wm.calibration(v)) for c, v in cal.items())) if cal else ""))
    _pl = []
    for _ld in (0, 1, 2, 3):
        _sk, _n = weather_lead_skill(state, _ld)
        if _n:
            _pl.append(f"lead {_ld}: " + (f"{_sk:+.1%} (n={_n})" if _sk is not None else f"n={_n}, trop tôt"))
    lines.append("**Météo skill par horizon:** " + (" | ".join(_pl) if _pl else "n/a (collecte en cours)") +
                 f" | mise autorisée aux horizons {sorted(WEATHER_BET_LEADS)}")
    lines.append(f"**Paris génériques:** {'autorisés' if generic_bets_allowed(state) else 'bloqués (ml/gemini sans skill LIVE prouvé)'}")
    if FAM_ML_ENABLED and state.get("fam_ml"):
        parts = [f"{k}: {'ACTIF' if v['active'] else 'ombre'} ({v['n']} marchés, {v['n_dates']} dates)"
                 for k, v in state["fam_ml"].items() if v["n"]]
        if parts:
            lines.append("**ML familles (apprend puis agit si validé hors échantillon):** " + " | ".join(parts))
    if CRYPTO_ENABLED or state.get("crypto_days"):
        lines.append(f"**Crypto:** poids {crypto_weights(state)['crypto']:.0%} | {len(state.get('crypto_days', []))} jours d'échéance résolus "
                     f"(preuve requise: {LIVE_MIN_N})")
    if EQUITY_ENABLED or state.get("equity_days"):
        lines.append(f"**Actions/indices:** poids {equity_weights(state)['equity']:.0%} | {len(state.get('equity_days', []))} jours d'échéance résolus "
                     f"(preuve requise: {LIVE_MIN_N})")
    if NICHE_ENABLED or state.get("niche_units"):
        for n_ in sorted(set(NICHE_LIST) | set(state.get("niche_units", {}))):
            lab, sk_, u_, t_ = niche_verdict(state, n_)
            lines.append(f"**Niche {n_}:** {lab} | skill LIVE {('n/a' if sk_ is None else format(sk_, '+.1%'))} | "
                         f"t={'n/a' if t_ is None else format(t_, '.2f')} | {u_} échéances résolues | "
                         f"poids {niche_weights(state).get('niche_' + n_, 0):.0%}" if n_ in NICHE_LIST else
                         f"**Niche {n_}:** inactive | {lab} | {u_} échéances résolues")
    lines += _report_books_and_lab(state)
    if state["positions"]:
        lines += ["", "| Pari | Côté | Mise | Entrée | Valeur | Fin | Commentaire Gemini |",
                  "|---|---|---|---|---|---|---|"]
        for p in sorted(state["positions"].values(), key=lambda x: -x["cost"])[:15]:
            end = datetime.fromtimestamp(p["end_ts"], timezone.utc).strftime("%m-%d") if p["end_ts"] else "?"
            q_clean = p["q"].replace("|", "/")
            why_clean = (p.get("why") or "-").replace("|", "/")
            lines.append(f"| {q_clean} | {p['side']} | ${p['cost']:.2f} | {p['entry_price']:.2f} | "
                         f"${p['shares'] * p.get('mark', p['entry_price']):.2f} | {end} | {why_clean} |")
    return "\n".join(lines) + "\n" + ac.build(state, PROFILE.name, {k: globals().get(k) for k in ac.FLAG_NAMES})

# ==========================================
# 9. BOOTSTRAP: jeu d'entraînement depuis des marchés déjà résolus
# ==========================================
_BOOT_ERR_LOGGED = False

def _process_boot_market(m, done):
    """Traite un seul marché."""
    global _BOOT_ERR_LOGGED
    mk = parse_market(m)
    out = resolved_outcome(mk)
    if not mk or not out or mk["id"] in done:
        return []
    t_end = mk["closed_ts"] or mk["end_ts"]
    if not t_end:
        return []
    try:
        # Appel standard (13 jours = 1 seule requête HTTP avec fidelity=60 par défaut)
        d = http_get(f"{CLOB}/prices-history",
                     {"market": mk["yes_token"], "startTs": int(t_end - 13 * 86400), "endTs": int(t_end), "fidelity": 60},
                     retries=1, timeout=6)
        hist = sorted((int(x["t"]), float(x["p"])) for x in (d or {}).get("history", []))
    except Exception as e:
        if not _BOOT_ERR_LOGGED:
            _BOOT_ERR_LOGGED = True
            print(f"[BOOT-ERR] Appel CLOB échoué: {e}", flush=True)
        return []

    out_rows = []
    for hd in (2, 5, 10):
        snap = t_end - hd * 86400
        h = [(t, p) for t, p in hist if t <= snap]
        if len(h) < 8:
            continue
        last_t, last_p = h[-1]
        if not (PRICE_MIN <= last_p <= PRICE_MAX):
            continue
        x = feature_vector(hist, snap, float(hd), last_p)
        if x:
            out_rows.append({"market_id": mk["id"], "t_snap": snap, "t_end": t_end,
                             "y": int(out == "YES"), "src": "boot", **x})
    return out_rows

def bootstrap(n_markets=BOOT_MARKETS, months=BOOT_MONTHS, max_sec=300, workers=3):
    """Construction rapide de data/train.csv sans déclencher le rate-limit CLOB."""
    print("[BOOT] Démarrage récupération Gamma (45 derniers jours)...", flush=True)
    done = set(pd.read_csv(TRAIN_FILE)["market_id"].astype(str)) if os.path.exists(TRAIN_FILE) else set()
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    t0 = now_utc()
    t_start = time.time()
    rows, seen, off, n_ok = [], 0, 0, 0

    pool = ThreadPoolExecutor(max_workers=workers)
    try:
        while n_ok < n_markets and (time.time() - t_start) < max_sec:
            params = {
                "closed": "true",
                "limit": 40,
                "offset": off,
                "volume_num_min": BOOT_MIN_VOL,
                "end_date_min": (t0 - timedelta(days=45)).strftime(fmt),
                "end_date_max": t0.strftime(fmt),
            }
            try:
                batch = http_get(f"{GAMMA}/markets", params, retries=1, timeout=8)
            except Exception as e:
                print(f"[BOOT] Erreur Gamma offset={off}: {e}", flush=True)
                break
            if not batch:
                break
            off += 40
            seen += len(batch)

            futures = [pool.submit(_process_boot_market, m, done) for m in batch]
            try:
                for fut in as_completed(futures, timeout=30):
                    if n_ok >= n_markets or (time.time() - t_start) >= max_sec:
                        break
                    try:
                        res = fut.result(timeout=1)
                        if res:
                            rows.extend(res)
                            n_ok += 1
                            done.add(next(iter(res))["market_id"])
                    except Exception:
                        pass
            except TimeoutError:
                print(f"[BOOT] Timeout partiel sur le batch offset={off}, passage au suivant...", flush=True)

            if len(rows) >= 45:
                append_train_rows(rows)
                rows = []

            print(f"[BOOT] {seen} marchés vus, {n_ok} utilisables ({time.time() - t_start:.0f}s)", flush=True)
            if len(batch) < 40:
                break
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    append_train_rows(rows)
    print(f"[BOOT] Terminé en {time.time() - t_start:.1f}s ({n_ok} marchés ajoutés à {TRAIN_FILE})", flush=True)

# ==========================================
# 10. SELFTEST (sans réseau)
# ==========================================
def selftest():
    global DRY_RUN, GEMINI_MODE, _gc, _ACTIVE_MODEL
    DRY_RUN = True
    GEMINI_MODE = "off"
    _gc = None
    _ACTIVE_MODEL = None
    
    # parsing Gamma (champs double-encodés)
    raw = {"id": 7, "question": "Q?", "outcomes": '["Yes","No"]', "outcomePrices": '["0.40","0.60"]', "clobTokenIds": '["a","b"]',
           "bestBid": 0.39, "bestAsk": 0.41, "endDate": "2099-01-01T00:00:00Z", "liquidityNum": 9000, "volumeNum": 50000,
           "events": [{"id": 12}]}
    mk = parse_market(raw)
    assert mk["id"] == "7" and mk["event"] == "12" and abs(mk["spread"] - 0.02) < 1e-9 and mk["yes_token"] == "a"
    assert parse_market({**raw, "outcomes": '["Lakers","Celtics"]'}) is None
    assert resolved_outcome({**mk, "closed": True, "prices": [1.0, 0.0]}) == "YES"
    assert resolved_outcome({**mk, "closed": True, "prices": [0.5, 0.5]}) is None
    assert resolved_outcome(mk) is None
    assert parse_ts("2025-01-01 12:00:00+00") == parse_ts("2025-01-01T12:00:00Z")

    # edge, côté et Kelly
    side, cost, q, edge = best_side({"bid": 0.39, "ask": 0.41}, 0.55)
    assert side == "YES" and abs(cost - 0.415) < 1e-9 and abs(edge - 0.135) < 1e-9
    side, cost, q, edge = best_side({"bid": 0.39, "ask": 0.41}, 0.20)
    assert side == "NO" and abs(cost - (0.61 + SLIPPAGE)) < 1e-9 and abs(edge - (0.80 - 0.615)) < 1e-9
    assert abs(kelly_fraction(0.6, 0.5) - 0.2) < 1e-9 and kelly_fraction(0.4, 0.5) == 0.0

    # blend: sans poids -> prix; poids total plafonné; Gemini ignoré hors mode blend
    assert abs(blend(0.4, {"stat": 0.7}, {"stat": 0.0}) - 0.4) < 1e-9
    assert 0.4 < blend(0.4, {"stat": 0.7}, {"stat": 0.35}) < 0.7
    st = {"eval": {"gemini": [[0.0, 0.25]] * 40}}
    assert source_weights(st, None)["gemini"] == 0.0

    # sizing et plafonds
    s = {"cash": 1000.0, "positions": {}}
    big = {"event": "E", "liq": 1_000_000}
    assert stake_for(s, big, ("YES", 0.50, 0.70, 0.20), 1000.0) == MAX_POS_FRAC * 1000.0
    s["positions"] = {"x": {"cost": 48.0, "event": "E"}}
    assert stake_for(s, big, ("YES", 0.40, 0.70, 0.30), 1000.0) == 0.0     # plafond événement (50) quasi atteint
    assert stake_for({"cash": 3.0, "positions": {}}, big, ("YES", 0.40, 0.70, 0.30), 1000.0) == 0.0   # cash < mise minimale

    # règlement papier: gain, perte, sortie anticipée
    s = {"cash": 0.0, "positions": {}, "closed": []}
    open_position(s, {**mk, "id": "1"}, ("YES", 0.40, 0.6, 0.2), 20.0, 0.6)
    assert abs(s["positions"]["1"]["shares"] - 50.0) < 1e-9
    assert abs(close_position(s, "1", 0, "settle", "YES") - 30.0) < 1e-9 and abs(s["cash"] - 30.0) < 1e-9
    open_position(s, {**mk, "id": "2"}, ("NO", 0.60, 0.7, 0.1), 30.0, 0.3)
    assert abs(close_position(s, "2", 0, "settle", "YES") + 30.0) < 1e-9
    open_position(s, {**mk, "id": "3"}, ("YES", 0.50, 0.7, 0.2), 10.0, 0.7)
    assert abs(close_position(s, "3", 0.60, "exit") - (20 * (0.60 - SLIPPAGE) - 10.0)) < 1e-9

    # features
    now = 1_700_000_000
    hist = [(now - 3600 * k, 0.5 + 0.001 * (100 - k)) for k in range(200, -1, -1)]
    x = feature_vector(hist, now, 10.0, 0.6)
    assert x and set(x) == set(FEATURES) and abs(x["logit_p"] - logit(0.6)) < 1e-9
    assert feature_vector(hist[:5], now, 10.0) is None

    # ML: avec un vrai signal, le skill est positif; sans signal (y ~ prix), la porte reste fermée
    rng = np.random.default_rng(0)
    n = 4000
    lp = rng.normal(0, 1.2, n)
    feat = pd.DataFrame({"logit_p": lp, "chg_1d": rng.normal(0, .03, n), "chg_7d": rng.normal(0, .08, n),
                         "std_7d": rng.uniform(0, .1, n), "log_days": rng.uniform(1, 3.5, n)})
    base = pd.DataFrame({"market_id": [str(i) for i in range(n)], "t_end": np.arange(n)})
    p_true = 1 / (1 + np.exp(-(1.35 * lp + 6 * feat["chg_7d"].values)))        # biais favori/outsider + momentum
    sig = pd.concat([base, feat], axis=1)
    sig["y"] = (rng.random(n) < p_true).astype(int)
    m_sig = fit_models(sig)
    assert m_sig and m_sig["skill"]["platt"] > 0.01 and m_sig["skill"][m_sig["ml_name"]] >= m_sig["skill"]["platt"] - 0.01
    nul = pd.concat([base, feat], axis=1)
    nul["y"] = (rng.random(n) < 1 / (1 + np.exp(-lp))).astype(int)
    m_nul = fit_models(nul)
    assert m_nul and m_nul["skill"][m_nul["ml_name"]] < 0.01
    assert source_weights({"eval": {}}, m_nul)["ml"] <= W_ML_MAX * 0.34
    w_sig = source_weights({"eval": {}}, m_sig)
    assert w_sig["ml"] > 0 and sum(w_sig.values()) <= W_TOTAL_MAX + 1e-9

    # --- Météo ---
    now_ = datetime(2026, 8, 14)
    wm._ICAO_DB = {"KLGA": [40.7772, -73.8726], "CYYZ": [43.6777, -79.6248],
                   "EGLC": [51.5053, 0.0553], "RJTT": [35.5533, 139.7811]}
    _u_nyc = "see wunderground" + ".com/history/daily/us/ny/new-york-city/KLGA."
    _u_tor = "see wunderground" + ".com/history/daily/ca/on/toronto/CYYZ."
    P = lambda q, d=_u_nyc: wm.parse_weather_question(q, d, now_)

    assert P("Will the highest temperature in NYC be between 76-77°F on August 15?") == \
        {"city": "nyc", "icao": "KLGA", "unit": "F", "date": "2026-08-15", "lo": 76, "hi": 77}
    t = P("Will the highest temperature in Toronto be 12°C on May 20?", _u_tor)
    assert t["unit"] == "C" and t["lo"] == t["hi"] == 12 and t["date"] == "2026-05-20"
    assert (P("Will the highest temperature in NYC be 75°F or below on August 15?")["lo"],
            P("Will the highest temperature in NYC be 75°F or below on August 15?")["hi"]) == (None, 75)
    assert (P("Will the highest temperature in NYC be 90°F or higher on August 15?")["lo"],
            P("Will the highest temperature in NYC be 90°F or higher on August 15?")["hi"]) == (90, None)
    assert P("Will the highest temperature in Atlantis be 12°C on May 20?",
             "://wunderground.com") is None          # ICAO inconnu: rejeté
    assert P("Will the highest temperature in NYC be 80°F on August 15?", "sans url") is None
    assert P("Will it rain in NYC on August 15?") is None

    # les tranches d'un événement forment une partition: somme = 1
    mu, sg = 80.0, 2.5
    bands = [(None, 75), (76, 77), (78, 79), (80, 81), (82, 83), (84, 85), (86, None)]
    assert abs(sum(wm.band_prob(lo, hi, mu, sg) for lo, hi in bands) - 1.0) < 1e-9
    assert wm.band_prob(80, 81, mu, sg) > wm.band_prob(76, 77, mu, sg)
    fc = {"mu": {"2026-08-15": 26.7, "2026-08-25": 25.0}, "today": "2026-08-14"}
    sp = P("Will the highest temperature in NYC be between 80-81°F on August 15?")
    r = wm.weather_prob(sp, fc)                     # 26.7 °C = 80.1 °F: tranche centrale, lead 1
    assert r and r["lead"] == 1 and 0.2 < r["p"] < 0.5 and abs(r["sigma_c"] - wm.prior_sigma_c(1)) < 1e-9
    assert wm.weather_prob({**sp, "date": "2026-08-25"}, fc) is None                    # hors horizon
    assert wm.calibration([]) == (0.0, 1.0)
    b_, k_ = wm.calibration([[1.0, 1.5]] * 40)
    assert b_ > 0.7 and k_ == 0.6
    assert wm.calibration([[8.0, 1.5]] * 60)[0] == wm.BIAS_CLIP_C                       # biais borné

    # parsing: suffixe ordinal accepté, mois invalide rejeté, abréviations OK
    assert P("Will the highest temperature in NYC be between 76-77°F on August 15th?")["date"] == "2026-08-15"
    assert P("Will the highest temperature in NYC be 80°F on Aug 15?")["date"] == "2026-08-15"
    assert P("Will the highest temperature in NYC be 80°F on Mayx 15?") is None

    # tranches ouvertes
    assert abs(wm.band_mid_c({"unit": "F", "lo": 90, "hi": None, "mu_c": 26.0}) - (89.5 - 32) / 1.8) < 1e-9
    assert wm.band_mid_c({"unit": "F", "lo": 90, "hi": None, "mu_c": 33.0}) is None
    assert wm.band_mid_c({"unit": "C", "lo": None, "hi": 10, "mu_c": 14.0}) == 10.5
    assert wm.band_mid_c({"unit": "C", "lo": None, "hi": 10, "mu_c": 9.0}) is None
    assert wm.band_mid_c({"unit": "C", "lo": None, "hi": 10}) is None

    # prévisions: moyenne multi-modèles + disjoncteur Open-Meteo (sans réseau)
    _fc_ok = lambda u, q: {
        "daily": {
            "time": ["2026-08-14", "2026-08-15"],
            "temperature_2m_max_ecmwf_ifs025": list((20, 22)),
            "temperature_2m_max_gfs_seamless": [22, None]
        }
    }
    f_ = wm.fetch_forecast(_fc_ok, "KLGA")
    assert f_["mu"] == {"2026-08-14": 21.0, "2026-08-15": 22.0} and f_["today"] == "2026-08-14"
    _n = []
    def _fc_bad(u, q):
        _n.append(1)
        raise RuntimeError("down")
    wm._OM_FAIL_STREAK, wm._OM_DOWN_UNTIL = 0, 0.0
    assert wm.fetch_forecast(_fc_bad, "KLGA") is None and wm.fetch_forecast(_fc_bad, "EGLC") is None
    _k = len(_n)
    assert wm.fetch_forecast(_fc_bad, "RJTT") is None and len(_n) == _k               # suspendu: aucun appel
    wm._OM_FAIL_STREAK, wm._OM_DOWN_UNTIL = 0, 0.0

    # apprentissage météo: la tranche gagnante calibre la station ICAO, et les poids suivent le skill LIVE
    sw_ = {"eval": {}, "pending_eval": {"w1": {"p_mkt": 0.2, "weather": 0.5, "final": 0.3,
           "wspec": {"city": "nyc", "icao": "KLGA", "unit": "F", "lo": 76, "hi": 77, "mu_c": 26.0, "lead": 1}}}}
    evaluate_snapshot(sw_, "w1", "YES")
    assert sw_["weather_events"] == 1 and len(sw_["eval"]["weather"]) == 1 and abs(sw_["weather_cal"]["KLGA"][0][0] + 1.28) < 0.01
    assert weather_weights({}) == {"weather": 0.0}
    assert weather_weights({"weather_events": 30, "eval": {"weather": [[0.0, 0.25, 0]] * 60}})["weather"] == W_WEATHER_MAX
    assert weather_weights({"weather_events": 30, "eval": {"weather": [[0.25, 0.0, 0]] * 60}})["weather"] == 0.0
    assert weather_weights({"weather_events": 30, "eval": {"weather": [[0.0, 0.25, 2]] * 60}})["weather"] == 0.0   # horizon non autorisé
    assert weather_weights({"weather_events": 30, "eval": {"weather": [[0.0, 0.25]] * 60}})["weather"] == 0.0      # anciens records sans lead
    assert not generic_bets_allowed({"eval": {}}) and generic_bets_allowed({"eval": {"ml": [[0.0, 0.25]] * 30}})

    # --- Crypto + METAR (modules autonomes + branchement dans l'agent) ---
    cm.selftest()
    mo.selftest()
    sc_ = {"eval": {}, "pending_eval": {"c1": {"p_mkt": 0.4, "crypto": 0.6, "final": 0.5,
           "wspec": {"kind": "crypto", "asset": "BTC", "date": "2026-11-30"}},
           "c2": {"p_mkt": 0.3, "crypto": 0.2, "final": 0.25, "wspec": {"kind": "crypto", "asset": "BTC", "date": "2026-11-30"}}}}
    evaluate_snapshot(sc_, "c1", "YES")
    evaluate_snapshot(sc_, "c2", "NO")
    assert sc_["crypto_days"] == ["2026-11-30"] and len(sc_["eval"]["crypto"]) == 2 and "weather_events" not in sc_   # 1 jour, 2 marchés
    assert crypto_weights({}) == {"crypto": 0.0}
    assert crypto_weights({"crypto_days": [str(i) for i in range(30)], "eval": {"crypto": [[0.0, 0.25]] * 40}})["crypto"] == W_CRYPTO_MAX
    assert crypto_weights({"crypto_days": [str(i) for i in range(30)], "eval": {"crypto": [[0.25, 0.0]] * 40}})["crypto"] == 0.0
    ctx_ = audit_context({"positions": {}}, {"q": "q", "desc": "d", "p": 0.4, "spread": 0.02, "liq": 1000.0, "days_left": 1.0, "event": "E"},
                         ("NO", 0.6, 0.7, 0.1), 5.0, {"crypto": 0.3}, {"crypto": 0.15},
                         {"kind": "crypto", "asset": "BTC", "mode": "above", "lo": 98000.0, "hi": None, "strike": None, "date": "2026-11-30"})
    assert ctx_["family"] == "crypto" and ctx_["crypto"]["asset"] == "BTC" and "weather" not in ctx_
    em.selftest()
    se_ = {"eval": {}, "pending_eval": {"e1": {"p_mkt": 0.4, "equity": 0.6, "final": 0.5,
           "wspec": {"kind": "equity", "asset": "SPX", "date": "2026-11-30"}}}}
    evaluate_snapshot(se_, "e1", "NO")
    assert se_["equity_days"] == ["2026-11-30"] and len(se_["eval"]["equity"]) == 1 and "crypto_days" not in se_ and "weather_events" not in se_
    assert equity_weights({}) == {"equity": 0.0}
    assert equity_weights({"equity_days": [str(i) for i in range(30)], "eval": {"equity": [[0.0, 0.25]] * 40}})["equity"] == W_EQUITY_MAX
    assert equity_weights({"equity_days": [str(i) for i in range(30)], "eval": {"equity": [[0.25, 0.0]] * 40}})["equity"] == 0.0
    ce_ = audit_context({"positions": {}}, {"q": "q", "desc": "d", "p": 0.4, "spread": 0.02, "liq": 1000.0, "days_left": 1.0, "event": "E"},
                        ("YES", 0.4, 0.6, 0.1), 5.0, {"equity": 0.5}, {"equity": 0.15},
                        {"kind": "equity", "asset": "SPX", "atype": "index", "mode": "above", "lo": 6000.0, "hi": None, "date": "2026-11-30"})
    assert ce_["family"] == "equity" and ce_["equity"]["asset"] == "SPX" and "crypto" not in ce_ and "weather" not in ce_
    fm.selftest()

    class _M:                                                  # faux modèle: p_ml = 0.7
        def predict_proba(self, X):
            return np.array([[0.3, 0.7]])
    wsp_ = {"unit": "C", "lo": 12, "hi": 12, "mu_c": 10.5, "sigma_c": 1.5, "lead": 1, "intraday": False, "date": "2026-11-30"}
    s_on = {"srcs": {"weather": 0.9}, "wspec": dict(wsp_)}
    apply_fam_ml({"weather": {"model": _M(), "active": True}}, {"p": 0.5}, s_on)
    assert s_on["srcs"]["weather_raw"] == 0.9 and s_on["srcs"]["weather_ml"] == 0.7 and 0.7 < s_on["srcs"]["weather"] < 0.9
    assert s_on["wspec"]["ml_active"] is True
    s_off = {"srcs": {"weather": 0.9}, "wspec": dict(wsp_)}
    apply_fam_ml({"weather": {"model": _M(), "active": False}}, {"p": 0.5}, s_off)                  # ombre: n'agit pas
    assert s_off["srcs"]["weather"] == 0.9 and s_off["srcs"]["weather_ml"] == 0.7 and s_off["wspec"]["ml_active"] is False
    s_none = {"srcs": {"weather": 0.9}, "wspec": dict(wsp_)}
    apply_fam_ml({}, {"p": 0.5}, s_none)
    apply_fam_ml({"weather": {"model": None, "active": False}}, {"p": 0.5}, s_none)
    assert s_none["srcs"] == {"weather": 0.9}
    s_bad = {"srcs": {"weather": 0.9}, "wspec": {"unit": "C"}}                                        # variables manquantes
    apply_fam_ml({"weather": {"model": _M(), "active": True}}, {"p": 0.5}, s_bad)
    assert s_bad["srcs"] == {"weather": 0.9}
    # comparaison live brut/ML à la résolution (aucun fichier écrit en dry-run)
    sl_ = {"eval": {}, "pending_eval": {"w9": {"p_mkt": 0.5, "weather": 0.8, "weather_raw": 0.9, "weather_ml": 0.7, "final": 0.6,
                                              "wspec": {**wsp_, "icao": "KLGA"}}}}
    _fam_sz0 = os.path.getsize(FAM_ML_FILE) if os.path.exists(FAM_ML_FILE) else None   # le fichier peut exister (versionné): on vérifie qu'il ne change pas
    evaluate_snapshot(sl_, "w9", "YES")
    assert sl_["fam_live"]["weather"] == [[0.01, 0.09, 0.25]] and sl_["eval"]["weather_raw"] == [[0.01, 0.25]]
    assert (os.path.getsize(FAM_ML_FILE) if os.path.exists(FAM_ML_FILE) else None) == _fam_sz0 or DRY_RUN is False
    # contexte d'audit: vérifications de cohérence pour Gemini
    mk_ = {"q": "q", "desc": "d", "p": 0.4, "spread": 0.02, "liq": 1000.0, "days_left": 1.0, "event": "E"}
    qc_ = audit_context({"positions": {"a": {"event": "Z", "family": "weather"}}}, mk_, ("NO", 0.6, 0.8, 0.2), 5.0,
                        {"weather": 0.3, "weather_raw": 0.1, "weather_ml": 0.4}, {"weather": 0.3},
                        {**wsp_, "icao": "KLGA", "ml_active": True})["quant_checks"]
    assert qc_["model_minus_market_prob_of_side"] == 0.2 and qc_["raw_model_prob_yes"] == 0.1 and qc_["ml_corrected_prob_yes"] == 0.4
    assert qc_["ml_correction_is_active"] is True and qc_["open_positions_same_family"] == 1
    assert "quant_checks" not in audit_context({"positions": {}}, mk_, ("NO", 0.6, 0.8, 0.2), 5.0, {"stat": 0.3}, {"stat": 0.3}, None)
    # fail-closed: seulement si Gemini est configuré et l'audit n'a pas abouti
    _gg = globals()["get_gemini"]
    try:
        globals()["get_gemini"] = lambda: object()
        assert audit_fail_closed("SKIP") and not audit_fail_closed("APPROVE") and not audit_fail_closed("REJECT")
        globals()["get_gemini"] = lambda: None
        assert not audit_fail_closed("SKIP")                                                          # pas de clé: ancien filet
    finally:
        globals()["get_gemini"] = _gg
    # score_crypto / score_weather (intraday) avec réseau simulé
    _now = now_utc().timestamp()
    _cs = [[(_now // 3600 - 200 + i) * 3600 * 1000, "90000", "90100", "89900", str(90000 + (i % 7) * 20)] for i in range(200)]
    cm._CACHE.clear()
    cm._FAIL_UNTIL.clear()
    cm._DVOL.clear()
    cm._DVOL_DOWN_UNTIL, cm._DVOL_FAILS = 0.0, 0
    _sp = {"kind": "crypto", "asset": "BTC", "mode": "above", "lo": 90000.0, "hi": None, "strike": None,
           "end_ts": _now + 20 * 3600, "date": "2026-11-30", "start_ts": None, "src": ""}
    _cache = {}
    _hg_bak = globals()["http_get"]
    globals()["http_get"] = lambda u, p=None, **kw: _cs
    try:
        sc2_ = score_crypto(_sp, _cache)
    finally:
        globals()["http_get"] = _hg_bak
        cm._CACHE.clear()
        cm._DVOL.clear()
        cm._DVOL_DOWN_UNTIL, cm._DVOL_FAILS = 0.0, 0
    assert sc2_ and 0.3 < sc2_["srcs"]["crypto"] < 0.7 and sc2_["wspec"]["kind"] == "crypto" and "crypto:BTC" in _cache

    # --- Gemini audit / journal / rapport ---
    assert gemini_audit({"question": "x"})["verdict"] == "SKIP" and gemini_postmortem({}) is None   # sans clé: on laisse passer

    # --- Test simulé (mock) : sélection de modèle et repli en cas d'erreur API ---
    class _FakeModelInfo:
        def __init__(self, name, methods=None):
            self.name = f"models/{name}"
            self.supported_generation_methods = methods if methods is not None else ["generateContent"]

    class _FakeClient:
        def __init__(self, names=None, fail_list=False, fail_gen=False):
            self.models = self
            self._names = names or []
            self._fail_list = fail_list
            self._fail_gen = fail_gen

        def list(self):
            if self._fail_list:
                raise RuntimeError("Simulated list error")
            return [_FakeModelInfo(n) for n in self._names]

        def generate_content(self, **kwargs):
            if self._fail_gen:
                raise RuntimeError("Simulated API error")
            return type("Resp", (), {"text": '{"verdict": "APPROVE", "comment": "ok"}'})()

    old_env_model = os.environ.pop("GEMINI_MODEL", None)
    try:
        # 1. Priorité respectée (ignore les modèles image/tts et choisit gemini-4-hydrogen)
        _ACTIVE_MODEL = None
        c1 = _FakeClient(["gemini-3.5-flash-lite", "gemini-4-hydrogen", "gemini-4-image"])
        assert resolve_best_free_model(c1) == "gemini-4-hydrogen"

        # 2. Détection dynamique si absent de la liste de priorité
        _ACTIVE_MODEL = None
        c2 = _FakeClient(["gemini-4.2-flash", "gemini-4.5-flash-preview", "gemini-4.1-flash-lite"])
        assert resolve_best_free_model(c2) == "gemini-4.2-flash"

        # 3. Repli par défaut si models.list() échoue
        _ACTIVE_MODEL = None
        c3 = _FakeClient(fail_list=True)
        assert resolve_best_free_model(c3) == "gemini-3.8-flash"

        # 4. Repli de gemini_audit et gemini_postmortem si generate_content() échoue
        GEMINI_MODE = "shadow"
        _gc = _FakeClient(fail_gen=True)
        assert gemini_audit({"question": "x"})["verdict"] == "SKIP"
        assert gemini_postmortem({"q": "x"}) is None
    finally:
        GEMINI_MODE = "off"
        _gc = None
        _ACTIVE_MODEL = None
        if old_env_model is not None:
            os.environ["GEMINI_MODEL"] = old_env_model

    sj = {"cash": 100.0, "positions": {}, "closed": []}
    open_position(sj, {**mk, "id": "9", "p": 0.4}, ("NO", 0.62, 0.7, 0.08), 20.0, 0.3,
                  extra={"why": "cohérent", "family": "weather", "srcs": {"weather": 0.3}})

    j = sj["journal"][-1]
    assert j["kind"] == "open" and j["comment"] == "cohérent" and abs(j["p_mkt_side"] - 0.6) < 1e-9 and j["family"] == "weather"
    close_position(sj, "9", 0, "settle", "NO")
    c = sj["closed"][-1]
    assert c["family"] == "weather" and c["outcome"] == "NO" and c["comment"] is None and c["pnl"] > 0 and c["exit"] == 1.0
    today_ = now_utc().strftime("%Y-%m-%d")
    se = {"bankroll0": 1000.0, "cash": 900.0, "closed": sj["closed"] + [{**c, "pnl": -20.0, "cost": 20.0, "family": "generic",
          "kind": "exit", "outcome": None, "comment": "malchance"}],
          "positions": {"1": {"q": "Q?", "side": "YES", "cost": 50.0, "shares": 100.0, "entry_price": 0.5, "mark": 0.55, "why": "ok"}},
          "equity_log": [{"date": "2026-11-26", "equity": 1000.0}, {"date": today_, "equity": 1012.0}],
          "eval": {"ml": [[0.20, 0.25]] * 10, "final": [[0.20, 0.25]] * 10}, "weather_events": 3,
          "skill_log": {today_: {"equity": 1012.0, "skill": {"ml": 0.2, "final": 0.2}, "n": {}, "w": {"ml": 0.3, "weather": 0.3}}},
          "journal": sj["journal"], "veto_results": [{"pnl_per_dollar": -1.0}, {"pnl_per_dollar": 0.5}], "model_info": {}}
    subj, plain, html_ = dr.build_email(se, 1012.0, {"stat": 0.0, "ml": 0.3, "gemini": 0.0}, {"weather": 0.3}, today_, "synthèse", 0.0, 1000.0)
    assert "capital" in subj and "Nouveaux paris (1)" in plain and "cohérent" in plain and "malchance" in plain
    assert "Valeur du veto Gemini" in plain and "ROI hypothétique de -25.0%" in plain and "<table>" in html_
    assert abs(dr.stats(se["closed"])["win_rate"] - 0.5) < 1e-9
    log_skill(se, 1012.0, {"stat": 0.0, "ml": 0.3, "gemini": 0.0}, {"weather": 0.3}, today_)
    assert abs(se["skill_log"][today_]["skill"]["ml"] - 0.2) < 1e-9

    # --- Comité de veto multi-LLM indépendant (sans réseau) ---
    _orig_gg, _orig_qr, _orig_ga, _orig_sa, _orig_lf = (
        globals()["get_gemini"], globals()["_query_committee_router"],
        globals()["gemini_audit"], globals()["shadow_llm_audit"], globals()["_llm_flag_on"]
    )
    try:
        globals()["get_gemini"] = lambda: None
        globals()["_llm_flag_on"] = lambda p, k: p in ("groq", "openrouter") and k == "audit"
        assert _has_any_audit_llm(), "groq/openrouter doivent suffire sans Gemini"
        globals()["_query_committee_router"] = lambda p, c, timeout=20: (
            {"verdict": "REJECT", "conviction": 4, "reason": "stale"} if p == "groq"
            else {"verdict": "REJECT", "conviction": 5, "reason": "unit mismatch"}
        )
        _cres = multi_llm_veto_committee({"llm_usage": {}}, {"question": "Q?"}, today_, max_voters=3)
        assert _cres["verdict"] == "REJECT" and _cres["consensus"] == "STRONG REJECT (2/2)"
        assert _cres["n_reject"] == 2 and _cres["n_votes"] == 2
        globals()["_query_committee_router"] = lambda p, c, timeout=20: (
            {"verdict": "APPROVE", "conviction": 4, "reason": "ok"} if p == "groq"
            else {"verdict": "REJECT", "conviction": 3, "reason": "warn"}
        )
        _cres2 = multi_llm_veto_committee({"llm_usage": {}}, {"question": "Q?"}, today_, max_voters=3)
        assert _cres2["verdict"] == "APPROVE" and _cres2["consensus"] == "APPROVE (1/2)"
        globals()["_llm_flag_on"] = lambda p, k: False
        assert not _has_any_audit_llm()
    finally:
        globals()["get_gemini"] = _orig_gg
        globals()["_query_committee_router"] = _orig_qr
        globals()["gemini_audit"] = _orig_ga
        globals()["shadow_llm_audit"] = _orig_sa
        globals()["_llm_flag_on"] = _orig_lf

    print("selftest OK")


if __name__ == "__main__":
    try:
        if "--selftest" in sys.argv:
            selftest()
        elif "--bootstrap" in sys.argv:
            bootstrap()
        elif "--report" in sys.argv:
            st = load_state()
            mi = st.get("model_info")
            models = {"skill": mi["skill"], "ml_name": mi["ml"]} if mi and mi.get("skill") and mi.get("ml") in mi["skill"] else None
            eq = st["cash"] + sum(p["shares"] * p.get("mark", p["entry_price"]) for p in st["positions"].values())
            print(build_report(st, eq, source_weights(st, models)))
        else:
            run_cycle()
        sys.stdout.flush()
        os._exit(0)          # <--- FORCE LA FERMETURE IMMÉDIATE DES THREADS EN ARRIÈRE-PLAN
    except Exception:
        traceback.print_exc()
        os._exit(1)

