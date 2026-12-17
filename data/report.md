## Polymarket paper — 2026-12-17 16:01 UTC

Equity $4,894.15 (départ $5,000, -2.1%) | cash $4,516.36 | 21 paris ouverts | exposition $432.33
Paris clos: 60 | taux de réussite 53% | ROI sur mises -6.5%

**Poids appris:** stat 0%, ml 0%, gemini 0% (le prix garde 100%)
**Skill backtest vs prix (Brier):** {'platt': -0.0033, 'logit': -0.0044, 'hgb': -0.0818} sur 361 marchés
**Skill LIVE vs prix (résolutions réelles):** stat: +0.9% (n=111) | ml: +1.0% (n=111) | gemini: -60.7% (n=85) | weather: -409.7% (n=500) | crypto: +2.0% (n=500) | equity: -57.2% (n=85) | final: -0.1% (n=500) | weather_raw: -409.7% (n=500) | weather_ml: -2.8% (n=500) | crypto_raw: +3.8% (n=132) | crypto_ml: +6.4% (n=132) | equity_raw: n=0, trop tôt | equity_ml: n=0, trop tôt
**Météo:** poids 0% | 316 événements résolus (preuve requise: 25) | biais °C / échelle sigma: RJTT +0.0/x0.85, ZGSZ -0.1/x0.89, VILK -0.1/x0.77, LFPB +0.3/x1.00, KLGA +0.1/x0.87, KHOU +0.4/x0.95, KSEA +0.1/x0.73, MPMG +0.3/x0.81, ZUCK +0.0/x0.92, MMMX +0.1/x0.80, EFHK +0.2/x0.78, KMIA +0.5/x0.88, CYYZ +0.2/x0.79, EPWA +0.5/x0.91, VHHH +0.1/x0.94, ZUUU -0.0/x1.07, LTAC +0.2/x1.02, LLBG -0.2/x0.97, KORD +0.3/x0.87, ZSQD +0.0/x0.92, LEMD -0.4/x1.34, FACT +0.0/x0.82, KAUS +0.4/x0.90, OPKC +0.4/x0.87, KLAX +0.2/x0.80, SAEZ +0.2/x0.98, RKSI +0.3/x0.87, EGLC +0.3/x0.79, EDDM -0.3/x1.10, UUWW +0.1/x0.87, KDAL +0.3/x0.92, NZWN +0.7/x1.06, KDEN -0.1/x1.00, KSFO +0.0/x0.88, EHAM -0.0/x0.77, OEJN +0.4/x0.84, LTFM -0.1/x0.80, ZHHH -0.0/x1.17, RKPK +0.0/x1.29, WMKK +0.3/x0.87, ZSPD +0.3/x1.08, KATL +0.1/x0.91, LIMC +0.5/x0.84, ZBAA +0.4/x0.97, SBGR -0.1/x0.77, ZGGG +0.4/x1.04, RCSS +0.6/x0.99, RPLL +0.2/x1.02, WSSS +0.5/x0.97
**Météo skill par horizon:** lead 0: -409.7% (n=500) | mise autorisée aux horizons [0]
**Paris génériques:** autorisés
**ML familles (apprend puis agit si validé hors échantillon):** weather: ombre (5647 marchés, 10 dates) | crypto: ACTIF (1100 marchés, 17 dates) | equity: ombre (89 marchés, 3 dates)
**Crypto:** poids 0% | 17 jours d'échéance résolus (preuve requise: 25)
**Actions/indices:** poids 0% | 3 jours d'échéance résolus (preuve requise: 25)
**Niche baserate:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%
**Niche econ:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%

**Livre principal:** 14 clos | réussite 43% | P&L $-237.04 | ROI -52.1%
**Livre exploration:** 46 clos | réussite 57% | P&L $+185.71 | ROI +56.4%
Exploration ouverte: 18 paris, $201.12 exposés
**ROI réalisé par edge d'entrée:** 0.05-0.10: n=12, ROI -24.1% | >=0.10: n=48, ROI +4.0%

