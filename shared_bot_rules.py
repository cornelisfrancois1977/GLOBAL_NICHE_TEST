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
import zlib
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
    # quarantaine automatique d'une famille/poche qui perd (ACTIVE -> QUARANTINED -> PROBATION -> ACTIVE)
    q_min_closed: int = 25               # fenêtre d'évaluation élargie (évite de couper sur bruit externe)
    q_min_roi: float = 0.0               # tout ce qui traîne sous 0 % après évaluation passe en quarantaine
    q_max_loss_frac: float = 0.04        # perte cumulée > 4% de l'equity de départ => quarantaine
    q_hours: float = 48.0                # durée d'exclusion (les règlements sont lents: 6 h ne laisse rien changer)
    q_probation_trials: int = 5          # paris clos sous probation avant réintégration
    q_probation_stake: float = 2.0       # mise plafonnée sous probation
    q_skill_floor: float = 0.0           # skill live < 0 % après 30 obs => mise plafonnée (probation)
    q_skill_min_n: int = 30              # observations minimum du skill avant d'appliquer ce plafond
    q_skill_keep: int = 100              # fenêtre glissante: la famille se libère seule quand son skill remonte
    explore_breaker_frac: float = 0.05   # frein: pertes d'exploration > 5 % du capital sur la fenêtre => plus de NOUVELLES positions d'exploration
    explore_breaker_days: int = 30       # (le labo contrefactuel continue: la collecte de données ne s'arrête pas)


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
                      equity: float, profile: BotProfile, skip_event: bool = False, end_ts=None) -> Optional[str]:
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
    day_ = _res_day(end_ts) if end_ts is not None else None
    cl_sum = 0.0
    for pos in open_positions:
        if not skip_event and pos.get("event") is not None and str(pos["event"]) == str(event):
            return f"événement {event} déjà ouvert"
        pq = pos.get("q") or ""
        if can_dedupe and sig == extract_semantic_signature(pq):
            return f"doublon sémantique ({sig}) avec « {pq[:50]} »"
        if asset and extract_underlying_asset(pq) == asset:
            asset_sum += float(pos.get("cost", 0.0))
            if day_ and _res_day(pos.get("end_ts")) == day_:
                cl_sum += float(pos.get("cost", 0.0))
    cap = equity * profile.max_asset_exposure_frac
    if asset and asset_sum + proposed_stake > cap:
        return f"plafond {asset}: ${asset_sum + proposed_stake:.2f} > ${cap:.2f}"
    if asset and day_ and cl_sum + proposed_stake > CLUSTER_FRAC * equity:
        return f"plafond grappe {asset}/{day_}: ${cl_sum + proposed_stake:.2f} > ${CLUSTER_FRAC * equity:.2f}"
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
    stats = {"hosts": {}}

    def _rec(host, field, ms=0.0):
        with lock:
            h = stats["hosts"].setdefault(host, {"calls": 0, "hits": 0, "stale": 0, "errors": 0, "ms": 0.0})
            h[field] = h.get(field, 0) + 1
            h["ms"] = round(h.get("ms", 0.0) + ms, 1)

    def _get(url, params=None, **kw):
        host = url.split("/")[2] if "://" in url else "unknown"
        t0 = time.monotonic()
        if not any(h in url for h in hosts):
            _rec(host, "calls")
            try:
                res = http_get(url, params, **kw)
                _rec(host, "ms_only", (time.monotonic() - t0) * 1000.0)
                return res
            except Exception:
                _rec(host, "errors", (time.monotonic() - t0) * 1000.0)
                raise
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
                _rec(host, "hits", (time.monotonic() - t0) * 1000.0)
                return data
        try:
            with lock:                       # cadence les appels réels (les hits de cache ne sont pas ralentis)
                wait = gap - (time.time() - last[0])
                if wait > 0:
                    time.sleep(wait)
                last[0] = time.time()
            _rec(host, "calls")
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
            _rec(host, "ms_only", (time.monotonic() - t0) * 1000.0)
            return data
        except Exception as e:
            if age is not None and age < stale_s:
                data = _cached()
                if data:
                    _rec(host, "stale", (time.monotonic() - t0) * 1000.0)
                    print(f"[HTTP-CACHE] {url.split('?')[0]} indisponible ({type(e).__name__}); repli sur cache de {age / 60:.0f} min.")
                    return data
            _rec(host, "errors", (time.monotonic() - t0) * 1000.0)
            raise

    def _flush_runtime_cache():
        try:
            root.mkdir(parents=True, exist_ok=True)
            p = root / "runtime_cache.json"
            hist = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
            hist.append({"ts": int(time.time()), "hosts": stats["hosts"]})
            p.write_text(json.dumps(hist[-50:], indent=2), encoding="utf-8")
        except OSError:
            pass

    _get.stats = stats
    _get.flush_runtime_cache = _flush_runtime_cache
    return _get


# ---------------------------------------------------------------------------
# 4b. Quarantaine automatique (état persisté dans state["quarantine"])
# ---------------------------------------------------------------------------


def _recent_family_stats(state: dict, key: str, since_ts: float, window: int = 30):
    cs = [c for c in state.get("closed", []) if c.get("family") == key and c.get("ts", 0) > since_ts][-window:]
    stake = sum(c.get("cost", 0.0) for c in cs)
    pnl = sum(c.get("pnl", 0.0) for c in cs)
    return len(cs), pnl, (pnl / stake if stake > 1e-9 else 0.0)


