"""shared_bot_rules.py — règles communes aux trois instances de polymarket_agent.py.

Branché directement sur les structures des agents (positions {"q","event","cost",...}, state["closed"]),
sans dépendance à `requests`. Tout est pur Python: testable sans réseau (voir selftest()).

Contenu:
  1. BotProfile                 — paramètres par bot ($1k météo/générique, $1k multi-familles, $5k niches/intraday)
  2. Dé-duplication sémantique  — signature (actif/entité, montants, horizon) + plafond d'exposition cumulée par actif
  3. Sizing                     — plafond du livre principal (1% tant que non prouvé), mise d'exploration plafonnée,
                                  poche « signal météo » (L0, fort edge, mise <= 2 $)
  4. http résilient             — cache disque + repli sur donnée périmée pour Open-Meteo (évite les JSONDecodeError)
  5. Badge contrefactuel        — ✔ VALIDÉ / ⚡ SIGNAL
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional

# ---------------------------------------------------------------------------
# 1. Profils
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BotProfile:
    name: str
    bankroll: float
    min_main_edge: float = 0.08          # sous 0.08: zone bruitée (malédiction du gagnant) -> EDGE_MIN de l'agent
    max_main_edge: float = 0.15          # au-dessus: presque toujours une erreur de parsing/modèle -> EDGE_SUSPECT de l'agent
    max_main_frac: float = 0.01          # 1% d'equity max par pari principal tant que le livre n'a pas fait ses preuves
    main_proven_min_n: int = 20          # nb de paris principaux clos avant de pouvoir relâcher le plafond
    max_explore_stake: float = 2.0       # plafond dur d'une mise d'exploration ($)
    max_asset_exposure_frac: float = 0.02   # 2% d'equity max cumulé par sous-jacent (BTC, ETH, NVDA...)
    weather_signal_edge: float = 0.25    # edge à partir duquel un signal météo L0 entre dans la poche dédiée
    weather_signal_max_edge: float = 0.35   # au-delà: donnée aberrante, pas un signal (bot 1: 0.25)
    weather_signal_stake: float = 2.0


BOT_1_PROFILE = BotProfile("bot1_weather_generic", 1000.0, weather_signal_edge=0.12, weather_signal_max_edge=0.25)
BOT_2_PROFILE = BotProfile("bot2_multifamily", 1000.0)
BOT_3_PROFILE = BotProfile("bot3_niches_intraday", 5000.0, max_explore_stake=10.0)


# ---------------------------------------------------------------------------
# 2. Dé-duplication sémantique & exposition par sous-jacent
# ---------------------------------------------------------------------------

ASSET_ALIASES: list[tuple[str, str]] = [
    (r"\b(bitcoin|btc)\b", "BTC"),
    (r"\b(ethereum|eth)\b", "ETH"),
    (r"\b(solana|sol)\b", "SOL"),
    (r"\b(nvidia|nvda)\b", "NVDA"),
    (r"\b(microsoft|msft)\b", "MSFT"),
    (r"\b(apple|aapl)\b", "AAPL"),
    (r"\b(tesla|tsla)\b", "TSLA"),
]
ENTITY_ALIASES: list[tuple[str, str]] = [
    (r"\bavengers\b", "avengers_doomsday"),
    (r"\bspider-man\b", "spiderman_brand_new_day"),
    (r"\bjensen huang\b", "jensen_huang"),
    (r"\bhoward lutnick\b", "howard_lutnick"),
    (r"\bkimberly powell\b", "kimberly_powell"),
    (r"\btalarico\b", "james_talarico"),
    (r"\bsatoshi\b", "satoshi_btc"),
    (r"\bfuria\b", "furia_pgl"),
]
_ASSET_RX = [(re.compile(p), c) for p, c in ASSET_ALIASES]
_TAG_RX = _ASSET_RX + [(re.compile(p), c) for p, c in ENTITY_ALIASES]

_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_MONTH_RX = re.compile(r"\b(" + "|".join(_MONTHS) + r")[a-z]*\.?(?:\s+\d{1,2}(?:st|nd|rd|th)?)?(?:,?\s+(20\d\d))?\b")
_YEAR_RX = re.compile(r"\b(20\d\d)\b")
_AMOUNT_RX = re.compile(r"(\$)?\s*(\d[\d,]*(?:\.\d+)?)\s*(k|m|b|t|thousand|million|billion|trillion)?\b")
_MULT = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "b": 1e9, "billion": 1e9, "t": 1e12, "trillion": 1e12}


def extract_underlying_asset(question: str) -> Optional[str]:
    q = question.lower()
    for rx, ticker in _ASSET_RX:
        if rx.search(q):
            return ticker
    return None


def extract_semantic_signature(question: str) -> str:
    """'<tags>::<montants>::<horizon>'. Deux questions de même signature portent sur le même risque.

    Les dates (« Dec 31 », « 2026 ») sont retirées AVANT l'extraction des montants: sinon « 31 » ou « 2026 »
    seraient comptés comme des seuils et « BTC $40k Dec » ≠ « BTC $40k Dec 31 ».
    Seuls les nombres précédés de « $ » ou suivis d'un multiplicateur (k/m/b/t) comptent comme montants."""
    q = question.lower()
    tags = sorted({code for rx, code in _TAG_RX if rx.search(q)})

    m = _MONTH_RX.search(q)
    month = m.group(1) if m else None
    year = (m.group(2) if m and m.group(2) else None) or (_YEAR_RX.search(q).group(1) if _YEAR_RX.search(q) else None)
    stripped = _YEAR_RX.sub(" ", _MONTH_RX.sub(" ", q))

    amounts: set[str] = set()
    for dollar, num, suffix in _AMOUNT_RX.findall(stripped):
        if not dollar and not suffix:
            continue
        try:
            v = float(num.replace(",", "")) * _MULT.get(suffix, 1.0)
        except ValueError:
            continue
        amounts.add(str(int(v)) if float(v).is_integer() else f"{v:.2f}")

    horizon = month or year or "any"     # le mois prime: « December » et « Dec 31, 2026 » sont le même horizon
    return f"{'|'.join(tags) or 'misc'}::{','.join(sorted(amounts)) or 'no_amt'}::{horizon}"


