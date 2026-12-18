#!/usr/bin/env python3
"""compare_bots.py — compare les 3 agents Polymarket, mesure l'apport de Gemini dans chacun et envoie un e-mail.

Entrées (variables d'environnement; chemin de fichier OU URL):
    BOT1_STATE, BOT2_STATE, BOT3_STATE   ex. https://api.github.com/repos/OWNER/REPO/contents/state/polymarket_state.json?ref=main
    GH_TOKEN                             jeton GitHub (lecture) si les dépôts sont privés
    EMAIL_SENDER, EMAIL_PASSWORD, EMAIL_RECIPIENT   (mêmes secrets que les bots; SMTP_HOST / SMTP_PORT pour changer de serveur)
    COMPARE_GEMINI=1 + GEMINI_API_KEY    (optionnel) rédaction d'un résumé par Gemini; GEMINI_MODEL (défaut gemini-flash-latest)

Usage:  python compare_bots.py            envoie l'e-mail
        python compare_bots.py --dry-run  écrit out/compare_email.html sans envoyer
        python compare_bots.py --demo     idem avec des états synthétiques (test)
        python compare_bots.py --selftest
"""
from __future__ import annotations

import argparse
import html as _h
import json
import os
import smtplib
import ssl
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

try:
    import shared_bot_rules as sbr
except Exception:      # le comparateur reste utilisable sans le module commun
    sbr = None

try:
    import analysis_context as ac     # bloc « Contexte d'analyse » (changelog, réglages, alertes) à coller dans Claude
except Exception as _e:
    ac, _AC_ERR = None, str(_e)

BOTS = [("bot1", "Bot 1 · météo/générique", "BOT1_STATE"),
        ("bot2", "Bot 2 · multi-familles", "BOT2_STATE"),
        ("bot3", "Bot 3 · niches/intraday", "BOT3_STATE")]
GEMINI_MIN_VETOES, GEMINI_MIN_SKILL_N = 10, 25
MIN_CLOSED_TO_CONCLUDE = 30