def quarantine_gate(state: dict, key: str, profile: BotProfile, now: float):
    """(autorisé, plafond_de_mise ou None, raison). Ne bloque QUE les mises réelles: le labo contrefactuel continue,
    sinon une famille exclue ne pourrait jamais prouver qu'elle mérite de revenir."""
    q = state.get("quarantine", {}).get(key)
    if not q:
        return True, None, ""
    if q["status"] == "QUARANTINED":
        if now < q["until"]:
            return False, None, f"QUARANTAINE {key} ({max(1, int((q['until'] - now) / 60))} min)"
        q.update(status="PROBATION", left=profile.q_probation_trials, since=now)
        print(f"[QUARANTINE-EXIT] {key} -> PROBATION ({profile.q_probation_trials} paris, mise <= ${profile.q_probation_stake:.2f})")
    return True, profile.q_probation_stake, f"PROBATION {key}"


def quarantine_update(state: dict, closed_rec: dict, profile: BotProfile, now: float, equity0: float) -> None:
    """À appeler après chaque clôture. Ne regarde que les paris clos APRÈS la dernière libération (pas de rechute sur l'ancien)."""
    key = closed_rec.get("family")
    if not key:
        return
    qs = state.setdefault("quarantine", {})
    q = qs.get(key)
    since = q["since"] if q and "since" in q else 0.0
    n, pnl, roi = _recent_family_stats(state, key, since)
    if q and q["status"] == "PROBATION":
        q["left"] = q.get("left", 0) - 1
        if q["left"] <= 0 and roi >= profile.q_min_roi:
            del qs[key]
            print(f"[PROBATION-PASS] {key} réintégré (ROI {roi:+.1%} sur {n}).")
            return
    reasons = []
    if n >= profile.q_min_closed and roi < profile.q_min_roi:
        reasons.append(f"ROI {roi:+.1%} < {profile.q_min_roi:+.0%} sur {n} clos")
    if pnl < -profile.q_max_loss_frac * equity0:
        reasons.append(f"perte ${pnl:+.2f} > {profile.q_max_loss_frac:.0%} du capital")
    if reasons:
        qs[key] = {"status": "QUARANTINED", "until": now + profile.q_hours * 3600.0, "since": now, "why": "; ".join(reasons)}
        print(f"[QUARANTINE-ON] {key}: {'; '.join(reasons)} -> exclu {profile.q_hours:.0f} h")


SKILL_GATE = os.environ.get("SKILL_GATE", "1") == "1"      # SKILL_GATE=0 pour désactiver


def skill_gate(state: dict, family: str, profile: BotProfile):
    """(autorisé, plafond_de_mise ou None, raison). Plafonne la mise (au niveau « probation ») quand le skill LIVE de la
    source est nettement négatif: le modèle fait pire que le prix du marché. Ne bloque jamais: le pari reste possible
    à petite mise, donc le skill continue d'être mesuré et la famille se libère seule quand il remonte (fenêtre glissante).
    `family`: 'weather', 'crypto', 'equity', 'gemini', 'ml', 'stat' ou 'explore_<src>'; 'generic' -> source 'final'."""
    if not SKILL_GATE:
        return True, None, ""
    src = family[len("explore_"):] if family.startswith("explore_") else family
    if src == "generic":
        src = "final"
    sk, n = _live_skill_src(state, src, keep=profile.q_skill_keep)
    if sk is not None and n >= profile.q_skill_min_n and sk < profile.q_skill_floor:
        return True, profile.q_probation_stake, f"SKILL {src} {sk:+.0%} < {profile.q_skill_floor:+.0%} (n={n}) -> mise <= ${profile.q_probation_stake:.2f}"
    return True, None, ""


def merge_caps(*caps):
    """Plus petit plafond de mise non nul (None si aucun)."""
    c = [x for x in caps if x]
    return min(c) if c else None


def quarantine_report(state: dict, now: float) -> list:
    qs = state.get("quarantine", {})
    if not qs:
        return []
    out = ["", "**Quarantaine:** famille/poche exclue après des pertes (le labo contrefactuel continue de tourner)", "",
           "| Poche | État | Détail |", "|---|---|---|"]
    for k, q in sorted(qs.items()):
        det = (f"encore {max(1, int((q['until'] - now) / 60))} min — {q.get('why', '')}" if q["status"] == "QUARANTINED"
               else f"{q.get('left', 0)} paris restants, mise <= ${BOT_2_PROFILE.q_probation_stake:.0f}")
        out.append(f"| {k} | {q['status']} | {det} |")
    return out


def explore_breaker(state: dict, profile: BotProfile, now: float, equity0: float) -> dict:
    """Frein de sécurité de l'exploration: P&L réalisé des paris d'exploration sur `explore_breaker_days` jours.
    Sans état: la fenêtre glisse, donc l'exploration reprend dès que les pertes sortent de la fenêtre ou sont compensées.
    Il ne choisit AUCUNE cellule (rien n'est retiré de l'exploration): il limite seulement la perte cumulée."""
    since = now - profile.explore_breaker_days * 86400.0
    cs = [c for c in state.get("closed", []) if str(c.get("family", "")).startswith("explore") and c.get("ts", 0) >= since]
    pnl = sum(c.get("pnl", 0.0) for c in cs)
    limit = profile.explore_breaker_frac * equity0
    return {"tripped": pnl < -limit, "pnl": pnl, "limit": limit, "n": len(cs)}


# ---------------------------------------------------------------------------
# 4c. Laboratoire de niches: où le bot gagne-t-il VRAIMENT ?
#     Chaque pari contrefactuel résolu est rangé dans des cellules (source × dimension). Une cellule est une « niche »
#     seulement si sa borne basse de ROI (corrigée du nombre de cellules testées) est > 0 ET si les deux moitiés
#     chronologiques sont positives. Les cellules très négatives deviennent des « zones à éviter ».
# ---------------------------------------------------------------------------

