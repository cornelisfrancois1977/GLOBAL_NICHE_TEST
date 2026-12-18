## Polymarket paper — 2026-12-18 13:47 UTC

Equity $4,921.77 (départ $5,000, -1.6%) | cash $4,586.13 | 18 paris ouverts | exposition $396.26
Paris clos: 63 | taux de réussite 52% | ROI sur mises -2.1%

**Poids appris:** stat 0%, ml 0%, gemini 0% (le prix garde 100%)
**Skill backtest vs prix (Brier):** {'platt': -0.0056, 'logit': -0.0079, 'hgb': -0.0855} sur 367 marchés
**Skill LIVE vs prix (résolutions réelles):** stat: +0.8% (n=117) | ml: +1.2% (n=117) | gemini: -67.2% (n=87) | groq: n=0, trop tôt | openrouter: n=0, trop tôt | weather: -489.2% (n=500) | crypto: +1.7% (n=500) | equity: -57.2% (n=85) | final: -0.1% (n=500) | weather_raw: -489.2% (n=500) | weather_ml: +2.3% (n=500) | crypto_raw: +3.9% (n=176) | crypto_ml: -2.5% (n=176) | equity_raw: n=0, trop tôt | equity_ml: n=0, trop tôt
**Météo:** poids 0% | 359 événements résolus (preuve requise: 25) | biais °C / échelle sigma: RJTT +0.0/x0.85, ZGSZ -0.1/x0.88, VILK -0.4/x1.05, LFPB +0.3/x0.97, KLGA +0.2/x0.86, KHOU +0.4/x0.92, KSEA +0.1/x0.71, MPMG +0.3/x0.78, ZUCK +0.0/x0.89, MMMX +0.1/x0.80, EFHK +0.1/x0.79, KMIA +0.5/x0.86, CYYZ +0.2/x0.76, EPWA +0.5/x0.88, VHHH +0.2/x0.94, ZUUU -0.1/x1.06, LTAC +0.3/x0.99, LLBG -0.0/x1.02, KORD +0.3/x0.85, ZSQD +0.0/x0.92, LEMD -0.3/x1.30, FACT +0.1/x0.80, KAUS +0.4/x0.87, OPKC +0.3/x0.85, KLAX +0.2/x0.78, SAEZ +0.1/x1.00, RKSI +0.3/x0.87, EGLC +0.3/x0.77, EDDM -0.4/x1.07, UUWW +0.1/x0.84, KDAL +0.3/x0.89, NZWN +0.8/x1.06, KDEN -0.1/x0.97, KSFO +0.1/x0.88, EHAM -0.0/x0.75, OEJN +0.4/x0.81, LTFM -0.0/x0.79, ZHHH +0.1/x1.18, RKPK +0.0/x1.29, WMKK +0.3/x0.87, ZSPD +0.4/x1.09, KATL +0.1/x0.89, LIMC +0.5/x0.82, ZBAA +0.5/x0.95, SBGR -0.1/x0.75, ZGGG +0.4/x1.04, RCSS +0.6/x0.95, RPLL +0.2/x1.02, WSSS +0.4/x0.96
**Météo skill par horizon:** lead 0: -489.2% (n=500) | mise autorisée aux horizons [0]
**Paris génériques:** autorisés
**ML familles (apprend puis agit si validé hors échantillon):** weather: ombre (6120 marchés, 11 dates) | crypto: ombre (1144 marchés, 18 dates) | equity: ombre (89 marchés, 3 dates)
**Crypto:** poids 0% | 18 jours d'échéance résolus (preuve requise: 25)
**Actions/indices:** poids 0% | 3 jours d'échéance résolus (preuve requise: 25)
**Niche baserate:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%
**Niche econ:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%

**Livre principal:** 14 clos | réussite 43% | P&L $-237.04 | ROI -52.1%
**Livre exploration:** 49 clos | réussite 55% | P&L $+219.41 | ROI +60.1%
Exploration ouverte: 15 paris, $165.05 exposés
**ROI réalisé par edge d'entrée:** 0.05-0.10: n=13, ROI -5.3% | >=0.10: n=50, ROI -0.3%

