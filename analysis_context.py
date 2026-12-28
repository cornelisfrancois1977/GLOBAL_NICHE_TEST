"""analysis_context.py — bloc « Contexte d'analyse » ajouté au rapport de chaque bot.

But: quand vous copiez-collez un rapport dans Claude, il reçoit aussi ce qui a changé dans le code, les réglages
actifs, les diagnostics du dernier cycle et des alertes automatiques. Claude n'a ainsi pas à deviner ce qui est nouveau.

  record_cycle(state, **kv)   -> mémorise des diagnostics du cycle courant dans state["diag"]
  build(state, bot_name, flags) -> texte markdown à ajouter à la fin du rapport

Mettre à jour CHANGELOG à chaque livraison (une ligne par changement: date, quoi, variable pour le désactiver).
"""
import time

import family_gate as fg

CHANGELOG = [
    ("2026-12-11", "Coupe/boost des familles d'exploration par GRAPPES (sous-jacent x jour de clôture), pas par pari", "EXPLORE_BANDIT=0"),
    ("2026-12-11", "Anti-niche et quarantaine d'exploration actives par défaut en paper", "EXPLORE_ANTI_NICHE=0, EXPLORE_QUARANTINE=0"),
    ("2026-12-11", "Bot 2: HIST_MAX 40->25 et SCORE_TIMEOUT 90 s (diagnostic: scoring générique vide)", "HIST_MAX, SCORE_TIMEOUT"),
    ("2026-12-11", "Appels Gemini de probabilité désactivables (Bot 3: coupés par défaut); arrêt auto si skill live < -30 % (n>=30)", "GEMINI_PROBS, GEMINI_HARM_SKILL"),
    ("2026-12-11", "Niches: borne de Wilson du taux de réussite vs prix de rentabilité (16/16 ne suffit plus)", "-"),
    ("2026-12-11", "Mise <= 0,5 % de l'equity si prix d'entrée > 0.75; plafond 0,6 % par sous-jacent et jour de résolution", "-"),
    ("2026-12-11", "Livre principal: plus de pari météo si skill météo live < -50 % (n>=100)", "WEATHER_BLOCK_SKILL"),
    ("2026-12-11", "Veto Gemini aussi sur l'exploration (familles listées, défaut: equity)", "EXPLORE_AUDIT=0, EXPLORE_AUDIT_SRCS"),
    ("2026-12-12", "Vetos d'exploration suivis en contrefactuel (veto_results[].explore=True)", "-"),
    ("2026-12-12", "Skill gate: mise plafonnée à la probation si skill live de la source < -15 % (n>=30, fenêtre 100); ne bloque pas, se libère seul", "SKILL_GATE=0"),
]

FLAG_NAMES = ["GEMINI_MODE", "GEMINI_PROBS", "GEMINI_AUDIT", "GEMINI_HARM_SKILL", "EXPLORE_BANDIT", "EXPLORE_ANTI_NICHE",
              "EXPLORE_QUARANTINE", "EXPLORE_BREAKER", "EXPLORE_AUDIT", "EXPLORE_AUDIT_SRCS", "WEATHER_BLOCK_SKILL",
              "HIST_MAX", "SCORE_TIMEOUT", "SKILL_GATE", "GENERIC_ENABLED", "GENERIC_BET", "STRATEGY_VERSION"]

BRIEF = (
    "Tu analyses un rapport de paper trading Polymarket (3 bots comparés ou un seul). Règles: "
    "(1) échantillons petits: ne conclus rien sur n<30 grappes; (2) les paris d'une même grappe (même sous-jacent, même jour) comptent pour un seul résultat; "
    "(3) sépare ce que les changements listés ci-dessous ont pu modifier de ce qui est antérieur; "
    "(4) traite les « Alertes automatiques » en premier; (5) ne propose aucun réglage automatique de seuil: suggestions à valider par un humain. "
    "Termine par 3 actions priorisées et ce qu'il faudra regarder dans le prochain rapport."
)


def record_cycle(state, **kv):
    d = state.setdefault("diag", {})
    d.update(kv)
    d["ts"] = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())


def _probs_days(state):
    u = state.get("gemini_usage") or {}
    days = sorted(u)
    last = next((d for d in reversed(days) if any(k.startswith("probs:") and v for k, v in u[d].items())), None)
    return u, days, last


def _flags_of(state, flags):
    if flags:
        return flags
    return (state.get("diag") or {}).get("flags") or {}