NICHE_KEEP = 60          # dernières observations conservées par cellule (fenêtre glissante: suit aussi les changements de régime)
NICHE_MIN_N = 15


def _bucket(v, edges, labels):
    if v is None:
        return None
    for e, lab in zip(edges, labels):
        if v < e:
            return lab
    return labels[-1]


def niche_features(side, cost, edge, liq=None, spread=None, dl=None, lead=None, intraday=False) -> dict:
    """Dimensions de segmentation (identiques à l'enregistrement et à la décision)."""
    return {
        "side": side,
        "px": _bucket(cost, (0.15, 0.30, 0.50, 0.70, 1.01), ("px<.15", "px.15-.30", "px.30-.50", "px.50-.70", "px>.70")),
        "edge": _bucket(edge, (0.05, 0.08, 0.12, 0.25, 9.0), ("e<.05", "e.05-.08", "e.08-.12", "e.12-.25", "e>.25")),
        "liq": _bucket(liq, (500, 2000, 10000, 1e12), ("liq<500", "liq<2k", "liq<10k", "liq>=10k")),
        "spr": _bucket(spread, (0.01, 0.03, 0.06, 9.0), ("spr<.01", "spr<.03", "spr<.06", "spr>=.06")),
        "dl": _bucket(dl, (1, 3, 7, 30, 1e9), ("dl<1j", "dl<3j", "dl<7j", "dl<30j", "dl>=30j")),
        "lead": None if lead is None else f"L{min(int(lead), 3)}",
        "intra": "metar" if intraday else None,
    }


def candidate_features(src: str, si, mk: dict, wspec: Optional[dict]) -> dict:
    """Dimensions d'un candidat à l'entrée. si = (côté, prix payé, proba côté, edge); mk = marché de l'agent."""
    w = wspec if src == "weather" else None
    return niche_features(si[0], si[1], si[3], mk.get("liq"), mk.get("spread"), mk.get("days_left", mk.get("dl")),   # marché (days_left) ou snapshot (dl)
                          (w or {}).get("lead"), bool(w and w.get("intraday")))


def cell_keys(src: str, wspec: Optional[dict]) -> list:
    """Mêmes clés que le labo contrefactuel (source + horizon météo + intraday)."""
    keys = [src]
    if src == "weather" and wspec and wspec.get("lead") is not None:
        keys.append(f"weather_L{min(int(wspec['lead']), 3)}")
        if wspec.get("intraday"):
            keys.append("weather_intraday")
    return keys


def _cells_for(keys, feats) -> list:
    cells = []
    for k in keys:
        for dim, b in feats.items():
            if b is not None:
                cells.append(f"{k}|{b}")
        if feats.get("side") and feats.get("px"):
            cells.append(f"{k}|{feats['side']}&{feats['px']}")          # paire côté × prix (les « longshots » vs favoris)
    return cells


def niche_record(state: dict, keys, feats: dict, ret: float, event=None) -> None:
    """Enregistre le rendement par $ (contrefactuel, au prix d'achat) dans chaque cellule. Un seul pari par (cellule, événement):
    les tranches d'un même événement sont corrélées et gonfleraient artificiellement n."""
    lab = state.setdefault("niche_lab", {})
    ev = (zlib.crc32(str(event).encode()) % 1_000_003) if event is not None else None   # stable d'un processus à l'autre (hash() ne l'est pas)
    for cell in _cells_for(keys, feats):
        d = lab.setdefault(cell, {"r": [], "e": []})
        if ev is not None and ev in d["e"]:
            continue
        d["r"].append(int(round(ret * 100)))
        d["e"].append(ev if ev is not None else 0)
        if len(d["r"]) > NICHE_KEEP:
            d["r"], d["e"] = d["r"][-NICHE_KEEP:], d["e"][-NICHE_KEEP:]


def wilson_lb(wins: int, n: int, z: float) -> float:
    """Borne basse de Wilson du taux de réussite (robuste quand le taux observé est proche de 100 %,
    cas où l'écart-type du ROI par pari est minuscule et la borne normale trop optimiste)."""
    if n <= 0:
        return 0.0
    ph = wins / n
    z2 = z * z
    den = 1.0 + z2 / n
    ctr = ph + z2 / (2 * n)
    mar = z * ((ph * (1 - ph) / n + z2 / (4 * n * n)) ** 0.5)
    return (ctr - mar) / den


HIGH_PX = 0.75           # au-dessus de ce prix d'entrée: gain max limité (≈ +15 %), perte max = -100 %
HIGH_PX_FRAC = 0.005     # mise max (part de l'equity) sur ces paris
CLUSTER_FRAC = 0.006     # exposition max (part de l'equity) par sous-jacent ET jour de résolution


def high_px_cap(entry_price: float, stake: float, equity: float) -> float:
    """Plafonne la mise des achats à prix élevé (profil de gain asymétrique défavorable)."""
    if entry_price is not None and entry_price > HIGH_PX:
        return round(min(stake, HIGH_PX_FRAC * equity), 2)
    return stake


def _res_day(end_ts) -> Optional[str]:
    try:
        if isinstance(end_ts, (int, float)):
            return time.strftime("%Y-%m-%d", time.gmtime(float(end_ts)))
        return str(end_ts)[:10] if end_ts else None
    except Exception:
        return None


def _cell_stats(r: list):
    n = len(r)
    xs = [v / 100.0 for v in r]
    mean = sum(xs) / n
    var = sum((x - mean) ** 2 for x in xs) / (n - 1) if n > 1 else 0.0
    se = (var / n) ** 0.5
    h = n // 2
    m1, m2 = sum(xs[:h]) / max(1, h), sum(xs[h:]) / max(1, n - h)
    return n, mean, se, m1, m2


