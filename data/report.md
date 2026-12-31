## Polymarket paper — 2026-12-31 22:01 UTC

Equity $4,890.03 (départ $5,000, -2.2%) | cash $4,654.47 | 3 paris ouverts | exposition $231.21
Paris clos: 86 | taux de réussite 48% | ROI sur mises -11.4%

**Poids appris:** stat 0%, ml 0%, gemini 0% (le prix garde 100%)
**Skill backtest vs prix (Brier):** {'platt': -0.0135, 'logit': 0.012, 'hgb': -0.0293} sur 443 marchés
**Skill LIVE vs prix (résolutions réelles):** stat: -0.5% (n=193) | ml: -0.4% (n=193) | gemini: -51.0% (n=94) | groq: n=0, trop tôt | openrouter: n=0, trop tôt | weather: -257.0% (n=500) | crypto: -20.1% (n=500) | equity: -54.2% (n=120) | final: +0.0% (n=500) | weather_raw: -187.2% (n=500) | weather_ml: -0.9% (n=500) | crypto_raw: -4.6% (n=500) | crypto_ml: -95.7% (n=500) | equity_raw: n=0, trop tôt | equity_ml: n=0, trop tôt
**Météo:** poids 0% | 564 événements résolus (preuve requise: 25) | biais °C / échelle sigma: RJTT +0.0/x0.83, ZGSZ -0.4/x0.85, VILK -0.4/x0.92, LFPB +0.3/x0.86, KLGA +0.2/x0.89, KHOU +0.4/x0.89, KSEA +0.1/x0.69, MPMG +0.2/x0.77, ZUCK -0.1/x0.80, MMMX -0.1/x0.83, EFHK +0.1/x0.70, KMIA +0.4/x0.87, CYYZ +0.3/x0.70, EPWA +0.7/x0.79, VHHH +0.3/x0.94, ZUUU +0.1/x1.08, LTAC +0.4/x1.01, LLBG +0.2/x0.96, KORD +0.3/x0.82, ZSQD +0.0/x0.92, LEMD -0.1/x1.18, FACT +0.1/x0.81, KAUS +0.4/x0.85, OPKC +0.5/x0.84, KLAX +0.2/x0.77, SAEZ +0.3/x0.98, RKSI +0.2/x0.80, EGLC +0.3/x0.68, EDDM -0.5/x1.18, UUWW +0.1/x0.75, KDAL +0.3/x0.86, NZWN +1.2/x1.16, KDEN -0.1/x0.96, KSFO +0.0/x0.92, EHAM +0.0/x0.67, OEJN +0.6/x0.76, LTFM +0.2/x0.72, ZHHH -0.0/x1.09, RKPK +0.1/x1.17, WMKK +0.4/x0.87, ZSPD +0.4/x1.01, KATL +0.2/x0.87, LIMC +0.3/x0.89, ZBAA +1.0/x0.95, SBGR +0.1/x0.82, ZGGG +0.1/x1.19, RCSS +0.8/x0.86, RPLL +0.2/x1.02, WSSS +0.5/x0.96
**Météo skill par horizon:** lead 0: -257.0% (n=500) | mise autorisée aux horizons [0]
**Paris génériques:** bloqués (ml/gemini sans skill LIVE prouvé)
**Crypto:** poids 0% | 31 jours d'échéance résolus (preuve requise: 25)
**Actions/indices:** poids 0% | 4 jours d'échéance résolus (preuve requise: 25)
**Niche baserate:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%
**Niche econ:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%

**Livre principal:** 14 clos | réussite 43% | P&L $-237.04 | ROI -52.1%
**Livre exploration:** 72 clos | réussite 49% | P&L $+122.70 | ROI +22.5%
Exploration ouverte: 0 paris, $0.00 exposés
**ROI réalisé par edge d'entrée:** 0.05-0.10: n=21, ROI -12.8% | >=0.10: n=65, ROI -10.5%