def _alerts(state, flags):
    diag = state.get("diag") or {}
    u, days, _ = _probs_days(state)
    today = time.strftime("%Y-%m-%d", time.gmtime())
    alerts = []
    gi, gs = diag.get("gen_items"), diag.get("gen_scored")
    if gi == 0 and diag.get("raw") == 0:
        alerts.append("Scan générique vide (0 marché lu): GENERIC désactivé dans le workflow (GENERIC=0) ou API Gamma muette. Aucun marché générique -> ni stat, ni ML, ni Gemini-probabilités.")
    elif gi == 0 and "raw" not in diag:
        alerts.append("Aucun marché générique scoré, cause inconnue: cet état date d'un run sans le compteur de scan (ancien code, pas encore redéployé ou pas encore relancé). À réévaluer après le prochain run.")
    elif gi == 0:
        alerts.append(f"Aucun marché générique à scorer ({diag.get('raw')} marchés lus, {diag.get('cands')} candidats tradables après filtres).")
    if gi and not gs:
        alerts.append(f"Scoring générique vide ({gs}/{gi}): aucun marché générique scoré, donc ni stat, ni ML, ni Gemini-probabilités. "
                      "Vérifier les historiques de prix (HIST_MAX, SCORE_TIMEOUT).")
    if flags.get("GEMINI_PROBS") in (False, 0, "0") and u.get(today) and any(k.startswith("probs:") and v for k, v in u[today].items()):
        alerts.append("Des appels de probabilités Gemini ont eu lieu aujourd'hui alors que GEMINI_PROBS=0: variable d'environnement écrasée ou ancienne version déployée.")
    if not diag:
        alerts.append("Aucun diagnostic de cycle dans l'état: le bot tourne sans la version qui enregistre le contexte d'analyse (ancien code déployé ?).")
    for line in fg.summary(state.get("closed", [])):
        if ": cut" in line or ": boost" in line:
            alerts.append("Famille d'exploration " + line)
    ex_v = [v for v in state.get("veto_results", []) if v.get("explore")]
    if len(ex_v) >= 5:
        roi = sum(v["pnl_per_dollar"] for v in ex_v) / len(ex_v)
        alerts.append(f"Vetos d'exploration résolus: n={len(ex_v)}, ROI hypothétique moyen {roi:+.0%} (négatif = le veto a évité des pertes).")
    return alerts


def _bot_lines(state, flags):
    diag = state.get("diag") or {}
    u, days, last_probs = _probs_days(state)
    today = time.strftime("%Y-%m-%d", time.gmtime())
    gi, gs = diag.get("gen_items"), diag.get("gen_scored")
    fam = fg.summary(state.get("closed", []))
    q_map = state.get("quarantine") or {}
    if q_map and fam:
        annotated = []
        for entry in fam:
            fam_name = entry.split(":", 1)[0].strip()
            q_info = q_map.get(fam_name)
            if isinstance(q_info, dict) and q_info.get("status"):
                entry = f"{entry} [{q_info['status']}]"
            annotated.append(entry)
        fam = annotated
    n_open_exv = sum(1 for v in (state.get("vetoes_open") or {}).values() if v.get("explore"))
    L = ["Réglages actifs: " + (", ".join(f"{k}={flags[k]}" for k in FLAG_NAMES if flags.get(k) is not None) or "inconnus (état sans diagnostic)"),
         f"Dernier cycle ({diag.get('ts', 'n/a')}): marchés scorés {diag.get('scored_total', 'n/a')}/{diag.get('pool', 'n/a')}, "
         f"génériques {gs if gs is not None else 'n/a'}/{gi if gi is not None else 'n/a'}, "
         f"nouveaux paris principal {diag.get('opened', 'n/a')} + exploration {diag.get('explored', 'n/a')}",
         f"Gemini (usage brut): dernier jour avec appels de probabilités {last_probs or 'aucun'}; aujourd'hui {u.get(today, {}) or 'rien'}; "
         f"hier {u.get(days[-2], {}) if len(days) > 1 else 'n/a'}",
         f"Vetos d'exploration en attente de résolution: {n_open_exv}",
         "Familles d'exploration (grappes, 45 j): " + ("; ".join(fam) if fam else "aucune")]
    return L


def _head(items_n):
    now = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    L = ["Contexte d'analyse (à coller avec le rapport dans Claude)", "", f"Consigne: {BRIEF}", "", f"Généré: {now}", ""]
    return L


def _changelog():
    return ["Changements livrés (dates de livraison, pas forcément de déploiement):"] + \
           [f"- {d} — {w} [{off}]" for d, w, off in CHANGELOG]


def build(state, bot_name, flags=None):
    """Bloc markdown pour le rapport d'un seul bot."""
    flags = _flags_of(state, flags)
    alerts = _alerts(state, flags)
    L = [""] + ["## " + _head(1)[0]] + _head(1)[1:]
    L += [f"Bot: {bot_name} | version stratégie: {flags.get('STRATEGY_VERSION')}", ""]
    L += ["Alertes automatiques: " + ("aucune" if not alerts else "")] + [f"- {a}" for a in alerts] + [""]
    L += _changelog() + [""] + _bot_lines(state, flags)
    return "\n".join(L) + "\n"


def build_many(items):
    """Bloc texte pour le rapport de comparaison. items = [(libellé, état), ...]. Consigne et changelog une seule fois."""
    L = _head(len(items))
    L += ["Alertes automatiques (à traiter en premier):"]
    any_alert = False
    for label, st in items:
        for a in _alerts(st, _flags_of(st, None)):
            L.append(f"- [{label}] {a}")
            any_alert = True
    if not any_alert:
        L.append("- aucune")
    L += [""] + _changelog() + [""]
    for label, st in items:
        L += [f"{label}:"] + ["  " + x for x in _bot_lines(st, _flags_of(st, None))] + [""]
    return "\n".join(L)