def correlation_error(question: str, event, proposed_stake: float, open_positions: Iterable[dict],
                      equity: float, profile: BotProfile, skip_event: bool = False) -> Optional[str]:
    """Raison du blocage (str) ou None. Lit les positions de l'agent: clés "q", "event", "cost".

    - même event_id déjà ouvert (désactivable: l'agent le fait déjà pour alimenter son entonnoir)
    - doublon sémantique (même actif/entité + mêmes montants + même horizon)
    - plafond cumulé par sous-jacent: max_asset_exposure_frac × equity (marchés BTC/ETH/NVDA... corrélés entre eux)
    La dé-duplication sémantique ne s'applique que si un actif/entité est reconnu (sinon « misc » fusionnerait
    des marchés sans rapport, p. ex. deux villes avec la même tranche de température)."""
    sig = extract_semantic_signature(question)
    asset = extract_underlying_asset(question)
    can_dedupe = not sig.startswith("misc::")
    asset_sum = 0.0
    for pos in open_positions:
        if not skip_event and pos.get("event") is not None and str(pos["event"]) == str(event):
            return f"événement {event} déjà ouvert"
        pq = pos.get("q") or ""
        if can_dedupe and sig == extract_semantic_signature(pq):
            return f"doublon sémantique ({sig}) avec « {pq[:50]} »"
        if asset and extract_underlying_asset(pq) == asset:
            asset_sum += float(pos.get("cost", 0.0))
    cap = equity * profile.max_asset_exposure_frac
    if asset and asset_sum + proposed_stake > cap:
        return f"plafond {asset}: ${asset_sum + proposed_stake:.2f} > ${cap:.2f}"
    return None


# ---------------------------------------------------------------------------
# 3. Sizing
# ---------------------------------------------------------------------------


def main_pos_frac(state: dict, profile: BotProfile, normal_frac: float) -> float:
    """Part d'equity max par pari du livre principal: 1% tant que le livre n'a pas prouvé un ROI >= 0
    sur `main_proven_min_n` paris clos; ensuite `normal_frac` (le plafond historique de l'agent)."""
    closed = [c for c in state.get("closed", []) if not str(c.get("family", "")).startswith("explore")]
    if len(closed) < profile.main_proven_min_n:
        return profile.max_main_frac
    stake = sum(c.get("cost", 0.0) for c in closed) or 1.0
    roi = sum(c.get("pnl", 0.0) for c in closed) / stake
    return profile.max_main_frac if roi < 0 else normal_frac


def is_weather_signal(keys: Iterable[str], edge: float, profile: BotProfile) -> bool:
    """Poche « signal météo »: horizon 0 (ou METAR intra-journée) avec un edge >= seuil du profil."""
    ks = set(keys)
    return bool(ks & {"weather_L0", "weather_intraday"}) and profile.weather_signal_edge <= edge <= profile.weather_signal_max_edge


