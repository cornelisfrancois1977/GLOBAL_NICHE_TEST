## Polymarket paper — 2026-12-21 16:01 UTC

Equity $4,889.86 (départ $5,000, -2.2%) | cash $4,588.17 | 17 paris ouverts | exposition $327.96
Paris clos: 70 | taux de réussite 49% | ROI sur mises -9.3%

**Poids appris:** stat 0%, ml 21%, gemini 0% (le prix garde 79%)
**Skill backtest vs prix (Brier):** {'platt': -0.0003, 'logit': 0.0206, 'hgb': -0.06} sur 391 marchés
**Skill LIVE vs prix (résolutions réelles):** stat: +1.6% (n=141) | ml: +1.8% (n=141) | gemini: -65.5% (n=89) | groq: n=0, trop tôt | openrouter: n=0, trop tôt | weather: -392.4% (n=500) | crypto: -7.6% (n=500) | equity: -57.2% (n=85) | final: +0.2% (n=500) | weather_raw: -392.4% (n=500) | weather_ml: +0.4% (n=500) | crypto_raw: +2.7% (n=308) | crypto_ml: -33.0% (n=308) | equity_raw: n=0, trop tôt | equity_ml: n=0, trop tôt
**Météo:** poids 0% | 466 événements résolus (preuve requise: 25) | biais °C / échelle sigma: RJTT +0.1/x0.81, ZGSZ -0.2/x0.86, VILK -0.4/x1.01, LFPB +0.3/x0.90, KLGA +0.2/x0.89, KHOU +0.4/x0.89, KSEA +0.1/x0.69, MPMG +0.2/x0.79, ZUCK -0.0/x0.82, MMMX -0.1/x0.85, EFHK +0.1/x0.73, KMIA +0.4/x0.87, CYYZ +0.3/x0.72, EPWA +0.6/x0.84, VHHH +0.4/x0.97, ZUUU +0.1/x1.08, LTAC +0.5/x0.99, LLBG +0.1/x0.99, KORD +0.3/x0.82, ZSQD +0.0/x0.92, LEMD -0.2/x1.24, FACT +0.0/x0.85, KAUS +0.4/x0.85, OPKC +0.5/x0.89, KLAX +0.2/x0.77, SAEZ +0.3/x1.00, RKSI +0.2/x0.82, EGLC +0.3/x0.73, EDDM -0.6/x1.13, UUWW +0.1/x0.80, KDAL +0.3/x0.86, NZWN +0.9/x1.11, KDEN -0.1/x0.96, KSFO +0.0/x0.92, EHAM +0.0/x0.72, OEJN +0.5/x0.78, LTFM +0.1/x0.78, ZHHH +0.1/x1.07, RKPK +0.1/x1.25, WMKK +0.4/x0.87, ZSPD +0.4/x1.02, KATL +0.2/x0.87, LIMC +0.3/x0.80, ZBAA +0.7/x0.88, SBGR +0.0/x0.84, ZGGG +0.4/x1.04, RCSS +0.6/x0.92, RPLL +0.2/x1.02, WSSS +0.5/x1.03
**Météo skill par horizon:** lead 0: -392.4% (n=500) | mise autorisée aux horizons [0]
**Paris génériques:** autorisés
**ML familles (apprend puis agit si validé hors échantillon):** weather: ombre (7350 marchés, 14 dates) | crypto: ombre (1276 marchés, 21 dates) | equity: ombre (89 marchés, 3 dates)
**Crypto:** poids 0% | 21 jours d'échéance résolus (preuve requise: 25)
**Actions/indices:** poids 0% | 3 jours d'échéance résolus (preuve requise: 25)
**Niche baserate:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%
**Niche econ:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%

**Livre principal:** 14 clos | réussite 43% | P&L $-237.04 | ROI -52.1%
**Livre exploration:** 56 clos | réussite 50% | P&L $+153.15 | ROI +34.4%
Exploration ouverte: 14 paris, $96.75 exposés
**ROI réalisé par edge d'entrée:** 0.05-0.10: n=15, ROI -11.3% | >=0.10: n=55, ROI -8.2%