**Laboratoire contrefactuel** (1$ par marché résolu, premier instantané, jusqu'au règlement; ✔ VALIDÉ = n≥30, ROI≥3%, t≥1.0; ⚡ SIGNAL = ROI≥15%, n≥5, edge≥0.12)

| Source | Edge ≥ | n | Réussite | ROI | t | |
|---|---|---|---|---|---|---|
| crypto | 0.02 | 66 | 56% | +17.7% | 1.0 |  |
| crypto | 0.03 | 51 | 47% | +18.5% | 0.8 |  |
| crypto | 0.05 | 37 | 43% | +33.6% | 1.1 | ✔ VALIDÉ |
| crypto | 0.08 | 18 | 44% | +59.1% | 1.2 | ⚡ SIGNAL (n=18/30, t=1.2/1.0) |
| crypto | 0.12 | 5 | 100% | +213.6% | 4.4 | ⚡ SIGNAL (n=5/30, t=4.4/1.0) |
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
| stat | 0.02 | 40 | 88% | +6.9% | 1.0 |  |
| stat | 0.03 | 12 | 75% | +0.3% | 0.0 |  |
| weather_L0 | 0.02 | 59 | 31% | -33.2% | -1.8 |  |
| weather_L0 | 0.03 | 55 | 31% | -30.3% | -1.5 |  |
| weather_L0 | 0.05 | 51 | 29% | -29.9% | -1.4 |  |
| weather_L0 | 0.08 | 46 | 28% | -29.0% | -1.2 |  |
| weather_L0 | 0.12 | 41 | 24% | -30.5% | -1.2 |  |
| weather_L0 | 0.25 | 22 | 18% | -40.9% | -1.3 |  |
| weather_intraday | 0.02 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.03 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.05 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.08 | 16 | 31% | -29.1% | -0.7 |  |
| weather_intraday | 0.12 | 13 | 23% | -32.8% | -0.7 |  |
| weather_intraday | 0.25 | 6 | 17% | +4.2% | 0.0 |  |
| weather | 0.02 | 59 | 31% | -33.2% | -1.8 |  |
| weather | 0.03 | 55 | 31% | -30.3% | -1.5 |  |
| weather | 0.05 | 51 | 29% | -29.9% | -1.4 |  |
| weather | 0.08 | 46 | 28% | -29.0% | -1.2 |  |
| weather | 0.12 | 41 | 24% | -30.5% | -1.2 |  |
| weather | 0.25 | 22 | 18% | -40.9% | -1.3 |  |

**Niches détectées** (labo contrefactuel, 27 cellules évaluées; ROI par $ au prix d'achat; confiance corrigée des tests multiples z=2.90; 2 moitiés chronologiques positives requises)

| Cellule | n | Réussite | ROI | Borne basse | 1re moitié | 2e moitié | Statut |
|---|---|---|---|---|---|---|---|
| crypto|px>.70 | 15 | 100% | +20.7% | +12.2% | +21.0% | +20.4% | CANDIDATE |
| ml|NO&px>.70 | 17 | 100% | +17.9% | +8.9% | +16.2% | +19.3% | CANDIDATE |

**Zones à éviter** (exploration bloquée):

| Cellule | n | ROI | Statut |
|---|---|---|---|
| weather|dl<1j | 20 | -83.7% | À ÉVITER |
| weather|L0 | 20 | -83.7% | À ÉVITER |
| weather_L0|dl<1j | 20 | -83.7% | À ÉVITER |
| weather_L0|L0 | 20 | -83.7% | À ÉVITER |

**Edge prédit vs ROI réalisé** (paris réels; ratio < 0 = le modèle voit un avantage qui n'existe pas):

| Famille | n | Edge moyen prédit | ROI réalisé | Ratio |
|---|---|---|---|---|
| explore_crypto | 25 | +18.6% | +101.8% | +5.5 |
| explore_equity | 9 | +18.2% | -42.9% | -2.4 |
| explore_gemini | 10 | +14.7% | -2.8% | -0.2 |
| weather | 10 | +9.7% | -39.2% | -4.0 |

**Gouvernance des signaux** (PROMOTED / ACTIVE / CONTAINED / STOPPED):

| Poche | État | Mult | Raison |
|---|---|---|---|
| crypto | ACTIVE | x1.00 | active |
| explore_crypto | PROMOTED | x1.50 | skill crypto +15.2% & ROI +101.8% |
| explore_equity | STOPPED | x0.00 | skill equity -57.2% < -15% (n=85) |
| explore_gemini | STOPPED | x0.00 | skill gemini -60.7% < -15% (n=85) |
| explore_ml | CONTAINED | x0.65 | skill incertain ml +0.6% (n=100) |
| generic | CONTAINED | x0.65 | skill incertain final -0.7% (n=100) |
| weather | STOPPED | x0.00 | skill weather -1184.5% < -15% (n=100) |

| Pari | Côté | Mise | Entrée | Valeur | Fin | Commentaire Gemini |
|---|---|---|---|---|---|---|
| Will the average Ornn H100 rental price in December 2026 be above $3.20? | NO | $96.57 | 0.85 | $111.82 | 01-01 | Aucun bogue de données détecté. Les règles et la source de résolution sont claires pour le pari sur l'indice Ornn H100 en décembre 2026. |
| Israel x Iran ceasefire continues through December 31? | YES | $96.57 | 0.79 | $114.41 | 12-31 | Pas d'anomalie de données détectée. Le marché géopolitique est valide et cohérent. |
| Will Avengers: Doomsday be the top grossing movie of 2026? | YES | $38.07 | 0.20 | $2.51 | 01-08 | Aucun bogue de données détecté. Les règles et les sources de résolution sont claires. |
| Will the price of Ethereum be between $1,200 and $1,300 on December 18? | YES | $15.00 | 0.30 | $0.49 | 12-18 | exploration crypto edge +0.182 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be between $40,000 and $42,000 on December 18? | YES | $15.00 | 0.21 | $1.34 | 12-18 | exploration crypto edge +0.148 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be between $44,000 and $46,000 on December 17? | YES | $15.00 | 0.21 | $61.40 | 12-17 | exploration crypto edge +0.082 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be between $46,000 and $48,000 on December 21? | NO | $15.00 | 0.84 | $12.25 | 12-21 | exploration crypto edge +0.064 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be above $46,000 on December 22? | NO | $11.25 | 0.80 | $7.22 | 12-22 | exploration crypto edge +0.143 (cellule SIM prouvée, mise x2) |
| Will the price of Ethereum be between $1,300 and $1,400 on December 17? | YES | $11.25 | 0.57 | $0.20 | 12-17 | exploration crypto edge +0.152 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be above $40,000 on December 19? | NO | $11.25 | 0.17 | $1.73 | 12-19 | exploration crypto edge +0.099 (cellule SIM prouvée, mise x2) |
| Will the price of Bitcoin be above $44,000 on December 17? | NO | $9.82 | 0.38 | $0.16 | 12-17 | exploration crypto edge +0.243 |
| Will the price of Ethereum be above $1,300 on December 20? | NO | $9.77 | 0.11 | $2.63 | 12-20 | exploration crypto edge +0.198 |
| Will the price of Bitcoin be above $42,000 on December 20? | NO | $9.77 | 0.15 | $5.39 | 12-20 | exploration crypto edge +0.234 |
| US x Iran effective ceasefire continues through December 15, 2026? | YES | $9.76 | 0.69 | $13.86 | 12-15 | exploration ml edge +0.160 |
| Will the price of Ethereum be above $1,400 on December 19? | NO | $9.75 | 0.84 | $1.50 | 12-19 | exploration crypto edge +0.065 (cellule SIM prouvée, mise x2) |

## Contexte d'analyse (à coller avec le rapport dans Claude)

Consigne: Tu analyses un rapport de paper trading Polymarket (3 bots comparés ou un seul). Règles: (1) échantillons petits: ne conclus rien sur n<30 grappes; (2) les paris d'une même grappe (même sous-jacent, même jour) comptent pour un seul résultat; (3) sépare ce que les changements listés ci-dessous ont pu modifier de ce qui est antérieur; (4) traite les « Alertes automatiques » en premier; (5) ne propose aucun réglage automatique de seuil: suggestions à valider par un humain. Termine par 3 actions priorisées et ce qu'il faudra regarder dans le prochain rapport.

Généré: 2026-12-17 16:01 UTC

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
Dernier cycle (2026-12-17 16:01 UTC): marchés scorés 495/668, génériques 25/25, nouveaux paris principal 0 + exploration 0
Gemini (usage brut): dernier jour avec appels de probabilités 2026-12-11; aujourd'hui {'audit:REJECT': 1, 'audit:APPROVE': 3}; hier {'audit:APPROVE': 5, 'audit:REJECT': 8, 'postmortem:OK': 2}
Vetos d'exploration en attente de résolution: 6
Familles d'exploration (grappes, 45 j): explore_crypto: keep (n=25 grappes=16 ROI/grappe +73% IC95 unilat [-15%, +161%]); explore_equity: keep (n=9, grappes=9<10); explore_gemini: keep (n=10 grappes=10 ROI/grappe -3% IC95 unilat [-40%, +34%]); explore_ml: keep (n=2, grappes=2<10)