def discover_niches(state: dict, min_n: int = NICHE_MIN_N) -> dict:
    """{'niches': [...], 'anti': [...], 'n_cells': int}. Seuil de confiance corrigé du nombre de cellules évaluées (Bonferroni, unilatéral 5%)."""
    from statistics import NormalDist
    lab = state.get("niche_lab", {})
    eligible = {c: d for c, d in lab.items() if len(d["r"]) >= min_n}
    m = max(1, len(eligible))
    z = NormalDist().inv_cdf(1.0 - 0.05 / m)
    niches, anti = [], []
    for cell, d in eligible.items():
        n, mean, se, m1, m2 = _cell_stats(d["r"])
        lcb, ucb = mean - z * se, mean + z * se
        row = {"cell": cell, "n": n, "roi": mean, "lcb": lcb, "t": (mean / se if se > 0 else None), "h1": m1, "h2": m2,
               "win": sum(1 for v in d["r"] if v > 0) / n}
        wins = [v for v in d["r"] if v > 0]
        be = (sum(1.0 / (1.0 + v / 100.0) for v in wins) / len(wins)) if wins else None   # prix moyen d'entrée des paris gagnants ≈ taux de rentabilité
        wl95 = wilson_lb(len(wins), n, 1.645)
        wlz = wilson_lb(len(wins), n, z)
        row["wil"], row["be"] = wl95, be
        robust95 = be is not None and wl95 >= be      # le taux de réussite doit dépasser le seuil de rentabilité, même dans le pire cas à 95 %
        robustz = be is not None and wlz > be
        if mean > 0 and m1 > 0 and m2 > 0:
            if n >= 30 and lcb > 0 and robustz:
                row["status"] = "CONFIRMÉE"
                niches.append(row)
            elif row["t"] is not None and row["t"] >= 1.5 and mean >= 0.10 and robust95:
                row["status"] = "CANDIDATE"
                niches.append(row)
        if n >= 20 and ucb < 0 and mean <= -0.15:
            anti.append({**row, "status": "À ÉVITER"})
    niches.sort(key=lambda r: (r["status"] != "CONFIRMÉE", -r["lcb"]))
    anti.sort(key=lambda r: r["roi"])
    return {"niches": niches, "anti": anti, "n_cells": len(eligible), "z": z}


def _match(cells: set, found: Iterable[dict]) -> bool:
    return any(r["cell"] in cells for r in found)


def niche_priority(state: dict, src: str, wspec, feats: dict, found: Optional[dict] = None) -> int:
    """2 = cellule CONFIRMÉE, 1 = CANDIDATE, 0 sinon (sert à ordonner l'exploration, jamais à relever une mise)."""
    found = found or discover_niches(state)
    cells = set(_cells_for(cell_keys(src, wspec), feats))
    if any(r["cell"] in cells and r["status"] == "CONFIRMÉE" for r in found["niches"]):
        return 2
    return 1 if any(r["cell"] in cells for r in found["niches"]) else 0


def in_anti_niche(state: dict, src: str, wspec, feats: dict, found: Optional[dict] = None) -> Optional[str]:
    """Cellule « à éviter » touchée par ce candidat (str) sinon None. Ne s'applique qu'à l'exploration."""
    found = found or discover_niches(state)
    cells = set(_cells_for(cell_keys(src, wspec), feats))
    for r in found["anti"]:
        if r["cell"] in cells:
            return f"{r['cell']} (ROI {r['roi']:+.0%}, n={r['n']})"
    return None


def _live_skill_src(state: dict, src: str, keep: int = 60):
    arr = (state.get("eval") or {}).get(src, [])[-keep:]
    if len(arr) < 5:
        return None, len(arr)
    bs, bm = sum(a[0] for a in arr), sum(a[1] for a in arr)
    return (1 - bs / bm if bm > 0 else None), len(arr)


def evidence_tier(state: dict, family: str, wspec, feats: dict, found: Optional[dict] = None, skill_min_n: int = 25):
    """Palier de preuve d'un candidat du livre principal -> (palier, raison):
       -1 zone « à éviter » (ROI contrefactuel nettement négatif, significatif)  => pas de pari
        0 aucune preuve                                                           => mise minimale (on apprend, on ne s'expose pas)
        1 cellule CANDIDATE, ou skill live positif (n >= skill_min_n)             => mise <= 0,5 % de l'equity
        2 cellule CONFIRMÉE (n >= 30, borne basse > 0, 2 moitiés positives)       => plafond normal du livre principal
    La taille des paris suit la preuve, pas la conviction du modèle."""
    found = found or discover_niches(state)
    cells: set = set()
    for s in ("final", family):
        cells |= set(_cells_for(cell_keys(s, wspec if s == "weather" else None), feats))
    for r in found["anti"]:
        if r["cell"] in cells:
            return -1, f"{r['cell']} (ROI {r['roi']:+.0%}, n={r['n']})"
    tier, why = 0, "aucune preuve"
    for r in found["niches"]:
        if r["cell"] in cells:
            t = 2 if r["status"] == "CONFIRMÉE" else 1
            if t > tier:
                tier, why = t, f"{r['cell']} {r['status']}"
    sk, n = _live_skill_src(state, family)
    if tier < 1 and sk is not None and n >= skill_min_n and sk > 0:
        tier, why = 1, f"skill live {family} {sk:+.1%} (n={n})"
    return tier, why