**Laboratoire contrefactuel** (1$ par marché résolu, premier instantané, jusqu'au règlement; ✔ VALIDÉ = n≥30, ROI≥3%, t≥1.0; ⚡ SIGNAL = ROI≥15%, n≥5, edge≥0.12)

| Source | Edge ≥ | n | Réussite | ROI | t | |
|---|---|---|---|---|---|---|
| crypto | 0.02 | 166 | 55% | -11.1% | -1.3 |  |
| crypto | 0.03 | 135 | 49% | -13.6% | -1.3 |  |
| crypto | 0.05 | 107 | 44% | -13.2% | -1.1 |  |
| crypto | 0.08 | 70 | 36% | -20.9% | -1.3 |  |
| crypto | 0.12 | 43 | 40% | -15.6% | -0.8 |  |
| crypto | 0.25 | 22 | 23% | -52.3% | -2.6 |  |
| equity | 0.02 | 36 | 33% | -13.0% | -0.5 |  |
| equity | 0.03 | 34 | 32% | -11.7% | -0.4 |  |
| equity | 0.05 | 25 | 24% | -31.5% | -1.0 |  |
| equity | 0.08 | 19 | 21% | -39.8% | -1.1 |  |
| equity | 0.12 | 11 | 18% | -74.7% | -4.3 |  |
| equity | 0.25 | 4 | 0% | -100.0% | n/a |  |
| final | 0.02 | 18 | 56% | -0.6% | -0.0 |  |
| final | 0.03 | 15 | 60% | +11.5% | 0.3 |  |
| final | 0.05 | 10 | 50% | +18.3% | 0.3 |  |
| final | 0.08 | 6 | 33% | -47.5% | -1.4 |  |
| final | 0.12 | 3 | 33% | -55.6% | -1.3 |  |
| gemini | 0.02 | 57 | 65% | +27.6% | 1.4 | ✔ VALIDÉ |
| gemini | 0.03 | 56 | 66% | +29.9% | 1.5 | ✔ VALIDÉ |
| gemini | 0.05 | 49 | 63% | +32.3% | 1.4 | ✔ VALIDÉ |
| gemini | 0.08 | 42 | 60% | +31.5% | 1.2 | ✔ VALIDÉ |
| gemini | 0.12 | 34 | 53% | +35.0% | 1.1 | ✔ VALIDÉ |
| gemini | 0.25 | 24 | 42% | +46.6% | 1.1 | ⚡ SIGNAL (n=24/30, t=1.1/1.0) |
| ml | 0.02 | 76 | 67% | -4.3% | -0.5 |  |
| ml | 0.03 | 56 | 66% | +0.3% | 0.0 |  |
| ml | 0.05 | 29 | 66% | -0.7% | -0.0 |  |
| ml | 0.08 | 11 | 73% | +41.1% | 1.2 | ⚡ SIGNAL (n=11/30, t=1.2/1.0) |
| ml | 0.12 | 8 | 75% | +56.0% | 1.3 | ⚡ SIGNAL (n=8/30, t=1.3/1.0) |
| ml | 0.25 | 1 | 0% | -100.0% | n/a |  |
| stat | 0.02 | 76 | 84% | +2.4% | 0.4 |  |
| stat | 0.03 | 24 | 71% | -5.9% | -0.5 |  |
| stat | 0.05 | 1 | 100% | +39.9% | n/a |  |
| weather_L0 | 0.02 | 217 | 32% | -31.4% | -3.2 |  |
| weather_L0 | 0.03 | 204 | 30% | -31.4% | -3.0 |  |
| weather_L0 | 0.05 | 182 | 28% | -32.1% | -2.8 |  |
| weather_L0 | 0.08 | 161 | 26% | -32.2% | -2.6 |  |
| weather_L0 | 0.12 | 138 | 22% | -33.9% | -2.4 |  |
| weather_L0 | 0.25 | 72 | 18% | -24.5% | -1.0 |  |
| weather_intraday | 0.02 | 23 | 35% | -32.6% | -1.1 |  |
| weather_intraday | 0.03 | 23 | 35% | -32.6% | -1.1 |  |
| weather_intraday | 0.05 | 23 | 35% | -32.6% | -1.1 |  |
| weather_intraday | 0.08 | 19 | 32% | -34.5% | -1.0 |  |
| weather_intraday | 0.12 | 15 | 20% | -41.7% | -1.0 |  |
| weather_intraday | 0.25 | 8 | 12% | -21.9% | -0.3 |  |
| weather | 0.02 | 217 | 32% | -31.4% | -3.2 |  |
| weather | 0.03 | 204 | 30% | -31.4% | -3.0 |  |
| weather | 0.05 | 182 | 28% | -32.1% | -2.8 |  |
| weather | 0.08 | 161 | 26% | -32.2% | -2.6 |  |
| weather | 0.12 | 138 | 22% | -33.9% | -2.4 |  |
| weather | 0.25 | 72 | 18% | -24.5% | -1.0 |  |

**Niches détectées** (labo contrefactuel, 92 cellules évaluées; ROI par $ au prix d'achat; confiance corrigée des tests multiples z=3.27; 2 moitiés chronologiques positives requises)

Aucune niche ne passe encore les seuils (normal tant que n est faible: il faut ≥15 événements par cellule).

**Zones à éviter** (exploration bloquée):

| Cellule | n | ROI | Statut |
|---|---|---|---|
| weather|spr<.06 | 54 | -58.8% | À ÉVITER |
| weather_L0|spr<.06 | 54 | -58.8% | À ÉVITER |
| weather|e.12-.25 | 46 | -58.6% | À ÉVITER |
| weather_L0|e.12-.25 | 46 | -58.6% | À ÉVITER |

**Edge prédit vs ROI réalisé** (paris réels; ratio < 0 = le modèle voit un avantage qui n'existe pas):

| Famille | n | Edge moyen prédit | ROI réalisé | Ratio |
|---|---|---|---|---|
| explore_crypto | 44 | +16.1% | +36.6% | +2.3 |
| explore_equity | 15 | +18.2% | -60.5% | -3.3 |
| explore_gemini | 10 | +14.7% | -2.8% | -0.2 |
| weather | 10 | +9.7% | -39.2% | -4.0 |

| Pari | Côté | Mise | Entrée | Valeur | Fin | Commentaire Gemini |
|---|---|---|---|---|---|---|
| Will the average Ornn H100 rental price in December 2026 be above $3.20? | NO | $96.57 | 0.85 | $112.72 | 01-01 | Aucun bogue de données détecté. Les règles et la source de résolution sont claires pour le pari sur l'indice Ornn H100 en décembre 2026. |
| Israel x Iran ceasefire continues through December 31? | YES | $96.57 | 0.79 | $122.65 | 12-31 | Pas d'anomalie de données détectée. Le marché géopolitique est valide et cohérent. |
| Will Avengers: Doomsday be the top grossing movie of 2026? | YES | $38.07 | 0.20 | $0.19 | 01-08 | Aucun bogue de données détecté. Les règles et les sources de résolution sont claires. |

## Contexte d'analyse (à coller avec le rapport dans Claude)

Consigne: Tu analyses un rapport de paper trading Polymarket (3 bots comparés ou un seul). Règles: (1) échantillons petits: ne conclus rien sur n<30 grappes; (2) les paris d'une même grappe (même sous-jacent, même jour) comptent pour un seul résultat; (3) sépare ce que les changements listés ci-dessous ont pu modifier de ce qui est antérieur; (4) traite les « Alertes automatiques » en premier; (5) ne propose aucun réglage automatique de seuil: suggestions à valider par un humain. Termine par 3 actions priorisées et ce qu'il faudra regarder dans le prochain rapport.

Généré: 2026-12-31 22:01 UTC

Bot: bot3_niches_intraday | version stratégie: 2026-12-08-learn1

Alertes automatiques: 
- Vetos d'exploration résolus: n=6, ROI hypothétique moyen -42% (négatif = le veto a évité des pertes).

Changements livrés (dates de livraison, pas forcément de déploiement):
- 2026-12-11 — Coupe/boost des familles d'exploration par GRAPPES (sous-jacent x jour de clôture), pas par pari [EXPLORE_BANDIT=0]
- 2026-12-11 — Anti-niche et quarantaine d'exploration actives par défaut en paper [EXPLORE_ANTI_NICHE=0, EXPLORE_QUARANTINE=0]
- 2026-12-11 — Bot 2: HIST_MAX 40->25 et SCORE_TIMEOUT 90 s (diagnostic: scoring générique vide) [HIST_MAX, SCORE_TIMEOUT]
- 2026-12-11 — Appels Gemini de probabilité désactivables (Bot 3: coupés par défaut); arrêt auto si skill live < -30 % (n>=30) [GEMINI_PROBS, GEMINI_HARM_SKILL]
- 2026-12-11 — Niches: borne de Wilson du taux de réussite vs prix de rentabilité (16/16 ne suffit plus) [-]
- 2026-12-11 — Mise <= 0,5 % de l'equity si prix d'entrée > 0.75; plafond 0,6 % par sous-jacent et jour de résolution [-]
- 2026-12-11 — Livre principal: plus de pari météo si skill météo live < -50 % (n>=100) [WEATHER_BLOCK_SKILL]
- 2026-12-11 — Veto Gemini aussi sur l'exploration (familles listées, défaut: equity) [EXPLORE_AUDIT=0, EXPLORE_AUDIT_SRCS]
- 2026-12-12 — Vetos d'exploration suivis en contrefactuel (veto_results[].explore=True) [-]
- 2026-12-12 — Skill gate: mise plafonnée à la probation si skill live de la source < -15 % (n>=30, fenêtre 100); ne bloque pas, se libère seul [SKILL_GATE=0]

Réglages actifs: GEMINI_MODE=shadow, GEMINI_PROBS=False, GEMINI_AUDIT=True, GEMINI_HARM_SKILL=-0.3, EXPLORE_BANDIT=True, EXPLORE_ANTI_NICHE=True, EXPLORE_QUARANTINE=True, EXPLORE_BREAKER=True, EXPLORE_AUDIT=True, EXPLORE_AUDIT_SRCS={'ml', 'crypto', 'gemini', 'equity', 'weather'}, WEATHER_BLOCK_SKILL=-0.15, HIST_MAX=25, GENERIC_ENABLED=True, GENERIC_BET=False, STRATEGY_VERSION=2026-12-08-learn1
Dernier cycle (2026-12-31 22:01 UTC): marchés scorés 335/335, génériques 28/28, nouveaux paris principal 0 + exploration 0
Gemini (usage brut): dernier jour avec appels de probabilités 2026-12-11; aujourd'hui {'audit:REJECT': 1}; hier {'postmortem:OK': 3}
Vetos d'exploration en attente de résolution: 1
Familles d'exploration (grappes, 45 j): explore_crypto: keep (n=44 grappes=30 ROI/grappe +20% IC95 unilat [-32%, +72%]); explore_equity: keep (n=15 grappes=15 ROI/grappe -49% IC95 unilat [-110%, +13%]); explore_gemini: keep (n=10 grappes=10 ROI/grappe -3% IC95 unilat [-40%, +34%]); explore_ml: keep (n=3, grappes=3<10)
