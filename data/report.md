## Polymarket paper — 2026-12-18 19:02 UTC

Equity $4,885.53 (départ $5,000, -2.3%) | cash $4,586.13 | 16 paris ouverts | exposition $366.26
Paris clos: 65 | taux de réussite 51% | ROI sur mises -5.6%

**Poids appris:** stat 0%, ml 0%, gemini 0% (le prix garde 100%)
**Skill backtest vs prix (Brier):** {'platt': -0.0053, 'logit': -0.01, 'hgb': -0.0848} sur 368 marchés
**Skill LIVE vs prix (résolutions réelles):** stat: +0.9% (n=118) | ml: +1.2% (n=118) | gemini: -67.2% (n=87) | groq: n=0, trop tôt | openrouter: n=0, trop tôt | weather: -506.1% (n=500) | crypto: +2.1% (n=500) | equity: -57.2% (n=85) | final: +0.0% (n=500) | weather_raw: -506.1% (n=500) | weather_ml: +2.2% (n=500) | crypto_raw: +3.6% (n=220) | crypto_ml: -7.0% (n=220) | equity_raw: n=0, trop tôt | equity_ml: n=0, trop tôt
**Météo:** poids 0% | 372 événements résolus (preuve requise: 25) | biais °C / échelle sigma: RJTT +0.0/x0.82, ZGSZ -0.1/x0.85, VILK -0.3/x1.02, LFPB +0.3/x0.97, KLGA +0.2/x0.86, KHOU +0.4/x0.92, KSEA +0.1/x0.71, MPMG +0.3/x0.78, ZUCK -0.0/x0.87, MMMX +0.1/x0.80, EFHK +0.1/x0.79, KMIA +0.5/x0.86, CYYZ +0.2/x0.76, EPWA +0.5/x0.88, VHHH +0.2/x0.94, ZUUU -0.1/x1.02, LTAC +0.3/x0.99, LLBG -0.0/x1.02, KORD +0.3/x0.85, ZSQD +0.0/x0.92, LEMD -0.3/x1.30, FACT +0.1/x0.80, KAUS +0.4/x0.87, OPKC +0.3/x0.85, KLAX +0.2/x0.78, SAEZ +0.1/x1.00, RKSI +0.3/x0.84, EGLC +0.3/x0.77, EDDM -0.4/x1.07, UUWW +0.1/x0.84, KDAL +0.3/x0.89, NZWN +0.8/x1.06, KDEN -0.1/x0.97, KSFO +0.1/x0.88, EHAM -0.0/x0.75, OEJN +0.4/x0.81, LTFM -0.0/x0.79, ZHHH +0.1/x1.14, RKPK +0.1/x1.25, WMKK +0.4/x0.87, ZSPD +0.4/x1.05, KATL +0.1/x0.89, LIMC +0.5/x0.82, ZBAA +0.6/x0.93, SBGR -0.1/x0.75, ZGGG +0.4/x1.04, RCSS +0.7/x0.93, RPLL +0.2/x1.02, WSSS +0.4/x0.93
**Météo skill par horizon:** lead 0: -506.1% (n=500) | mise autorisée aux horizons [0]
**Paris génériques:** autorisés
**ML familles (apprend puis agit si validé hors échantillon):** weather: ombre (6263 marchés, 11 dates) | crypto: ombre (1188 marchés, 19 dates) | equity: ombre (89 marchés, 3 dates)
**Crypto:** poids 0% | 19 jours d'échéance résolus (preuve requise: 25)
**Actions/indices:** poids 0% | 3 jours d'échéance résolus (preuve requise: 25)
**Niche baserate:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%
**Niche econ:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%

**Livre principal:** 14 clos | réussite 43% | P&L $-237.04 | ROI -52.1%
**Livre exploration:** 51 clos | réussite 53% | P&L $+189.41 | ROI +47.9%
Exploration ouverte: 13 paris, $135.05 exposés
**ROI réalisé par edge d'entrée:** 0.05-0.10: n=13, ROI -5.3% | >=0.10: n=52, ROI -5.8%