def info_value(state: dict, src: str, wspec, feats: dict, mk: Optional[dict] = None) -> int:
    """Valeur d'information d'un candidat d'exploration (0 à 2): +1 s'il tombe dans une cellule encore sous-échantillonnée
    (n < NICHE_MIN_N), +1 s'il se règle en <= 3 jours (plus de résolutions par semaine = apprentissage plus rapide)."""
    lab = state.get("niche_lab", {})
    under = any(len((lab.get(c) or {}).get("r", [])) < NICHE_MIN_N for c in _cells_for(cell_keys(src, wspec), feats))
    fast = bool(mk) and (mk.get("days_left") if mk.get("days_left") is not None else 99) <= 3
    return int(under) + int(fast)


def explore_rank(state: dict, c: tuple, pool: dict, scored: dict, found: dict) -> tuple:
    """Clé de tri de l'exploration; c = (edge, mid, src, p, si, ...): niche confirmée > cellule à apprendre/résolution rapide > edge."""
    w = scored[c[1]].get("wspec")
    f = candidate_features(c[2], c[4], pool[c[1]], w)
    return (niche_priority(state, c[2], w, f, found), info_value(state, c[2], w, f, pool[c[1]]), c[0])


def niche_report(state: dict, top: int = 8) -> list:
    """Lignes Markdown: niches détectées, zones à éviter, et edge prédit vs ROI réalisé par famille (paris réels)."""
    found = discover_niches(state)
    out = ["", f"**Niches détectées** (labo contrefactuel, {found['n_cells']} cellules évaluées; ROI par $ au prix d'achat; "
           f"confiance corrigée des tests multiples z={found['z']:.2f}; 2 moitiés chronologiques positives requises)", ""]
    if found["niches"]:
        out += ["| Cellule | n | Réussite | ROI | Borne basse | 1re moitié | 2e moitié | Statut |", "|---|---|---|---|---|---|---|---|"]
        for r in found["niches"][:top]:
            out.append(f"| {r['cell']} | {r['n']} | {r['win']:.0%} | {r['roi']:+.1%} | {r['lcb']:+.1%} | {r['h1']:+.1%} | {r['h2']:+.1%} | {r['status']} |")
    else:
        out.append("Aucune niche ne passe encore les seuils (normal tant que n est faible: il faut ≥15 événements par cellule).")
    if found["anti"]:
        out += ["", "**Zones à éviter** (exploration bloquée):", "", "| Cellule | n | ROI | Statut |", "|---|---|---|---|"]
        for r in found["anti"][:5]:
            out.append(f"| {r['cell']} | {r['n']} | {r['roi']:+.1%} | {r['status']} |")
    # edge prédit vs réalisé (paris réels clos)
    fam = {}
    for c in state.get("closed", []):
        f = fam.setdefault(c.get("family", "generic"), {"n": 0, "e": 0.0, "pnl": 0.0, "cost": 0.0})
        f["n"] += 1; f["e"] += c.get("edge") or 0.0; f["pnl"] += c.get("pnl", 0.0); f["cost"] += c.get("cost", 0.0)
    rows = [(k, v) for k, v in sorted(fam.items()) if v["n"] >= 5 and v["cost"] > 0]
    if rows:
        out += ["", "**Edge prédit vs ROI réalisé** (paris réels; ratio < 0 = le modèle voit un avantage qui n'existe pas):", "",
                "| Famille | n | Edge moyen prédit | ROI réalisé | Ratio |", "|---|---|---|---|---|"]
        for k, v in rows:
            pe, roi = v["e"] / v["n"], v["pnl"] / v["cost"]
            out.append(f"| {k} | {v['n']} | {pe:+.1%} | {roi:+.1%} | {roi / pe if abs(pe) > 1e-9 else float('nan'):+.1f} |")
    return out


# ---------------------------------------------------------------------------
# 4d. Compteurs d'usage de Gemini (pour comparer l'apport de Gemini entre bots)
# ---------------------------------------------------------------------------


def gemini_usage(state: dict, kind: str, verdict: str = "OK", today: Optional[str] = None, n: int = 1) -> None:
    """state['gemini_usage'][jour]['<usage>:<verdict>'] += n   (usages: audit, probs, probs_mkts, postmortem). Conserve 120 jours."""
    day = today or time.strftime("%Y-%m-%d", time.gmtime())
    u = state.setdefault("gemini_usage", {}).setdefault(day, {})
    k = f"{kind}:{verdict}"
    u[k] = u.get(k, 0) + n
    for d in sorted(state["gemini_usage"])[:-120]:
        state["gemini_usage"].pop(d)


# ---------------------------------------------------------------------------
# 4e. Gouvernance adaptative (PROMOTED / ACTIVE / CONTAINED / STOPPED) & ML+Gemini
# ---------------------------------------------------------------------------