# ---------------------------------------------------------------------------
# Chargement
# ---------------------------------------------------------------------------
def load_state(src: str) -> dict:
    if src.startswith(("http://", "https://")):
        import requests
        headers = {}
        tok = os.environ.get("GH_TOKEN")
        if tok and "github" in src:
            headers = {"Authorization": f"token {tok}", "Accept": "application/vnd.github.raw+json"}
        r = requests.get(src, headers=headers, timeout=45)
        r.raise_for_status()
        return r.json()
    with open(src, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Métriques
# ---------------------------------------------------------------------------
def equity_of(st: dict) -> float:
    return st.get("cash", 0.0) + sum(p.get("shares", 0.0) * p.get("mark", p.get("entry_price", 0.0)) for p in st.get("positions", {}).values())


def _agg(closed: list) -> dict:
    n = len(closed)
    cost = sum(c.get("cost", 0.0) for c in closed)
    pnl = sum(c.get("pnl", 0.0) for c in closed)
    wins = sum(1 for c in closed if c.get("pnl", 0.0) > 0)
    return {"n": n, "pnl": pnl, "cost": cost, "roi": (pnl / cost if cost > 1e-9 else None), "win": (wins / n if n else None)}


def audit_status(c: dict) -> str:
    """APPROVED = audité et non rejeté par Gemini; DEGRADED = Gemini indisponible (mise réduite); NONE = exploration (pas d'audit)."""
    a = c.get("audit")
    if a in ("OK", "APPROVE", "APPROVED"):
        return "APPROVED"
    if str(c.get("family", "")).startswith("explore"):
        return "NONE"
    if str(c.get("why") or "").startswith("(audit Gemini indisponible") or a == "SKIP":
        return "DEGRADED"
    return "APPROVED"


def _curve(st: dict) -> list:
    return [(d, v["equity"]) for d, v in sorted((st.get("skill_log") or {}).items()) if isinstance(v, dict) and v.get("equity")]


def gemini_block(st: dict, closed: list, days: int = 30) -> dict:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    usage = {d: u for d, u in (st.get("gemini_usage") or {}).items() if d >= cutoff}
    tot = Counter()
    for u in usage.values():
        tot.update(u)
    audits = {k.split(":", 1)[1]: v for k, v in tot.items() if k.startswith("audit:")}
    n_calls = sum(v for k, v in tot.items() if k.split(":")[0] in ("audit", "probs", "postmortem") and not k.endswith((":CAP", ":CACHE", ":EMPTY")))
    vet = st.get("veto_results") or []
    ppd = [v["pnl_per_dollar"] for v in vet if "pnl_per_dollar" in v]
    main = [c for c in closed if not str(c.get("family", "")).startswith("explore")]
    avg_stake = (sum(c.get("cost", 0.0) for c in main) / len(main)) if main else 0.0
    by_audit = {}
    for c in closed:
        by_audit.setdefault(audit_status(c), []).append(c)
    sl = (st.get("skill_log") or {})
    last = sl[max(sl)] if sl else {}
    recent_w = [v.get("w", {}).get("gemini") for d, v in sorted(sl.items())[-30:] if isinstance(v, dict)]
    recent_w = [w for w in recent_w if w is not None]
    # Gemini (source) contre le modèle final, sur les paris clos où Gemini a donné une probabilité
    bg = bf = k = 0.0
    for c in closed:
        g, y = (c.get("srcs") or {}).get("gemini"), c.get("outcome")
        if g is None or y not in ("YES", "NO") or c.get("p_final") is None:
            continue
        yy = 1.0 if y == "YES" else 0.0
        bg += (g - yy) ** 2
        bf += (c["p_final"] - yy) ** 2
        k += 1
    return {
        "days_logged": len(usage), "audits": audits, "calls": n_calls, "calls_per_day": (n_calls / len(usage) if usage else None),
        "probs_calls": tot.get("probs:OK", 0) + tot.get("probs:ERR", 0), "probs_cache": tot.get("probs:CACHE", 0), "probs_err": tot.get("probs:ERR", 0),
        "postmortems": sum(v for k_, v in tot.items() if k_.startswith("postmortem:")),
        "veto_n": len(ppd), "veto_mean": (sum(ppd) / len(ppd) if ppd else None),
        "veto_lost_share": (sum(1 for x in ppd if x < 0) / len(ppd) if ppd else None),
        "veto_value": (-sum(ppd) * avg_stake if ppd else None),          # $ évités (>0) ou manqués (<0), au prix de la mise moyenne
        "by_audit": {s: _agg(v) for s, v in by_audit.items()},
        "skill": (last.get("skill") or {}).get("gemini"), "skill_n": (last.get("n") or {}).get("gemini", 0),
        "skill_final": (last.get("skill") or {}).get("final"),
        "weight_now": (last.get("w") or {}).get("gemini"), "weight_avg30": (sum(recent_w) / len(recent_w) if recent_w else None),
        "brier_n": int(k), "brier_gemini": (bg / k if k else None), "brier_final": (bf / k if k else None),
    }



def llm_provider_block(st: dict, closed: list, provider: str, days: int = 30) -> dict:
    """Stats comparables (appels/j, skill vs prix, Brier apparié, audits) pour mistral ou deepseek."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    usage = {d: u for d, u in ((st.get("llm_usage") or {}).get(provider) or {}).items() if d >= cutoff}
    tot = Counter()
    for u in usage.values():
        tot.update(u)
    audits = {k.split(":", 1)[1]: v for k, v in tot.items() if k.startswith("audit:")}
    n_calls = sum(v for k, v in tot.items() if k.split(":")[0] in ("audit", "probs") and not k.endswith((":CAP", ":CACHE", ":EMPTY")))
    sl = st.get("skill_log") or {}
    last = sl[max(sl)] if sl else {}
    bl = bf = k = 0.0
    for c in closed:
        p, y = (c.get("srcs") or {}).get(provider), c.get("outcome")
        if p is None or y not in ("YES", "NO") or c.get("p_final") is None:
            continue
        yy = 1.0 if y == "YES" else 0.0
        bl += (p - yy) ** 2
        bf += (c["p_final"] - yy) ** 2
        k += 1
    return {
        "days_logged": len(usage), "audits": audits, "calls": n_calls,
        "calls_per_day": (n_calls / len(usage) if usage else None),
        "probs_calls": tot.get("probs:OK", 0) + tot.get("probs:ERR", 0),
        "probs_cache": tot.get("probs:CACHE", 0), "probs_err": tot.get("probs:ERR", 0),
        "skill": (last.get("skill") or {}).get(provider),
        "skill_n": (last.get("n") or {}).get(provider, 0),
        "brier_n": int(k), "brier_llm": (bl / k if k else None), "brier_final": (bf / k if k else None),
    }


def gemini_verdict(g: dict) -> list:
    out = []
    if g["veto_n"] >= GEMINI_MIN_VETOES:
        m = g["veto_mean"]
        out.append(("veto utile (les paris bloqués auraient perdu)" if m < -0.10 else
                    "veto coûteux (les paris bloqués auraient gagné)" if m > 0.10 else "veto neutre") + f" — n={g['veto_n']}, ROI hypothétique {m:+.0%}")
    else:
        out.append(f"veto: données insuffisantes (n={g['veto_n']}/{GEMINI_MIN_VETOES})")
    if g["skill"] is not None and g["skill_n"] >= GEMINI_MIN_SKILL_N:
        s = g["skill"]
        out.append(("signal utile" if s > 0.02 else "signal nuisible" if s < -0.02 else "signal neutre") + f" — skill {s:+.1%} vs prix (n={g['skill_n']})")
    else:
        out.append(f"signal: données insuffisantes (n={g['skill_n']}/{GEMINI_MIN_SKILL_N})")
    return out


def analyze(key: str, label: str, st: dict) -> dict:
    closed = st.get("closed", [])
    explore = [c for c in closed if str(c.get("family", "")).startswith("explore")]
    main = [c for c in closed if not str(c.get("family", "")).startswith("explore")]
    fam = {}
    for c in closed:
        fam.setdefault(c.get("family", "generic"), []).append(c)
    curve = _curve(st)
    eq = equity_of(st)
    start = st.get("bankroll0") or (curve[0][1] if curve else eq)
    peak, mdd = 0.0, 0.0
    for _, v in curve:
        peak = max(peak, v)
        mdd = min(mdd, v / peak - 1.0 if peak else 0.0)
    week_ago = (datetime.now(timezone.utc) - timedelta(days=7)).strftime("%Y-%m-%d")
    past = [v for d, v in curve if d <= week_ago]
    pos = st.get("positions", {})
    vers = st.get("versions") or {}
    cur_v = max(vers, key=vers.get) if vers else None
    cur = [x for x in closed if cur_v and x.get("ver") == cur_v]
    old = [x for x in closed if not (cur_v and x.get("ver") == cur_v)]
    by_tier = {}
    for x in closed:
        if x.get("tier") is not None:
            by_tier.setdefault(int(x["tier"]), []).append(x)
    lab = st.get("niche_lab") or {}
    lens = [len(d.get("r", [])) for d in lab.values()]
    by_src: dict = {}
    for cell, d in lab.items():
        src, _, dim = cell.partition("|")
        if dim in ("YES", "NO") and not src.startswith("weather_"):        # un enregistrement = une cellule « côté »; weather_L0/intraday doublonnent weather
            by_src[src] = by_src.get(src, 0) + len(d.get("r", []))
    learn = {"obs": sum(by_src.values()), "by_src": by_src, "cells": len(lens),
             "c15": sum(1 for n in lens if n >= 15), "c30": sum(1 for n in lens if n >= 30)}
    sim_rows = []
    for skey, d in (st.get("sim") or {}).items():
        n = d.get("n", 0)
        if n < 10:
            continue
        mean = d["pnl"] / n
        var = max(0.0, d["sq"] / n - mean * mean) * n / (n - 1)
        t = mean / (var / n) ** 0.5 if var > 0 else None
        src, _, thr = skey.partition("|")
        sim_rows.append({"src": src, "thr": thr, "n": n, "win": d["w"] / n, "roi": mean, "t": t,
                         "ok": n >= 30 and mean >= 0.03 and t is not None and t >= 1.0})
    return {
        "version": cur_v, "version_since": vers.get(cur_v) if cur_v else None, "cur": _agg(cur), "old": _agg(old),
        "by_tier": {t: _agg(v) for t, v in sorted(by_tier.items())}, "learn": learn, "sim": sim_rows,
        "key": key, "label": label, "equity": eq, "start": start, "perf": (eq / start - 1.0 if start else None),
        "week": (eq / past[-1] - 1.0 if past else None), "mdd": mdd if curve else None, "cash": st.get("cash", 0.0),
        "all": _agg(closed), "main": _agg(main), "explore": _agg(explore), "families": {k: _agg(v) for k, v in fam.items()},
        "open_n": len(pos), "open_cost": sum(p.get("cost", 0.0) for p in pos.values()),
        "quarantine": st.get("quarantine") or {}, "curve": curve, "gemini": gemini_block(st, closed), "mistral": llm_provider_block(st, closed, "mistral"), "deepseek": llm_provider_block(st, closed, "deepseek"),
        "skills": {k: (v, ((st.get("skill_log") or {}).get(max(st["skill_log"]), {}).get("n") or {}).get(k, 0))
                   for k, v in (((st.get("skill_log") or {}).get(max(st["skill_log"]), {}).get("skill") or {}).items() if st.get("skill_log") else [])},
        "niches": (sbr.discover_niches(st) if sbr and st.get("niche_lab") else None),
        "breaker": (sbr.explore_breaker(st, {"bot1": sbr.BOT_1_PROFILE, "bot2": sbr.BOT_2_PROFILE, "bot3": sbr.BOT_3_PROFILE}[key], datetime.now(timezone.utc).timestamp(), start) if sbr else None),
    }


# ---------------------------------------------------------------------------
# Texte explicatif (déterministe, sans Gemini)
# ---------------------------------------------------------------------------
def _pct(x, d=1):
    return "n/a" if x is None else f"{x * 100:+.{d}f}%"


def _usd(x):
    return "n/a" if x is None else f"{'-' if x < 0 else ''}${abs(x):,.2f}"


def explain(ms: list) -> list:
    out = []
    ranked = sorted([m for m in ms if m["perf"] is not None], key=lambda m: -m["perf"])
    if ranked:
        out.append("Classement depuis le départ: " + " > ".join(f"{m['label'].split(' · ')[0]} ({_pct(m['perf'])})" for m in ranked) + ".")
    small = [m["label"].split(" · ")[0] for m in ms if m["all"]["n"] < MIN_CLOSED_TO_CONCLUDE]
    if small:
        out.append(f"Prudence: {', '.join(small)} {'a' if len(small) == 1 else 'ont'} moins de {MIN_CLOSED_TO_CONCLUDE} paris clos — l'écart observé peut être du hasard.")
    for m in ms:
        fams = sorted(((k, v) for k, v in m["families"].items() if v["n"] >= 3), key=lambda kv: -kv[1]["pnl"])
        if fams:
            b, w = fams[0], fams[-1]
            name = m['label'].split(' · ')[0]
            if b[1]["pnl"] > 0:
                out.append(f"{name}: gain porté par « {b[0]} » ({_usd(b[1]['pnl'])}, {b[1]['n']} paris)"
                           + (f", frein: « {w[0]} » ({_usd(w[1]['pnl'])})" if w[1]["pnl"] < 0 and w[0] != b[0] else "") + ".")
            else:
                out.append(f"{name}: aucune famille gagnante (n≥3); la moins mauvaise est « {b[0]} » ({_usd(b[1]['pnl'])}), la pire « {w[0]} » ({_usd(w[1]['pnl'])}).")
        ex, ma = m["explore"], m["main"]
        if ex["n"] and ma["n"]:
            out.append(f"{m['label'].split(' · ')[0]}: livre principal {_pct(ma['roi'])} sur {ma['n']} paris; exploration {_pct(ex['roi'])} sur {ex['n']}.")
        if m["quarantine"]:
            out.append(f"{m['label'].split(' · ')[0]}: en quarantaine → " + ", ".join(f"{k} ({v.get('status')})" for k, v in m["quarantine"].items()) + ".")
    for m in ms:
        g = m["gemini"]
        out.append(f"Gemini dans {m['label'].split(' · ')[0]}: " + "; ".join(gemini_verdict(g)) + ".")
    tiers = [(m["label"].split(" · ")[0], m["by_tier"]) for m in ms if len(m["by_tier"]) >= 2]
    for name, bt in tiers:
        lo, hi = bt[min(bt)], bt[max(bt)]
        if lo["n"] >= 5 and hi["n"] >= 5:
            out.append(f"{name}: paliers de preuve — T{min(bt)} {_pct(lo['roi'], 0)} (n={lo['n']}) contre T{max(bt)} {_pct(hi['roi'], 0)} (n={hi['n']}); "
                       + ("les paliers semblent prédictifs." if hi["roi"] is not None and lo["roi"] is not None and hi["roi"] > lo["roi"] else "pas (encore) de lien visible."))
    cp = [(m["label"].split(" · ")[0], m["gemini"]["calls_per_day"]) for m in ms if m["gemini"]["calls_per_day"] is not None]
    if cp:
        out.append("Intensité d'usage de Gemini (appels/jour, 30 j): " + ", ".join(f"{k} {v:.0f}" for k, v in cp) + ".")
    return out


def gemini_narrative(ms: list, bullets: list):
    """Résumé rédigé par Gemini (optionnel). None si désactivé / indisponible."""
    key = os.environ.get("GEMINI_API_KEY")
    if os.environ.get("COMPARE_GEMINI", "0") != "1" or not key:
        return None
    try:
        import requests
        model = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
        compact = [{"bot": m["label"], "perf": m["perf"], "paris_clos": m["all"]["n"], "roi": m["all"]["roi"],
                    "gemini": {k: v for k, v in m["gemini"].items() if k in ("veto_n", "veto_mean", "skill", "skill_n", "calls_per_day", "weight_avg30")}}
                   for m in ms]
        prompt = ("Tu es analyste quantitatif. Rédige en français, en 150 mots maximum et sans jargon inutile, une explication des différences "
                  "entre ces 3 bots de paper trading Polymarket et de l'apport de Gemini. N'invente aucun chiffre, signale les échantillons trop "
                  "petits.\nDonnées: " + json.dumps(compact, ensure_ascii=False) + "\nConstats: " + " | ".join(bullets))
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                          headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                          json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=60)
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"[COMPARE] résumé Gemini indisponible ({e})")
        return None


# ---------------------------------------------------------------------------
# E-mail
# ---------------------------------------------------------------------------
_CSS = ("font-family:-apple-system,Segoe UI,Arial,sans-serif;font-size:14px;color:#1a1a1a")
_TH = "text-align:left;padding:6px 8px;border-bottom:2px solid #ccc;background:#f4f4f4"
_TD = "padding:6px 8px;border-bottom:1px solid #e5e5e5;vertical-align:top"


def _table(headers: list, rows: list) -> str:
    h = "".join(f"<th style='{_TH}'>{_h.escape(str(x))}</th>" for x in headers)
    b = "".join("<tr>" + "".join(f"<td style='{_TD}'>{_h.escape(str(c))}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table style='border-collapse:collapse;width:100%;margin:8px 0 18px'><tr>{h}</tr>{b}</table>"


def _chart(ms: list):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import io
    except Exception:
        return None
    fig, ax = plt.subplots(figsize=(7, 3.2), dpi=110)
    drawn = False
    for m in ms:
        if len(m["curve"]) >= 2:
            base = m["curve"][0][1]
            ax.plot([d for d, _ in m["curve"]], [100.0 * v / base for _, v in m["curve"]], label=m["label"].split(" · ")[0])
            drawn = True
    if not drawn:
        plt.close(fig)
        return None
    ax.axhline(100, color="#999", lw=0.8)
    ax.set_title("Capital (base 100 au premier relevé)")
    ax.legend()
    ax.set_xticks(ax.get_xticks()[::max(1, len(ax.get_xticks()) // 6)])
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=7)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return buf.getvalue()


def build_email(ms: list, today: str, narrative, has_chart: bool, context: str | None = None):
    short = [m["label"].split(" · ")[0] for m in ms]
    bullets = explain(ms)
    perf_rows = [
        ["Capital", *[_usd(m["equity"]) for m in ms]],
        ["Performance depuis le départ", *[_pct(m["perf"]) for m in ms]],
        ["7 derniers jours", *[_pct(m["week"]) for m in ms]],
        ["Pire repli (drawdown)", *[_pct(m["mdd"]) for m in ms]],
        ["Paris clos / réussite", *[f"{m['all']['n']} / {_pct(m['all']['win'], 0).lstrip('+')}" for m in ms]],
        ["P&L réalisé / ROI sur mises", *[f"{_usd(m['all']['pnl'])} / {_pct(m['all']['roi'])}" for m in ms]],
        ["Livre principal (ROI, n)", *[f"{_pct(m['main']['roi'])} ({m['main']['n']})" for m in ms]],
        ["Exploration (ROI, n)", *[f"{_pct(m['explore']['roi'])} ({m['explore']['n']})" for m in ms]],
        ["Positions ouvertes / engagé", *[f"{m['open_n']} / {_usd(m['open_cost'])}" for m in ms]],
        ["Exploration 30 j: P&L / frein", *[("n/a" if not m["breaker"] else f"{_usd(m['breaker']['pnl'])} / limite -{_usd(m['breaker']['limit'])[1:]} — " + ("⛔ EN PAUSE" if m["breaker"]["tripped"] else "ok")) for m in ms]],
    ]
    fams = sorted({f for m in ms for f in m["families"]})
    fam_rows = [[f, *[(f"{_usd(m['families'][f]['pnl'])} · {_pct(m['families'][f]['roi'], 0)} · n={m['families'][f]['n']}" if f in m["families"] else "—") for m in ms]] for f in fams]
    cfg_rows = []
    if sbr:
        profs = [sbr.BOT_1_PROFILE, sbr.BOT_2_PROFILE, sbr.BOT_3_PROFILE]
        cfg_rows = [
            ["Capital de référence", *[f"${p.bankroll:,.0f}" for p in profs]],
            ["Fenêtre d'edge (livre principal)", *[f"{p.min_main_edge:.2f}–{p.max_main_edge:.2f}" for p in profs]],
            ["Mise max principale / exploration", *[f"{p.max_main_frac:.0%} / ${p.max_explore_stake:.0f}" for p in profs]],
            ["Poche météo L0 (edge, mise)", *[f"{p.weather_signal_edge:.2f}–{p.weather_signal_max_edge:.2f}, ${p.weather_signal_stake:.0f}" for p in profs]],
            ["Plafond par sous-jacent", *[f"{p.max_asset_exposure_frac:.0%}" for p in profs]],
        ]
    g_rows = []
    for lab, fn in (
        ("Appels Gemini par jour (30 j)", lambda g: "n/a" if g["calls_per_day"] is None else f"{g['calls_per_day']:.0f}"),
        ("Audits: verdicts (30 j)", lambda g: ", ".join(f"{k} {v}" for k, v in sorted(g["audits"].items())) or "—"),
        ("Probabilités Gemini (appels / en cache / erreurs)", lambda g: f"{g['probs_calls']} / {g['probs_cache']} / {g['probs_err']}"),
        ("Poids de Gemini dans le mélange (moy. 30 j)", lambda g: "n/a" if g["weight_avg30"] is None else f"{g['weight_avg30']:.0%}"),
        ("Skill de Gemini vs prix (n)", lambda g: "n/a" if g["skill"] is None else f"{g['skill']:+.1%} ({g['skill_n']})"),
        ("Skill du modèle final vs prix", lambda g: _pct(g["skill_final"])),
        ("Brier Gemini vs modèle final (paris clos, n)", lambda g: "n/a" if g["brier_n"] == 0 else f"{g['brier_gemini']:.3f} vs {g['brier_final']:.3f} ({g['brier_n']})"),
        ("Vetos résolus / ROI hypothétique", lambda g: "n/a" if g["veto_n"] == 0 else f"{g['veto_n']} / {_pct(g['veto_mean'], 0)}"),
        ("Valeur estimée du veto", lambda g: _usd(g["veto_value"])),
        ("ROI des paris audités / dégradés / exploration", lambda g: " · ".join(f"{s[:4]} {_pct(g['by_audit'][s]['roi'], 0)} (n={g['by_audit'][s]['n']})" for s in ("APPROVED", "DEGRADED", "NONE") if s in g["by_audit"]) or "—"),
    ):
        g_rows.append([lab, *[fn(m["gemini"]) for m in ms]])
    verdict_rows = [[m["label"], " ; ".join(gemini_verdict(m["gemini"]))] for m in ms]
    def _nn(m, key):
        return len((m["niches"] or {}).get(key, [])) if m["niches"] else 0
    learn_rows = [
        ["Observations du labo (par source)", *[(" · ".join(f"{k} {v}" for k, v in sorted(m["learn"]["by_src"].items(), key=lambda kv: -kv[1])[:5]) or "—") for m in ms]],
        ["Cellules suivies / n≥15 / n≥30", *[f"{m['learn']['cells']} / {m['learn']['c15']} / {m['learn']['c30']}" for m in ms]],
        ["Niches détectées / zones à éviter", *[f"{_nn(m, 'niches')} / {_nn(m, 'anti')}" for m in ms]],
        ["Version de stratégie (depuis)", *[f"{m['version'] or 'legacy'} ({m['version_since'] or '—'})" for m in ms]],
        ["Paris clos: version courante / avant (ROI, n)", *[f"{_pct(m['cur']['roi'], 0)} ({m['cur']['n']}) / {_pct(m['old']['roi'], 0)} ({m['old']['n']})" for m in ms]],
        ["ROI par palier de preuve (T0 aucune / T1 candidate / T2 confirmée)", *[" · ".join(f"T{t} {_pct(a['roi'], 0)} (n={a['n']})" for t, a in m["by_tier"].items()) or "—" for m in ms]],
    ]
    srcs = sorted({k for m in ms for k, (v, n) in m["skills"].items() if v is not None})
    skill_rows = [[k, *[("—" if m["skills"].get(k, (None, 0))[0] is None else f"{m['skills'][k][0]:+.1%} (n={m['skills'][k][1]})") for m in ms]] for k in srcs]
    niche_rows = []
    for m in ms:
        nn = m["niches"]
        if nn and nn["niches"]:
            groups = {}
            for r in nn["niches"]:
                groups.setdefault((r["n"], round(r["roi"], 4)), []).append(r)       # même n et même ROI = même échantillon
            for rs in list(groups.values())[:3]:
                r = min(rs, key=lambda x: len(x["cell"]))
                niche_rows.append([m["label"].split(" · ")[0], r["cell"] + (f" (+{len(rs) - 1} équivalentes)" if len(rs) > 1 else ""),
                                   f"{r['n']}", _pct(r["roi"]), _pct(r["lcb"]), r["status"]])
    parts = [f"<div style='{_CSS};max-width:820px'>", f"<h2 style='margin:0 0 4px'>Comparaison des 3 bots Polymarket — {today}</h2>",
             "<p style='color:#666;margin:0 0 14px'>Paper trading. Les écarts sont significatifs seulement avec assez de paris clos.</p>"]
    if narrative:
        parts.append(f"<h3>Résumé (rédigé par Gemini)</h3><p>{_h.escape(narrative)}</p>")
    parts.append("<h3>Ce qui explique les différences</h3><ul>" + "".join(f"<li>{_h.escape(b)}</li>" for b in bullets) + "</ul>")
    if has_chart:
        parts.append("<img src='cid:chart' style='max-width:100%'>")
    parts += ["<h3>Performance</h3>", _table(["Indicateur", *short], perf_rows),
              "<h3>Par famille de marché</h3>", _table(["Famille", *short], fam_rows or [["—", "—", "—", "—"]]),
              "<h3>Apport de Gemini</h3>", _table(["Mesure", *short], g_rows), _table(["Bot", "Verdict"], verdict_rows),
              "<h3>Comparaison LLMs (Gemini vs Mistral 5 vs DeepSeek)</h3>",
              _table(["Bot · LLM", "Skill vs prix (n)", "Brier LLM / final (n)", "Appels/j", "Audits"],
                     [[f"{m['label'].split(' · ')[0]} · {prov.title()}",
                       "—" if m[prov]["skill"] is None else f"{m[prov]['skill']:+.1%} (n={m[prov]['skill_n']})",
                       "—" if m[prov]["brier_n"] == 0 else f"{m[prov]['brier_llm' if prov != 'gemini' else 'brier_gemini']:.3f} / {m[prov]['brier_final']:.3f} (n={m[prov]['brier_n']})",
                       "—" if m[prov]["calls_per_day"] is None else f"{m[prov]['calls_per_day']:.1f}",
                       " · ".join(f"{k}:{v}" for k, v in sorted(m[prov]["audits"].items())) or "—"]
                      for m in ms for prov in ("gemini", "mistral", "deepseek")])]
    sim_tbl = []
    for m in ms:
        rows_ = sorted((r for r in m["sim"] if r["t"] is not None and r["roi"] > 0), key=lambda r: -r["t"])[:4]
        l0 = [r for r in m["sim"] if r["src"] == "weather_L0"]
        for r in rows_ + [x for x in sorted(l0, key=lambda r: -(r["t"] or -9))[:1] if x not in rows_]:
            sim_tbl.append([m["label"].split(" · ")[0], f"{r['src']} | edge ≥ {r['thr']}", r["n"], _pct(r["win"], 0).lstrip("+"), _pct(r["roi"]),
                            "n/a" if r["t"] is None else f"{r['t']:.1f}", "✔ VALIDÉE" if r["ok"] else "à confirmer"])
    anti_tbl = []
    for m in ms:
        for r in ((m["niches"] or {}).get("anti") or [])[:5]:
            anti_tbl.append([m["label"].split(" · ")[0], r["cell"], r["n"], _pct(r["roi"], 0), "signalée (bloque l'exploration seulement si EXPLORE_ANTI_NICHE=1)"])
    if sim_tbl:
        parts += ["<h3>Labo contrefactuel (SIM): meilleures cellules</h3>", _table(["Bot", "Cellule", "n", "Réussite", "ROI/$", "t", "Statut"], sim_tbl)]
    review = [[m["label"].split(" · ")[0], r["cell"], r["n"], _pct(r["roi"], 0), "à couper après revue (≥30 observations, ROI négatif significatif)"]
              for m in ms for r in ((m["niches"] or {}).get("anti") or []) if r["n"] >= 30][:8]
    if review:
        parts += ["<h3>Revue d'exploration: cellules candidates à la coupe</h3>", _table(["Bot", "Cellule", "n", "ROI", "Recommandation"], review),
                  "<p style='color:#666;font-size:12px'>Rien n'est coupé automatiquement. Pour appliquer la coupe: EXPLORE_ANTI_NICHE=1.</p>"]
    if anti_tbl:
        parts += ["<h3>Zones signalées « à éviter » (exploration non bloquée par défaut)</h3>", _table(["Bot", "Cellule", "n", "ROI", "Effet"], anti_tbl)]
    parts += ["<h3>Progression de l'apprentissage</h3>", _table(["Mesure", *short], learn_rows),
              "<p style='color:#666;font-size:12px;margin-top:-10px'>La mise du livre principal suit la preuve (T0 = mise minimale, T1 ≤ 0,5 % du capital, T2 = plafond normal). "
              "Si T2 ne bat pas T0 une fois n suffisant, les paliers ne prédisent rien et il faut revoir les seuils.</p>"]
    if skill_rows:
        parts += ["<h3>Skill live par source (1 − Brier source / Brier prix; > 0 = bat le marché)</h3>", _table(["Source", *short], skill_rows)]
    if cfg_rows:
        parts += ["<h3>Réglages qui différencient les bots</h3>", _table(["Réglage", *short], cfg_rows)]
    if niche_rows:
        parts += ["<h3>Niches détectées (labo contrefactuel)</h3>", _table(["Bot", "Cellule", "n", "ROI", "Borne basse", "Statut"], niche_rows)]
    parts.append("<p style='color:#888;font-size:12px'>Veto: ROI hypothétique = ce qu'aurait rapporté, par dollar, un pari bloqué par Gemini (négatif = Gemini a évité une perte). "
                 "Skill: 1 − Brier(source)/Brier(prix du marché).</p></div>")
    if context:
        parts.append(f"<div style='{_CSS}'><h3>Contexte d'analyse (à coller avec ce rapport dans Claude)</h3>"
                     f"<pre style='white-space:pre-wrap;font-family:inherit;font-size:12px;background:#f7f7f7;border:1px solid #ddd;padding:10px'>{_h.escape(context)}</pre></div>")
    best = max((m for m in ms if m["perf"] is not None), key=lambda m: m["perf"], default=None)
    subject = f"Comparaison bots Polymarket — {today}" + (f" — en tête: {best['label'].split(' · ')[0]} ({_pct(best['perf'])})" if best else "")
    plain = subject + "\n\n" + "\n".join("- " + b for b in bullets) + ("\n\n" + narrative if narrative else "") + ("\n\n" + context if context else "")
    return subject, plain, "".join(parts)


def send_email(subject: str, plain: str, html_body: str, png) -> None:
    sender, pwd, to = os.environ.get("EMAIL_SENDER"), os.environ.get("EMAIL_PASSWORD"), os.environ.get("EMAIL_RECIPIENT")
    if not (sender and pwd and to):
        sys.exit("EMAIL_SENDER / EMAIL_PASSWORD / EMAIL_RECIPIENT manquants.")
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, sender, to
    msg.set_content(plain)
    msg.add_alternative(html_body, subtype="html")
    if png:
        msg.get_payload()[1].add_related(png, "image", "png", cid="<chart>")
    with smtplib.SMTP_SSL(os.environ.get("SMTP_HOST", "smtp.gmail.com"), int(os.environ.get("SMTP_PORT", "465")), context=ssl.create_default_context()) as s:
        s.login(sender, pwd)
        s.send_message(msg)


# ---------------------------------------------------------------------------
# Démo / auto-test
# ---------------------------------------------------------------------------
def demo_states() -> dict:
    import random
    rnd = random.Random(5)
    today = datetime.now(timezone.utc)
    out = {}
    for i, (key, _, _) in enumerate(BOTS):
        b0 = 5000.0 if key == "bot3" else 1000.0
        closed, eq = [], b0
        for j in range(60 + 20 * i):
            fam = rnd.choice(["weather", "crypto", "explore_weather", "generic", "niche_econ"] if key != "bot1" else ["weather", "generic", "explore_weather"])
            win = rnd.random() < (0.55 if fam == "weather" else 0.42)
            cost = rnd.choice([5.0, 10.0]) if not fam.startswith("explore") else 2.0
            pnl = cost * (1.0 if win else -1.0)
            closed.append({"id": str(j), "q": "Highest temperature in Paris", "ts": today.timestamp() - j * 3600, "closed": (today - timedelta(days=j // 4)).strftime("%Y-%m-%d"), "family": fam, "cost": cost, "pnl": pnl, "outcome": "YES" if win else "NO", "p_final": rnd.uniform(0.3, 0.7),
                           "srcs": {"gemini": rnd.uniform(0.2, 0.8)} if rnd.random() < 0.5 else {}, "why": "ok", "audit": None if fam.startswith("explore") else "OK", "ver": "2026-12-08-learn1" if j > 30 else None,
                           "tier": None if fam.startswith("explore") else rnd.choice([0, 0, 1, 2])})
            eq += pnl
        sl = {(today - timedelta(days=40 - d)).strftime("%Y-%m-%d"): {"equity": b0 + (eq - b0) * d / 40, "skill": {"gemini": 0.02 * (i - 1), "final": 0.01}, "n": {"gemini": 30}, "w": {"gemini": 0.1 + 0.05 * i}} for d in range(41)}
        gu = {(today - timedelta(days=d)).strftime("%Y-%m-%d"): {"audit:OK": 5, "audit:REJECT": 1 + i, "probs:OK": 4, "probs:CACHE": 30, "postmortem:OK": 2} for d in range(20)}
        nl = {}
        if sbr:
            for q in range(40):
                sbr.niche_record(nl, ["weather", "final"], sbr.niche_features("NO", 0.55, 0.1, 1500, 0.02, 2, 0, False), 0.8 if rnd.random() < 0.6 else -1.0, event=f"e{q}")
        out[key] = {"cash": eq, "positions": {}, "closed": closed, "bankroll0": b0, "skill_log": sl, "gemini_usage": gu, **nl,
                    "sim": {"weather_L0|0.12": {"n": 34, "w": 20, "pnl": 5.1, "sq": 60.0}, "final|0.05": {"n": 40, "w": 14, "pnl": -6.0, "sq": 50.0}},
                    "versions": {"2026-12-08-learn1": today.strftime("%Y-%m-%d")},
                    "diag": {"ts": today.strftime("%Y-%m-%d %H:%M UTC"), "scored_total": 285, "pool": 503, "gen_items": 40, "gen_scored": 0 if key == "bot2" else 22,
                             "opened": 0, "explored": 1, "flags": {"GEMINI_PROBS": key != "bot3", "EXPLORE_BANDIT": True, "STRATEGY_VERSION": "2026-12-08-learn1"}},
                    "veto_results": [{"pnl_per_dollar": rnd.choice([-1.0, -1.0, 1.2])} for _ in range(14 + 3 * i)]}
    return out


def analysis_context_text(states: dict) -> str:
    """Texte à coller dans Claude avec le rapport: consigne, alertes, changements livrés, réglages et diagnostics par bot."""
    if ac is None:
        return f"(contexte d'analyse indisponible: analysis_context.py / family_gate.py / shared_bot_rules.py introuvables à côté de compare_bots.py — {_AC_ERR})"
    try:
        return ac.build_many([(lab, states[k]) for k, lab, _ in BOTS if k in states])
    except Exception as e:
        return f"(contexte d'analyse indisponible: {e})"


def run(states: dict, dry: bool) -> None:
    ms = [analyze(k, lab, states[k]) for k, lab, _ in BOTS if k in states]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    narrative = gemini_narrative(ms, explain(ms))
    png = _chart(ms)
    subject, plain, html_body = build_email(ms, today, narrative, png is not None, analysis_context_text(states))
    if dry:
        os.makedirs("out", exist_ok=True)
        with open("out/compare_email.html", "w", encoding="utf-8") as f:
            f.write(html_body)
        print(f"[DRY-RUN] {subject}\n-> out/compare_email.html")
        print(plain)
        return
    send_email(subject, plain, html_body, png)
    print(f"E-mail envoyé: {subject}")


def selftest() -> None:
    st = demo_states()
    ms = [analyze(k, lab, st[k]) for k, lab, _ in BOTS]
    assert all(m["all"]["n"] > 50 and m["gemini"]["veto_n"] >= 14 and m["gemini"]["calls_per_day"] > 0 for m in ms)
    ctx = analysis_context_text(st)
    subject, plain, html_body = build_email(ms, "2026-12-08", None, False, ctx)
    assert "Contexte d'analyse" in html_body and "Contexte d'analyse" in plain and (ac is None or "Scoring générique vide" in ctx)
    assert "Progression de l'apprentissage" in html_body and ms[0]["learn"]["obs"] > 0 and ms[0]["by_tier"] and "Labo contrefactuel (SIM)" in html_body and ms[0]["sim"]
    assert "Comparaison" in subject and "Apport de Gemini" in html_body and "<table" in html_body and "veto" in plain
    assert audit_status({"family": "explore_weather"}) == "NONE" and audit_status({"family": "weather", "why": "(audit Gemini indisponible - mise réduite 50%)"}) == "DEGRADED"
    assert audit_status({"family": "weather", "why": "ok"}) == "APPROVED"
    assert gemini_verdict({"veto_n": 12, "veto_mean": -0.4, "skill": 0.05, "skill_n": 30})[0].startswith("veto utile")
    assert gemini_verdict({"veto_n": 3, "veto_mean": 0.0, "skill": None, "skill_n": 0})[0].startswith("veto: données insuffisantes")
    print("compare_bots: selftest OK")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.demo:
        run(demo_states(), dry=True)
    else:
        states = {}
        for key, _, env in BOTS:
            src = os.environ.get(env)
            if not src:
                print(f"[COMPARE] {env} absent: {key} ignoré.")
                continue
            try:
                states[key] = load_state(src)
            except Exception as e:
                print(f"[COMPARE] {key}: lecture impossible ({e}).")
        if not states:
            sys.exit("Aucun état lisible (BOT1_STATE / BOT2_STATE / BOT3_STATE).")
        run(states, dry=a.dry_run)