def explore_stake(profile: BotProfile, equity: float, floor: float, frac: float,
                  proven: bool = False, weather_signal: bool = False) -> float:
    """Mise d'exploration = max(plancher, frac × equity) (×2 si cellule SIM prouvée), PLAFONNÉE par le profil
    (2 $ pour les bots $1k; min(0.2% equity, 10 $) pour le bot $5k) et par weather_signal_stake pour la poche météo."""
    base = max(floor, frac * equity) * (2.0 if proven else 1.0)
    cap = min(profile.max_explore_stake, profile.weather_signal_stake) if weather_signal else profile.max_explore_stake
    return round(min(base, cap), 2)


# ---------------------------------------------------------------------------
# 4. http résilient (Open-Meteo)
# ---------------------------------------------------------------------------


def resilient_get(http_get: Callable, cache_dir: str = ".cache_http", ttl_s: int = 1800, stale_s: int = 21600,
                  hosts: tuple = ("open-meteo.com",), min_interval_s: Optional[float] = None) -> Callable:
    """Enveloppe `http_get(url, params=None, **kw)` (déjà avec retries) pour les hôtes de `hosts` uniquement:
    pacing (4 req/s), cache disque frais (`ttl_s`), et en cas d'échec / corps vide / JSON invalide, repli sur le cache jusqu'à `stale_s`.
    Les autres URL (Polymarket, METAR, CLOB...) passent sans cache: leur fraîcheur compte."""
    root = Path(cache_dir)
    gap = float(os.getenv("METEO_MIN_INTERVAL_S", "0.25")) if min_interval_s is None else min_interval_s   # pacing: 4 req/s max
    lock, last = threading.Lock(), [0.0]

    def _get(url, params=None, **kw):
        if not any(h in url for h in hosts):
            return http_get(url, params, **kw)
        key = hashlib.sha256(json.dumps({"u": url, "p": params}, sort_keys=True, default=str).encode()).hexdigest()
        path = root / f"{key}.json"
        age = (time.time() - path.stat().st_mtime) if path.exists() else None

        def _cached():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None

        if age is not None and age < ttl_s:
            data = _cached()
            if data:
                return data
        try:
            with lock:                       # cadence les appels réels (les hits de cache ne sont pas ralentis)
                wait = gap - (time.time() - last[0])
                if wait > 0:
                    time.sleep(wait)
                last[0] = time.time()
            data = http_get(url, params, **kw)
            if not data:
                raise ValueError("réponse vide")
            if isinstance(data, dict) and data.get("error"):
                raise ValueError(f"payload d'erreur: {data.get('reason', data['error'])}")
            try:
                root.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(data), encoding="utf-8")
            except OSError:
                pass
            return data
        except Exception as e:
            if age is not None and age < stale_s:
                data = _cached()
                if data:
                    print(f"[HTTP-CACHE] {url.split('?')[0]} indisponible ({type(e).__name__}); repli sur cache de {age / 60:.0f} min.")
                    return data
            raise

    return _get


# ---------------------------------------------------------------------------
# 5. Badge du rapport contrefactuel
# ---------------------------------------------------------------------------


def sim_badge(name: str, thr, n: int, roi: float, t: Optional[float], validated: bool,
              min_n: int = 30, min_t: float = 1.0) -> str:
    """✔ VALIDÉ si la cellule passe les seuils; ⚡ SIGNAL si pas encore validée mais ROI >= 15% sur n >= 5 et
    (seuil d'edge >= 0.08)."""
    if validated:
        return "✔ VALIDÉ"
    try:
        thr_f = float(thr)
    except (TypeError, ValueError):
        thr_f = 0.0
    if roi >= 0.15 and n >= 5 and thr_f >= 0.08:      # < 0.08: bruit de fond (ex. « final » à 0.02/0.05), pas un signal
        return f"⚡ SIGNAL (n={n}/{min_n}, t={'n/a' if t is None else format(t, '.1f')}/{min_t:.1f})"
    return ""


# ---------------------------------------------------------------------------
# Auto-test (python shared_bot_rules.py)
# ---------------------------------------------------------------------------