def signal_governance(state: dict, family: str, wspec: Optional[dict], feats: dict,
                      found: Optional[dict] = None, profile: Optional[BotProfile] = None,
                      sim_proven: bool = False, now: Optional[float] = None) -> dict:
    """Arbitre chaque candidat: PROMOTED (validé / niche), ACTIVE, CONTAINED (incertain -> petite mise),
    ou STOPPED (anti-niche / quarantaine / signal live ou ROI nettement négatif)."""
    profile = profile or BOT_2_PROFILE
    found = found or discover_niches(state)
    now_ts = time.time() if now is None else now
    q_ok, q_cap, q_why = quarantine_gate(state, family, profile, now_ts)
    if not q_ok:
        return {"state": "STOPPED", "mult": 0.0, "cap": 0.0, "reason": q_why,
                "niche_status": None, "niche_cell": None}

    is_explore = family.startswith("explore_")
    src = family[len("explore_"):] if is_explore else family
    skill_src = "final" if src == "generic" else src
    cells: set = set()
    keys = cell_keys(src, wspec if src == "weather" else None)
    cells |= set(_cells_for(keys, feats))
    if not is_explore:
        cells |= set(_cells_for(["final"], feats))

    for r in found.get("anti", []):
        if r["cell"] in cells:
            return {"state": "STOPPED", "mult": 0.0, "cap": 0.0,
                    "reason": f"anti-niche {r['cell']} ({r['roi']:+.0%}, n={r['n']})",
                    "niche_status": "À ÉVITER", "niche_cell": r["cell"]}

    niche_status, niche_cell = None, None
    for r in found.get("niches", []):
        if r["cell"] in cells:
            if r["status"] == "CONFIRMÉE":
                niche_status, niche_cell = "CONFIRMÉE", r["cell"]
                break
            if niche_status is None:
                niche_status, niche_cell = r["status"], r["cell"]

    sk, n_sk = _live_skill_src(state, skill_src, keep=profile.q_skill_keep)
    n_cl, _, roi_cl = _recent_family_stats(state, family, 0.0, window=30)
    validated = (niche_status == "CONFIRMÉE") or bool(sim_proven)

    if not validated:
        if sk is not None and n_sk >= 25 and sk < -0.15:
            return {"state": "STOPPED", "mult": 0.0, "cap": 0.0,
                    "reason": f"skill {skill_src} {sk:+.1%} < -15% (n={n_sk})",
                    "niche_status": niche_status, "niche_cell": niche_cell}
        if n_cl >= 15 and roi_cl < -0.15:
            return {"state": "STOPPED", "mult": 0.0, "cap": 0.0,
                    "reason": f"ROI {family} {roi_cl:+.1%} < -15% (n={n_cl})",
                    "niche_status": niche_status, "niche_cell": niche_cell}

    if q_cap is not None:
        return {"state": "CONTAINED", "mult": 0.65, "cap": q_cap,
                "reason": q_why or "probation",
                "niche_status": niche_status, "niche_cell": niche_cell}

    if niche_status == "CONFIRMÉE":
        return {"state": "PROMOTED", "mult": 2.0, "cap": None,
                "reason": f"niche CONFIRMÉE {niche_cell}",
                "niche_status": niche_status, "niche_cell": niche_cell}
    if sim_proven:
        return {"state": "PROMOTED", "mult": 1.75, "cap": None,
                "reason": "cellule SIM validée",
                "niche_status": niche_status, "niche_cell": niche_cell}
    if niche_status == "CANDIDATE":
        return {"state": "PROMOTED", "mult": 1.35, "cap": None,
                "reason": f"niche CANDIDATE {niche_cell}",
                "niche_status": niche_status, "niche_cell": niche_cell}
    if sk is not None and n_sk >= 25 and sk >= 0.03 and n_cl >= 10 and roi_cl > 0:
        return {"state": "PROMOTED", "mult": 1.5, "cap": None,
                "reason": f"skill {skill_src} {sk:+.1%} & ROI {roi_cl:+.1%}",
                "niche_status": niche_status, "niche_cell": niche_cell}

    if sk is not None and n_sk >= 10 and -0.15 <= sk < 0.02:
        return {"state": "CONTAINED", "mult": 0.65, "cap": profile.q_probation_stake,
                "reason": f"skill incertain {skill_src} {sk:+.1%} (n={n_sk})",
                "niche_status": niche_status, "niche_cell": niche_cell}
    if n_cl >= 8 and -0.15 <= roi_cl < 0.03:
        return {"state": "CONTAINED", "mult": 0.65, "cap": profile.q_probation_stake,
                "reason": f"ROI mixte {family} {roi_cl:+.1%} (n={n_cl})",
                "niche_status": niche_status, "niche_cell": niche_cell}
    if n_sk < 15 and n_cl < 15:
        return {"state": "CONTAINED", "mult": 0.65, "cap": profile.q_probation_stake,
                "reason": f"échantillon faible (n_sk={n_sk}, n_cl={n_cl})",
                "niche_status": niche_status, "niche_cell": niche_cell}

    return {"state": "ACTIVE", "mult": 1.0, "cap": None, "reason": "active",
            "niche_status": niche_status, "niche_cell": niche_cell}


def ml_gemini_collaboration(srcs: dict, mk_p: float, wspec: Optional[dict] = None,
                            gov: Optional[dict] = None, api_sig: Optional[dict] = None) -> dict:
    """Déclenche une revue conjointe Gemini quand ML diverge du modèle brut/marché, qu'une gouvernance
    est PROMOTED/CONTAINED, ou qu'un signal API lève un drapeau."""
    reasons: list[str] = []
    kind = (wspec or {}).get("kind") or ("weather" if wspec else None)
    ml_p = srcs.get(f"{kind}_ml") if kind else srcs.get("ml")
    raw_p = srcs.get(f"{kind}_raw") if kind else srcs.get("stat")
    ml_raw_gap = None if (ml_p is None or raw_p is None) else round(abs(ml_p - raw_p), 4)
    ml_mkt_gap = None if ml_p is None else round(abs(ml_p - mk_p), 4)

    if ml_raw_gap is not None and ml_raw_gap >= 0.12:
        reasons.append(f"ml_raw_gap={ml_raw_gap:.2f}")
    if ml_mkt_gap is not None and ml_mkt_gap >= 0.15:
        reasons.append(f"ml_mkt_gap={ml_mkt_gap:.2f}")
    if (gov or {}).get("state") in ("CONTAINED", "PROMOTED"):
        reasons.append(f"gov={gov['state']}")
    if (api_sig or {}).get("needs_audit"):
        flags = ",".join((api_sig or {}).get("flags") or ["flag"])
        reasons.append(f"api={flags}")
    return {"force_audit": bool(reasons), "reasons": reasons,
            "ml_raw_gap": ml_raw_gap, "ml_mkt_gap": ml_mkt_gap}