**Laboratoire contrefactuel** (1$ par marché résolu, premier instantané, jusqu'au règlement; ✔ VALIDÉ = n≥30, ROI≥3%, t≥1.0; ⚡ SIGNAL = ROI≥15%, n≥5, edge≥0.12)

| Source | Edge ≥ | n | Réussite | ROI | t | |
|---|---|---|---|---|---|---|
| crypto | 0.02 | 96 | 59% | +10.3% | 0.8 |  |
| crypto | 0.03 | 75 | 52% | +10.4% | 0.6 |  |
| crypto | 0.05 | 58 | 48% | +17.9% | 0.9 |  |
| crypto | 0.08 | 35 | 46% | +22.5% | 0.8 | ⚡ SIGNAL (n=35/30, t=0.8/1.0) |
| crypto | 0.12 | 20 | 60% | +43.4% | 1.4 | ⚡ SIGNAL (n=20/30, t=1.4/1.0) |
| crypto | 0.25 | 7 | 43% | +1.2% | 0.0 |  |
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
| gemini | 0.02 | 54 | 63% | +19.0% | 1.0 |  |
| gemini | 0.03 | 53 | 64% | +21.2% | 1.1 | ✔ VALIDÉ |
| gemini | 0.05 | 46 | 61% | +22.5% | 1.0 | ✔ VALIDÉ |
| gemini | 0.08 | 39 | 56% | +19.9% | 0.8 | ⚡ SIGNAL (n=39/30, t=0.8/1.0) |
| gemini | 0.12 | 31 | 48% | +20.7% | 0.6 | ⚡ SIGNAL (n=31/30, t=0.6/1.0) |
| gemini | 0.25 | 22 | 36% | +28.8% | 0.6 | ⚡ SIGNAL (n=22/30, t=0.6/1.0) |
| ml | 0.02 | 56 | 70% | +1.2% | 0.1 |  |
| ml | 0.03 | 42 | 64% | +0.7% | 0.0 |  |
| ml | 0.05 | 24 | 62% | -2.0% | -0.1 |  |
| ml | 0.08 | 10 | 70% | +40.8% | 1.1 | ⚡ SIGNAL (n=10/30, t=1.1/1.0) |
| ml | 0.12 | 7 | 71% | +57.7% | 1.1 | ⚡ SIGNAL (n=7/30, t=1.1/1.0) |
| ml | 0.25 | 1 | 0% | -100.0% | n/a |  |
| stat | 0.02 | 42 | 88% | +7.7% | 1.1 | ✔ VALIDÉ |
| stat | 0.03 | 12 | 75% | +0.3% | 0.0 |  |
| weather_L0 | 0.02 | 87 | 31% | -38.4% | -2.8 |  |
| weather_L0 | 0.03 | 81 | 30% | -37.9% | -2.6 |  |
| weather_L0 | 0.05 | 74 | 28% | -37.1% | -2.3 |  |
| weather_L0 | 0.08 | 66 | 24% | -44.5% | -2.6 |  |
| weather_L0 | 0.12 | 57 | 21% | -45.1% | -2.4 |  |
| weather_L0 | 0.25 | 30 | 13% | -56.7% | -2.4 |  |
| weather_intraday | 0.02 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.03 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.05 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.08 | 16 | 31% | -29.1% | -0.7 |  |
| weather_intraday | 0.12 | 13 | 23% | -32.8% | -0.7 |  |
| weather_intraday | 0.25 | 6 | 17% | +4.2% | 0.0 |  |
| weather | 0.02 | 87 | 31% | -38.4% | -2.8 |  |
| weather | 0.03 | 81 | 30% | -37.9% | -2.6 |  |
| weather | 0.05 | 74 | 28% | -37.1% | -2.3 |  |
| weather | 0.08 | 66 | 24% | -44.5% | -2.6 |  |
| weather | 0.12 | 57 | 21% | -45.1% | -2.4 |  |
| weather | 0.25 | 30 | 13% | -56.7% | -2.4 |  |

**Niches détectées** (labo contrefactuel, 43 cellules évaluées; ROI par $ au prix d'achat; confiance corrigée des tests multiples z=3.05; 2 moitiés chronologiques positives requises)

| Cellule | n | Réussite | ROI | Borne basse | 1re moitié | 2e moitié | Statut |
|---|---|---|---|---|---|---|---|
| crypto|px.50-.70 | 15 | 93% | +54.5% | +18.9% | +66.3% | +44.2% | CANDIDATE |
| ml|NO&px>.70 | 17 | 100% | +17.9% | +8.4% | +16.2% | +19.3% | CANDIDATE |

**Zones à éviter** (exploration bloquée):

| Cellule | n | ROI | Statut |
|---|---|---|---|
| weather|e>.25 | 21 | -85.8% | À ÉVITER |
| weather_L0|e>.25 | 21 | -85.8% | À ÉVITER |
| weather|dl<1j | 34 | -75.0% | À ÉVITER |
| weather|L0 | 34 | -75.0% | À ÉVITER |
| weather_L0|dl<1j | 34 | -75.0% | À ÉVITER |

**Edge prédit vs ROI réalisé** (paris réels; ratio < 0 = le modèle voit un avantage qui n'existe pas):

| Famille | n | Edge moyen prédit | ROI réalisé | Ratio |
|---|---|---|---|---|
| explore_crypto | 30 | +18.2% | +77.4% | +4.3 |
| explore_equity | 9 | +18.2% | -42.9% | -2.4 |
| explore_gemini | 10 | +14.7% | -2.8% | -0.2 |
| weather | 10 | +9.7% | -39.2% | -4.0 |

| Pari | Côté | Mise | Entrée | Valeur | Fin | Commentaire Gemini |
|---|---|---|---|---|---|---|
| Will the average Ornn H100 rental price in December 2026 be above $3.20? | NO | $96.57 | 0.85 | $111.93 | 01-01 | Aucun bogue de données détecté. Les règles et la source de résolution sont claires pour le pari sur l'indice Ornn H100 en décembre 2026. |
| Israel x Iran ceasefire continues through December 31? | YES | $96.57 | 0.79 | $113.18 | 12-31 | Pas d'anomalie de données détectée. Le marché géopolitique est valide et cohérent. |
| Will Avengers: Doomsday be the top grossing movie of 2026? | YES | $38.07 | 0.20 | $1.93 | 01-08 | Aucun bogue de données détecté. Les règles et les sources de résolution sont claires. |
| Will the price of Bitcoin be between $46,000 and $48,000 on December 21? | NO | $15.00 | 0.84 | $11.01 | 12-21 | exploration crypto edge +0.064 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be above $46,000 on December 22? | NO | $11.25 | 0.80 | $7.08 | 12-22 | exploration crypto edge +0.143 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be above $40,000 on December 19? | NO | $11.25 | 0.17 | $0.20 | 12-19 | exploration crypto edge +0.099 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be above $1,300 on December 20? | NO | $9.77 | 0.11 | $0.42 | 12-20 | exploration crypto edge +0.198 |
| Will the price of Bitcoin be above $42,000 on December 20? | NO | $9.77 | 0.15 | $1.15 | 12-20 | exploration crypto edge +0.234 |
| US x Iran effective ceasefire continues through December 15, 2026? | YES | $9.76 | 0.69 | $13.94 | 12-15 | exploration ml edge +0.160 |
| Will the price of Ethereum be above $1,400 on December 19? | NO | $9.75 | 0.84 | $0.03 | 12-19 | exploration crypto edge +0.065 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be above $1,200 on December 22? | NO | $9.75 | 0.20 | $0.43 | 12-22 | exploration crypto edge +0.197 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be above $48,000 on December 21? | NO | $9.75 | 0.91 | $9.48 | 12-21 | exploration crypto edge +0.060 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be between $1,400 and $1,500 on December 22? | NO | $9.75 | 0.80 | $7.73 | 12-22 | exploration crypto edge +0.061 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be above $1,500 on December 21? | NO | $9.75 | 0.89 | $5.07 | 12-21 | exploration crypto edge +0.056 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be between $1,500 and $1,600 on December 23? | NO | $9.75 | 0.89 | $6.83 | 12-23 | exploration crypto edge +0.050 (cellule SIM prouvée, mise x2) |

## Contexte d'analyse (à coller avec le rapport dans Claude)

Consigne: Tu analyses un rapport de paper trading Polymarket (3 bots comparés ou un seul). Règles: (1) échantillons petits: ne conclus rien sur n<30 grappes; (2) les paris d'une même grappe (même sous-jacent, même jour) comptent pour un seul résultat; (3) sépare ce que les changements listés ci-dessous ont pu modifier de ce qui est antérieur; (4) traite les « Alertes automatiques » en premier; (5) ne propose aucun réglage automatique de seuil: suggestions à valider par un humain. Termine par 3 actions priorisées et ce qu'il faudra regarder dans le prochain rapport.

Généré: 2026-12-18 19:02 UTC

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
Dernier cycle (2026-12-18 19:02 UTC): marchés scorés 428/503, génériques 23/23, nouveaux paris principal 0 + exploration 0
Gemini (usage brut): dernier jour avec appels de probabilités 2026-12-11; aujourd'hui {'postmortem:OK': 2}; hier {'audit:REJECT': 1, 'audit:APPROVE': 3, 'postmortem:OK': 3}
Vetos d'exploration en attente de résolution: 6
Familles d'exploration (grappes, 45 j): explore_crypto: keep (n=30 grappes=20 ROI/grappe +52% IC95 unilat [-22%, +127%]); explore_equity: keep (n=9, grappes=9<10); explore_gemini: keep (n=10 grappes=10 ROI/grappe -3% IC95 unilat [-40%, +34%]); explore_ml: keep (n=2, grappes=2<10)