def selftest() -> None:
    sig = extract_semantic_signature
    # Le cas du rapport: même seuil, mois seul vs « Dec 31 » => doublon
    assert sig("Will Bitcoin hit $40k in December?") == sig("Will BTC reach $40,000 by Dec 31, 2026?"), (
        sig("Will Bitcoin hit $40k in December?"), sig("Will BTC reach $40,000 by Dec 31, 2026?"))
    assert sig("BTC above $40k Dec 31") != sig("BTC above $45k Dec 31")
    assert sig("Will Bitcoin hit $40k in December?") != sig("Will Ethereum hit $40k in December?")
    assert extract_underlying_asset("Will NVIDIA close above $200?") == "NVDA"
    P = BOT_2_PROFILE
    pos = [{"q": "Will Bitcoin hit $40k in December?", "event": "E1", "cost": 15.0}]
    assert "sémantique" in correlation_error("Will BTC reach $40,000 by Dec 31, 2026?", "E2", 1.0, pos, 1000.0, P)
    assert "événement" in correlation_error("Anything else", "E1", 1.0, pos, 1000.0, P)
    assert correlation_error("Anything else", "E1", 1.0, pos, 1000.0, P, skip_event=True) is None
    assert "plafond BTC" in correlation_error("Will Bitcoin dip to $30k in March?", "E3", 6.0, pos, 1000.0, P)   # 15+6 > 20
    assert correlation_error("Will Bitcoin dip to $30k in March?", "E3", 4.0, pos, 1000.0, P) is None
    # Deux villes, même tranche: pas de faux doublon
    w = [{"q": "Highest temperature in Chicago 40-41°F on Dec 7?", "event": "W1", "cost": 5.0}]
    assert correlation_error("Highest temperature in Boston 40-41°F on Dec 7?", "W2", 5.0, w, 1000.0, P) is None
    # Plafond du livre principal
    assert main_pos_frac({"closed": []}, P, 0.02) == 0.01
    cl = [{"family": "weather", "cost": 10.0, "pnl": 1.0}] * 20
    assert main_pos_frac({"closed": cl}, P, 0.02) == 0.02
    assert main_pos_frac({"closed": [{**c, "pnl": -1.0} for c in cl]}, P, 0.02) == 0.01
    # Exploration
    assert explore_stake(BOT_2_PROFILE, 1000.0, 2.0, 0.002, proven=True) == 2.0                       # plafond 2$
    assert explore_stake(BOT_3_PROFILE, 5000.0, 2.0, 0.002) == 10.0
    assert explore_stake(BOT_3_PROFILE, 5000.0, 2.0, 0.002, weather_signal=True) == 2.0
    assert is_weather_signal(["weather_L0", "weather"], 0.30, BOT_2_PROFILE)
    assert not is_weather_signal(["weather_L1", "weather"], 0.30, BOT_2_PROFILE)
    assert not is_weather_signal(["weather_L0"], 0.20, BOT_2_PROFILE) and is_weather_signal(["weather_L0"], 0.20, BOT_1_PROFILE)
    assert not is_weather_signal(["weather_L0"], 0.90, BOT_2_PROFILE) and not is_weather_signal(["weather_L0"], 0.30, BOT_1_PROFILE)
    assert is_weather_signal(["weather_L0"], 0.30, BOT_2_PROFILE) and not is_weather_signal(["weather_L0"], 0.40, BOT_3_PROFILE)
    # http résilient
    import tempfile
    calls = {"n": 0, "fail": False}

    def fake(url, params=None, **kw):
        calls["n"] += 1
        if calls["fail"]:
            raise json.JSONDecodeError("vide", "", 0)
        return {"ok": calls["n"]}
    g = resilient_get(fake, cache_dir=tempfile.mkdtemp(), ttl_s=0, min_interval_s=0.0)
    assert g("https://api.open-meteo.com/v1/forecast", {"a": 1}) == {"ok": 1}
    calls["fail"] = True
    assert g("https://api.open-meteo.com/v1/forecast", {"a": 1}) == {"ok": 1}                    # repli sur cache périmé
    try:
        g("https://api.open-meteo.com/v1/forecast", {"a": 2})
        raise AssertionError("aurait dû lever")
    except json.JSONDecodeError:
        pass
    # Badge
    assert sim_badge("weather_L0", "0.25", 8, 0.40, 1.2, False).startswith("⚡")
    assert sim_badge("weather_L0", "0.05", 8, 0.40, 1.2, False) == ""
    assert sim_badge("final", "0.05", 8, 0.40, 1.2, False) == "" and sim_badge("final", "0.08", 8, 0.40, 1.2, False).startswith("⚡")
    assert sim_badge("final", "0.03", 40, 0.05, 1.5, True) == "✔ VALIDÉ"
    print("shared_bot_rules: tous les tests passent.")


if __name__ == "__main__":
    selftest()