def governance_report(state: dict, now: Optional[float] = None) -> list:
    """Résumé Markdown de l'état de gouvernance des poches observées."""
    fams = sorted({c.get("family") for c in state.get("closed", []) if c.get("family")}
                  | set(state.get("quarantine", {}).keys()))
    if not fams:
        return []
    found = discover_niches(state)
    out = ["", "**Gouvernance des signaux** (PROMOTED / ACTIVE / CONTAINED / STOPPED):", "",
           "| Poche | État | Mult | Raison |", "|---|---|---|---|"]
    for fam in fams:
        g = signal_governance(state, fam, None, {}, found=found, now=now)
        out.append(f"| {fam} | {g['state']} | x{g['mult']:.2f} | {g['reason']} |")
    return out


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
    # Skill gate: plafonne quand le skill live est nettement négatif, jamais de blocage, désactivable
    _bad = {"eval": {"crypto": [[0.30, 0.25]] * 40, "weather": [[0.20, 0.25]] * 40, "equity": [[0.5, 0.25]] * 10}}
    assert skill_gate(_bad, "crypto", BOT_2_PROFILE) == (True, 2.0, skill_gate(_bad, "crypto", BOT_2_PROFILE)[2]) and skill_gate(_bad, "explore_crypto", BOT_2_PROFILE)[1] == 2.0
    assert skill_gate(_bad, "weather", BOT_2_PROFILE)[1] is None            # skill positif
    assert skill_gate(_bad, "equity", BOT_2_PROFILE)[1] is None             # n < 30: rien conclure
    assert skill_gate(_bad, "inconnu", BOT_2_PROFILE)[1] is None            # source sans historique
    assert merge_caps(None, 2.0, 0.5) == 0.5 and merge_caps(None, None) is None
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
    # Compteurs Gemini
    gu = {}
    gemini_usage(gu, "audit", "REJECT", "2026-12-01"); gemini_usage(gu, "audit", "REJECT", "2026-12-01"); gemini_usage(gu, "probs_mkts", "N", "2026-12-01", n=12)
    assert gu["gemini_usage"]["2026-12-01"] == {"audit:REJECT": 2, "probs_mkts:N": 12}
    # Badge
    assert sim_badge("weather_L0", "0.25", 8, 0.40, 1.2, False).startswith("⚡")
    assert sim_badge("weather_L0", "0.05", 8, 0.40, 1.2, False) == ""
    assert sim_badge("final", "0.05", 8, 0.40, 1.2, False) == "" and sim_badge("final", "0.08", 8, 0.40, 1.2, False).startswith("⚡")
    assert sim_badge("final", "0.03", 40, 0.05, 1.5, True) == "✔ VALIDÉ"
    # Quarantaine
    st = {"closed": [], "quarantine": {}}
    P = BOT_2_PROFILE
    for i in range(P.q_min_closed):
        st["closed"].append({"family": "explore_weather", "cost": 2.0, "pnl": -1.0, "ts": 1000.0 + i})
        quarantine_update(st, st["closed"][-1], P, 1000.0 + i, 1000.0)
    ok, cap, why = quarantine_gate(st, "explore_weather", P, 1100.0)
    assert not ok and "QUARANTAINE" in why
    assert quarantine_gate(st, "explore_crypto", P, 1100.0)[0]                      # les autres familles ne sont pas touchées
    ok, cap, why = quarantine_gate(st, "explore_weather", P, 1100.0 + 49 * 3600)
    assert ok and cap == P.q_probation_stake and st["quarantine"]["explore_weather"]["status"] == "PROBATION"
    for i in range(5):                                                               # probation gagnante => réintégration
        st["closed"].append({"family": "explore_weather", "cost": 2.0, "pnl": 1.0, "ts": 2e6 + i})
        quarantine_update(st, st["closed"][-1], P, 2e6 + i, 1000.0)
    assert "explore_weather" not in st["quarantine"]
    # Niches: une cellule gagnante stable est confirmée, une cellule perdante est à éviter, un bruit n'est rien
    import random
    random.seed(7)
    lab = {"niche_lab": {}}
    for i in range(60):
        win = random.random() < 0.62
        niche_record(lab, ["weather", "weather_L0"], niche_features("YES", 0.40, 0.15, 1500, 0.02, 0.5, 0, True), (1 / 0.40 - 1) if win else -1.0, event=f"w{i}")
        lose = random.random() < 0.08
        niche_record(lab, ["crypto"], niche_features("NO", 0.20, 0.06, 300, 0.07, 20), (1 / 0.20 - 1) if lose else -1.0, event=f"c{i}")
    niche_record(lab, ["weather"], niche_features("YES", 0.40, 0.15, 1500, 0.02, 0.5, 0, True), 1.0, event="w0")   # même événement: ignoré
    assert len(lab["niche_lab"]["weather|px.30-.50"]["r"]) == 60 and "weather|dl<1j" in lab["niche_lab"]
    f = discover_niches(lab)
    assert any(r["cell"] == "weather_L0|metar" and r["status"] == "CONFIRMÉE" for r in f["niches"]), f["niches"][:3]
    assert any(r["cell"] == "crypto|NO&px.15-.30" for r in f["anti"])
    feats_w = niche_features("YES", 0.40, 0.15, 1500, 0.02, 0.5, 0, True)
    assert niche_priority(lab, "weather", {"lead": 0, "intraday": True}, feats_w, f) == 2
    assert in_anti_niche(lab, "crypto", None, niche_features("NO", 0.20, 0.06, 300, 0.07, 20), f)
    assert in_anti_niche(lab, "weather", {"lead": 0}, feats_w, f) is None
    assert any("Niches détectées" in l for l in niche_report(lab))
    # Frein d'exploration
    P3 = BOT_2_PROFILE
    stb = {"closed": [{"family": "explore_weather", "pnl": -6.0, "ts": 1000.0 + i} for i in range(10)] + [{"family": "weather", "pnl": -99.0, "ts": 1000.0}]}
    b_ = explore_breaker(stb, P3, 1000.0 + 5 * 86400, 1000.0)
    assert b_["tripped"] and abs(b_["pnl"] + 60.0) < 1e-9 and b_["n"] == 10                    # -60 $ < -5 % de 1000 $; le livre principal n'est pas compté
    assert not explore_breaker(stb, P3, 1000.0 + 5 * 86400, 5000.0)["tripped"]                  # même perte, capital 5000 $: sous le seuil
    assert not explore_breaker(stb, P3, 1000.0 + 45 * 86400, 1000.0)["tripped"]                 # les pertes sortent de la fenêtre: reprise
    # Paliers de preuve
    feats_n = niche_features("NO", 0.20, 0.06, 300, 0.07, 20)
    t, why = evidence_tier(lab, "crypto", None, feats_n, f)
    assert t == -1, (t, why)                                                       # zone à éviter
    t, why = evidence_tier(lab, "weather", {"lead": 0, "intraday": True}, feats_w, f)
    assert t == 2, (t, why)                                                        # niche confirmée
    assert evidence_tier({"niche_lab": {}}, "weather", None, feats_w)[0] == 0      # rien de prouvé
    sk_state = {"niche_lab": {}, "eval": {"crypto": [[0.8, 1.0]] * 30}}
    assert evidence_tier(sk_state, "crypto", None, feats_n)[0] == 1                # skill live positif => palier 1
    sk_state["eval"]["crypto"] = [[1.2, 1.0]] * 30
    assert evidence_tier(sk_state, "crypto", None, feats_n)[0] == 0
    # Info + tri de l'exploration: la niche confirmée passe devant, puis cellule sous-échantillonnée / résolution rapide
    mk_slow = {"days_left": 20, "liq": 1500.0, "spread": 0.02}
    mk_fast = {"days_left": 1, "liq": 1500.0, "spread": 0.02}
    assert info_value({"niche_lab": {}}, "crypto", None, feats_n, mk_fast) == 2 and info_value({"niche_lab": {}}, "crypto", None, feats_n, mk_slow) == 1
    pool_t = {"a": mk_slow, "b": mk_fast}
    sc_t = {"a": {"wspec": None}, "b": {"wspec": None}}
    ra = explore_rank({"niche_lab": {}}, (0.20, "a", "crypto", 0.5, ("NO", 0.2, 0.5, 0.2)), pool_t, sc_t, {"niches": [], "anti": []})
    rb = explore_rank({"niche_lab": {}}, (0.10, "b", "crypto", 0.5, ("NO", 0.2, 0.5, 0.1)), pool_t, sc_t, {"niches": [], "anti": []})
    assert rb > ra                                                                  # résolution rapide devant un edge un peu plus grand
    # Gouvernance adaptative & collaboration ML + Gemini
    gov_stop = signal_governance(lab, "explore_crypto", None, feats_n, found=f, profile=P)
    assert gov_stop["state"] == "STOPPED" and gov_stop["mult"] == 0.0
    gov_bad_sk = signal_governance({"eval": {"crypto": [[0.40, 0.25]] * 30}, "closed": []}, "crypto", None, feats_n, profile=P)
    assert gov_bad_sk["state"] == "STOPPED"
    gov_prom = signal_governance(lab, "weather", {"lead": 0, "intraday": True}, feats_w, found=f, profile=P)
    assert gov_prom["state"] == "PROMOTED" and gov_prom["mult"] == 2.0
    gov_sim = signal_governance({"eval": {}, "closed": []}, "weather", None, feats_w, profile=P, sim_proven=True)
    assert gov_sim["state"] == "PROMOTED" and gov_sim["mult"] == 1.75
    gov_prob = signal_governance({"quarantine": {"explore_equity": {"status": "PROBATION", "left": 3, "since": 0.0}}, "eval": {}, "closed": []}, "explore_equity", None, feats_n, profile=P)
    assert gov_prob["state"] == "CONTAINED" and gov_prob["cap"] == P.q_probation_stake
    gov_imm = signal_governance({"eval": {}, "closed": []}, "equity", None, feats_n, profile=P)
    assert gov_imm["state"] == "CONTAINED" and gov_imm["cap"] == P.q_probation_stake
    col = ml_gemini_collaboration({"weather_raw": 0.40, "weather_ml": 0.60}, 0.45, {"kind": "weather"}, gov=gov_prom, api_sig={"needs_audit": True, "flags": ["high_ens_spread"]})
    assert col["force_audit"] and col["ml_raw_gap"] == 0.20 and any("api=high_ens_spread" in r for r in col["reasons"])
    assert any("Gouvernance des signaux" in l for l in governance_report({"closed": [{"family": "explore_crypto", "cost": 2.0, "pnl": -1.0}] * 20}))
    print("shared_bot_rules: tous les tests passent.")


if __name__ == "__main__":
    selftest()