**Laboratoire contrefactuel** (1$ par marché résolu, premier instantané, jusqu'au règlement; ✔ VALIDÉ = n≥30, ROI≥3%, t≥1.0; ⚡ SIGNAL = ROI≥15%, n≥5, edge≥0.12)

| Source | Edge ≥ | n | Réussite | ROI | t | |
|---|---|---|---|---|---|---|
| crypto | 0.02 | 131 | 57% | -2.2% | -0.2 |  |
| crypto | 0.03 | 109 | 51% | -4.7% | -0.4 |  |
| crypto | 0.05 | 87 | 46% | -3.5% | -0.2 |  |
| crypto | 0.08 | 58 | 40% | -9.4% | -0.5 |  |
| crypto | 0.12 | 35 | 43% | -4.5% | -0.2 |  |
| crypto | 0.25 | 17 | 29% | -38.3% | -1.5 |  |
| equity | 0.02 | 23 | 43% | +19.5% | 0.5 |  |
| equity | 0.03 | 21 | 43% | +24.8% | 0.6 |  |
| equity | 0.05 | 13 | 31% | +2.3% | 0.0 |  |
| equity | 0.08 | 7 | 29% | +8.7% | 0.1 |  |
| equity | 0.12 | 6 | 17% | -80.7% | -4.2 |  |
| equity | 0.25 | 3 | 0% | -100.0% | n/a |  |
| final | 0.02 | 18 | 56% | -0.6% | -0.0 |  |
| final | 0.03 | 15 | 60% | +11.5% | 0.3 |  |
| final | 0.05 | 10 | 50% | +18.3% | 0.3 |  |
| final | 0.08 | 6 | 33% | -47.5% | -1.4 |  |
| final | 0.12 | 3 | 33% | -55.6% | -1.3 |  |
| gemini | 0.02 | 55 | 64% | +19.4% | 1.0 | ✔ VALIDÉ |
| gemini | 0.03 | 54 | 65% | +21.6% | 1.1 | ✔ VALIDÉ |
| gemini | 0.05 | 47 | 62% | +22.9% | 1.1 | ✔ VALIDÉ |
| gemini | 0.08 | 40 | 57% | +20.5% | 0.8 | ⚡ SIGNAL (n=40/30, t=0.8/1.0) |
| gemini | 0.12 | 32 | 50% | +21.4% | 0.7 | ⚡ SIGNAL (n=32/30, t=0.7/1.0) |
| gemini | 0.25 | 23 | 39% | +29.4% | 0.7 | ⚡ SIGNAL (n=23/30, t=0.7/1.0) |
| ml | 0.02 | 63 | 70% | +0.1% | 0.0 |  |
| ml | 0.03 | 47 | 68% | +3.6% | 0.3 |  |
| ml | 0.05 | 28 | 68% | +2.8% | 0.2 |  |
| ml | 0.08 | 11 | 73% | +41.1% | 1.2 | ⚡ SIGNAL (n=11/30, t=1.2/1.0) |
| ml | 0.12 | 8 | 75% | +56.0% | 1.3 | ⚡ SIGNAL (n=8/30, t=1.3/1.0) |
| ml | 0.25 | 1 | 0% | -100.0% | n/a |  |
| stat | 0.02 | 56 | 89% | +8.4% | 1.5 | ✔ VALIDÉ |
| stat | 0.03 | 17 | 82% | +8.4% | 0.6 |  |
| stat | 0.05 | 1 | 100% | +39.9% | n/a |  |
| weather_L0 | 0.02 | 151 | 32% | -33.1% | -2.8 |  |
| weather_L0 | 0.03 | 143 | 31% | -32.4% | -2.6 |  |
| weather_L0 | 0.05 | 126 | 28% | -34.4% | -2.5 |  |
| weather_L0 | 0.08 | 111 | 25% | -36.6% | -2.5 |  |
| weather_L0 | 0.12 | 94 | 22% | -35.1% | -2.0 |  |
| weather_L0 | 0.25 | 46 | 15% | -33.9% | -1.2 |  |
| weather_intraday | 0.02 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.03 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.05 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.08 | 16 | 31% | -29.1% | -0.7 |  |
| weather_intraday | 0.12 | 13 | 23% | -32.8% | -0.7 |  |
| weather_intraday | 0.25 | 6 | 17% | +4.2% | 0.0 |  |
| weather | 0.02 | 151 | 32% | -33.1% | -2.8 |  |
| weather | 0.03 | 143 | 31% | -32.4% | -2.6 |  |
| weather | 0.05 | 126 | 28% | -34.4% | -2.5 |  |
| weather | 0.08 | 111 | 25% | -36.6% | -2.5 |  |
| weather | 0.12 | 94 | 22% | -35.1% | -2.0 |  |
| weather | 0.25 | 46 | 15% | -33.9% | -1.2 |  |

**Niches détectées** (labo contrefactuel, 68 cellules évaluées; ROI par $ au prix d'achat; confiance corrigée des tests multiples z=3.18; 2 moitiés chronologiques positives requises)

| Cellule | n | Réussite | ROI | Borne basse | 1re moitié | 2e moitié | Statut |
|---|---|---|---|---|---|---|---|
| ml|NO&px>.70 | 17 | 100% | +17.9% | +8.0% | +16.2% | +19.3% | CANDIDATE |
| ml|px>.70 | 30 | 97% | +13.0% | -1.0% | +17.7% | +8.3% | CANDIDATE |
| crypto|px.50-.70 | 19 | 84% | +39.9% | -6.7% | +49.0% | +31.7% | CANDIDATE |
| crypto|NO&px.50-.70 | 18 | 83% | +39.7% | -9.5% | +50.0% | +29.3% | CANDIDATE |

**Zones à éviter** (exploration bloquée):

| Cellule | n | ROI | Statut |
|---|---|---|---|
| weather|dl<1j | 60 | -69.0% | À ÉVITER |
| weather|L0 | 60 | -69.0% | À ÉVITER |
| weather_L0|dl<1j | 60 | -69.0% | À ÉVITER |
| weather_L0|L0 | 60 | -69.0% | À ÉVITER |
| weather|liq<500 | 60 | -65.6% | À ÉVITER |

**Edge prédit vs ROI réalisé** (paris réels; ratio < 0 = le modèle voit un avantage qui n'existe pas):

| Famille | n | Edge moyen prédit | ROI réalisé | Ratio |
|---|---|---|---|---|
| explore_crypto | 34 | +17.8% | +53.5% | +3.0 |
| explore_equity | 9 | +18.2% | -42.9% | -2.4 |
| explore_gemini | 10 | +14.7% | -2.8% | -0.2 |
| weather | 10 | +9.7% | -39.2% | -4.0 |

| Pari | Côté | Mise | Entrée | Valeur | Fin | Commentaire Gemini |
|---|---|---|---|---|---|---|
| Will the average Ornn H100 rental price in December 2026 be above $3.20? | NO | $96.57 | 0.85 | $112.50 | 01-01 | Aucun bogue de données détecté. Les règles et la source de résolution sont claires pour le pari sur l'indice Ornn H100 en décembre 2026. |
| Israel x Iran ceasefire continues through December 31? | YES | $96.57 | 0.79 | $114.41 | 12-31 | Pas d'anomalie de données détectée. Le marché géopolitique est valide et cohérent. |
| Will Avengers: Doomsday be the top grossing movie of 2026? | YES | $38.07 | 0.20 | $1.16 | 01-08 | Aucun bogue de données détecté. Les règles et les sources de résolution sont claires. |
| Will the price of Bitcoin be between $46,000 and $48,000 on December 21? | NO | $15.00 | 0.84 | $17.40 | 12-21 | exploration crypto edge +0.064 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be above $46,000 on December 22? | NO | $11.25 | 0.80 | $10.19 | 12-22 | exploration crypto edge +0.143 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be above $1,200 on December 22? | NO | $9.75 | 0.20 | $0.24 | 12-22 | exploration crypto edge +0.197 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be above $48,000 on December 21? | NO | $9.75 | 0.91 | $10.75 | 12-21 | exploration crypto edge +0.060 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be between $1,400 and $1,500 on December 22? | NO | $9.75 | 0.80 | $5.27 | 12-22 | exploration crypto edge +0.061 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be above $1,500 on December 21? | NO | $9.75 | 0.89 | $10.25 | 12-21 | exploration crypto edge +0.056 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be between $1,500 and $1,600 on December 23? | NO | $9.75 | 0.89 | $7.27 | 12-23 | exploration crypto edge +0.050 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be above $1,600 on December 23? | NO | $9.75 | 0.88 | $10.07 | 12-23 | exploration crypto edge +0.074 (cellule SIM prouvée, mise x2) |
| Will Google (GOOGL) close above $285 on December 21? | NO | $2.00 | 0.46 | $0.00 | 12-21 | exploration equity edge +0.170 |
| Will Microsoft (MSFT) close above $450 on December 21? | NO | $2.00 | 0.28 | $0.01 | 12-21 | exploration equity edge +0.147 |
| Will Meta (META) close above $720 on December 21? | NO | $2.00 | 0.44 | $0.37 | 12-21 | exploration equity edge +0.218 |
| Will Tesla (TSLA) close above $390 on December 21? | NO | $2.00 | 0.28 | $0.44 | 12-21 | exploration equity edge +0.145 |

## Contexte d'analyse (à coller avec le rapport dans Claude)

Consigne: Tu analyses un rapport de paper trading Polymarket (3 bots comparés ou un seul). Règles: (1) échantillons petits: ne conclus rien sur n<30 grappes; (2) les paris d'une même grappe (même sous-jacent, même jour) comptent pour un seul résultat; (3) sépare ce que les changements listés ci-dessous ont pu modifier de ce qui est antérieur; (4) traite les « Alertes automatiques » en premier; (5) ne propose aucun réglage automatique de seuil: suggestions à valider par un humain. Termine par 3 actions priorisées et ce qu'il faudra regarder dans le prochain rapport.

Généré: 2026-12-21 16:01 UTC

Bot: bot3_niches_intraday | version stratégie: 2026-12-08-learn1

Alertes automatiques: aucune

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

Réglages actifs: GEMINI_MODE=blend, GEMINI_PROBS=False, GEMINI_AUDIT=True, GEMINI_HARM_SKILL=-0.3, EXPLORE_BANDIT=True, EXPLORE_ANTI_NICHE=True, EXPLORE_QUARANTINE=True, EXPLORE_BREAKER=True, EXPLORE_AUDIT=True, EXPLORE_AUDIT_SRCS={'equity'}, WEATHER_BLOCK_SKILL=-0.15, HIST_MAX=25, GENERIC_ENABLED=True, GENERIC_BET=False, STRATEGY_VERSION=2026-12-08-learn1
Dernier cycle (2026-12-21 16:01 UTC): marchés scorés 480/631, génériques 17/17, nouveaux paris principal 0 + exploration 0
Gemini (usage brut): dernier jour avec appels de probabilités 2026-12-11; aujourd'hui {'audit:APPROVE': 6}; hier {'postmortem:OK': 2}
Vetos d'exploration en attente de résolution: 5
Familles d'exploration (grappes, 45 j): explore_crypto: keep (n=34 grappes=24 ROI/grappe +27% IC95 unilat [-38%, +92%]); explore_equity: keep (n=9, grappes=9<10); explore_gemini: keep (n=10 grappes=10 ROI/grappe -3% IC95 unilat [-40%, +34%]); explore_ml: keep (n=3, grappes=3<10)