**Laboratoire contrefactuel** (1$ par marché résolu, premier instantané, jusqu'au règlement; ✔ VALIDÉ = n≥30, ROI≥3%, t≥1.0; ⚡ SIGNAL = ROI≥15%, n≥5, edge≥0.12)

| Source | Edge ≥ | n | Réussite | ROI | t | |
|---|---|---|---|---|---|---|
| crypto | 0.02 | 79 | 57% | +12.6% | 0.8 |  |
| crypto | 0.03 | 61 | 49% | +13.5% | 0.7 |  |
| crypto | 0.05 | 45 | 44% | +24.5% | 0.9 |  |
| crypto | 0.08 | 26 | 46% | +35.6% | 1.0 | ⚡ SIGNAL (n=26/30, t=1.0/1.0) |
| crypto | 0.12 | 12 | 67% | +75.4% | 1.7 | ⚡ SIGNAL (n=12/30, t=1.7/1.0) |
| crypto | 0.25 | 3 | 33% | -21.6% | -0.3 |  |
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
| stat | 0.02 | 41 | 88% | +7.2% | 1.0 | ✔ VALIDÉ |
| stat | 0.03 | 12 | 75% | +0.3% | 0.0 |  |
| weather_L0 | 0.02 | 83 | 28% | -44.5% | -3.2 |  |
| weather_L0 | 0.03 | 78 | 27% | -43.8% | -3.0 |  |
| weather_L0 | 0.05 | 71 | 25% | -43.6% | -2.7 |  |
| weather_L0 | 0.08 | 65 | 23% | -45.4% | -2.7 |  |
| weather_L0 | 0.12 | 57 | 21% | -45.1% | -2.4 |  |
| weather_L0 | 0.25 | 30 | 13% | -56.7% | -2.4 |  |
| weather_intraday | 0.02 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.03 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.05 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.08 | 16 | 31% | -29.1% | -0.7 |  |
| weather_intraday | 0.12 | 13 | 23% | -32.8% | -0.7 |  |
| weather_intraday | 0.25 | 6 | 17% | +4.2% | 0.0 |  |
| weather | 0.02 | 83 | 28% | -44.5% | -3.2 |  |
| weather | 0.03 | 78 | 27% | -43.8% | -3.0 |  |
| weather | 0.05 | 71 | 25% | -43.6% | -2.7 |  |
| weather | 0.08 | 65 | 23% | -45.4% | -2.7 |  |
| weather | 0.12 | 57 | 21% | -45.1% | -2.4 |  |
| weather | 0.25 | 30 | 13% | -56.7% | -2.4 |  |

**Niches détectées** (labo contrefactuel, 38 cellules évaluées; ROI par $ au prix d'achat; confiance corrigée des tests multiples z=3.01; 2 moitiés chronologiques positives requises)

| Cellule | n | Réussite | ROI | Borne basse | 1re moitié | 2e moitié | Statut |
|---|---|---|---|---|---|---|---|
| ml|NO&px>.70 | 17 | 100% | +17.9% | +8.6% | +16.2% | +19.3% | CANDIDATE |

**Zones à éviter** (exploration bloquée):

| Cellule | n | ROI | Statut |
|---|---|---|---|
| weather|dl<1j | 33 | -86.6% | À ÉVITER |
| weather|L0 | 33 | -86.6% | À ÉVITER |
| weather_L0|dl<1j | 33 | -86.6% | À ÉVITER |
| weather_L0|L0 | 33 | -86.6% | À ÉVITER |
| weather|e>.25 | 21 | -85.8% | À ÉVITER |

**Edge prédit vs ROI réalisé** (paris réels; ratio < 0 = le modèle voit un avantage qui n'existe pas):

| Famille | n | Edge moyen prédit | ROI réalisé | Ratio |
|---|---|---|---|---|
| explore_crypto | 28 | +18.3% | +100.5% | +5.5 |
| explore_equity | 9 | +18.2% | -42.9% | -2.4 |
| explore_gemini | 10 | +14.7% | -2.8% | -0.2 |
| weather | 10 | +9.7% | -39.2% | -4.0 |

| Pari | Côté | Mise | Entrée | Valeur | Fin | Commentaire Gemini |
|---|---|---|---|---|---|---|
| Will the average Ornn H100 rental price in December 2026 be above $3.20? | NO | $96.57 | 0.85 | $111.93 | 01-01 | Aucun bogue de données détecté. Les règles et la source de résolution sont claires pour le pari sur l'indice Ornn H100 en décembre 2026. |
| Israel x Iran ceasefire continues through December 31? | YES | $96.57 | 0.79 | $113.18 | 12-31 | Pas d'anomalie de données détectée. Le marché géopolitique est valide et cohérent. |
| Will Avengers: Doomsday be the top grossing movie of 2026? | YES | $38.07 | 0.20 | $1.93 | 01-08 | Aucun bogue de données détecté. Les règles et les sources de résolution sont claires. |
| Will the price of Ethereum be between $1,200 and $1,300 on December 18? | YES | $15.00 | 0.30 | $0.10 | 12-18 | exploration crypto edge +0.182 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be between $40,000 and $42,000 on December 18? | YES | $15.00 | 0.21 | $2.54 | 12-18 | exploration crypto edge +0.148 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be between $46,000 and $48,000 on December 21? | NO | $15.00 | 0.84 | $14.56 | 12-21 | exploration crypto edge +0.064 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be above $46,000 on December 22? | NO | $11.25 | 0.80 | $10.47 | 12-22 | exploration crypto edge +0.143 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be above $40,000 on December 19? | NO | $11.25 | 0.17 | $2.13 | 12-19 | exploration crypto edge +0.099 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be above $1,300 on December 20? | NO | $9.77 | 0.11 | $4.16 | 12-20 | exploration crypto edge +0.198 |
| Will the price of Bitcoin be above $42,000 on December 20? | NO | $9.77 | 0.15 | $10.78 | 12-20 | exploration crypto edge +0.234 |
| US x Iran effective ceasefire continues through December 15, 2026? | YES | $9.76 | 0.69 | $13.90 | 12-15 | exploration ml edge +0.160 |
| Will the price of Ethereum be above $1,400 on December 19? | NO | $9.75 | 0.84 | $3.35 | 12-19 | exploration crypto edge +0.065 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be above $1,200 on December 22? | NO | $9.75 | 0.20 | $1.76 | 12-22 | exploration crypto edge +0.197 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be above $48,000 on December 21? | NO | $9.75 | 0.91 | $10.13 | 12-21 | exploration crypto edge +0.060 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be between $1,400 and $1,500 on December 22? | NO | $9.75 | 0.80 | $6.99 | 12-22 | exploration crypto edge +0.061 (cellule SIM prouvée, mise x2) |

## Contexte d'analyse (à coller avec le rapport dans Claude)

Consigne: Tu analyses un rapport de paper trading Polymarket (3 bots comparés ou un seul). Règles: (1) échantillons petits: ne conclus rien sur n<30 grappes; (2) les paris d'une même grappe (même sous-jacent, même jour) comptent pour un seul résultat; (3) sépare ce que les changements listés ci-dessous ont pu modifier de ce qui est antérieur; (4) traite les « Alertes automatiques » en premier; (5) ne propose aucun réglage automatique de seuil: suggestions à valider par un humain. Termine par 3 actions priorisées et ce qu'il faudra regarder dans le prochain rapport.

Généré: 2026-12-18 13:47 UTC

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
Dernier cycle (2026-12-18 13:47 UTC): marchés scorés 491/662, génériques 21/21, nouveaux paris principal 0 + exploration 0
Gemini (usage brut): dernier jour avec appels de probabilités 2026-12-11; aujourd'hui rien; hier {'audit:APPROVE': 5, 'audit:REJECT': 8, 'postmortem:OK': 2}
Vetos d'exploration en attente de résolution: 6
Familles d'exploration (grappes, 45 j): explore_crypto: keep (n=28 grappes=18 ROI/grappe +69% IC95 unilat [-11%, +149%]); explore_equity: keep (n=9, grappes=9<10); explore_gemini: keep (n=10 grappes=10 ROI/grappe -3% IC95 unilat [-40%, +34%]); explore_ml: keep (n=2, grappes=2<10)
