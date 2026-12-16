## Polymarket paper — 2026-12-16 07:02 UTC

Equity $4,945.57 (départ $5,000, -1.1%) | cash $4,622.41 | 9 paris ouverts | exposition $289.81
Paris clos: 58 | taux de réussite 52% | ROI sur mises -11.5%

**Poids appris:** stat 35%, ml 10%, gemini 0% (le prix garde 55%)
**Skill backtest vs prix (Brier):** {'platt': 0.0039, 'logit': 0.0089, 'hgb': -0.0828} sur 355 marchés
**Skill LIVE vs prix (résolutions réelles):** stat: +2.2% (n=105) | ml: +1.9% (n=105) | gemini: -83.3% (n=81) | weather: -413.5% (n=500) | crypto: -1.8% (n=500) | equity: -57.2% (n=85) | final: +0.2% (n=500) | weather_raw: -581304.7% (n=78) | weather_ml: -236.8% (n=78) | crypto_raw: +4.5% (n=88) | crypto_ml: -8.2% (n=88) | equity_raw: n=0, trop tôt | equity_ml: n=0, trop tôt
**Météo:** poids 0% | 258 événements résolus (preuve requise: 25) | biais °C / échelle sigma: RJTT +0.0/x0.90, ZGSZ -0.1/x0.93, VILK -0.1/x0.79, LFPB +0.3/x1.03, KLGA +0.2/x0.79, KHOU +0.4/x1.00, KSEA +0.1/x0.78, MPMG +0.3/x0.83, ZUCK +0.0/x0.96, MMMX +0.1/x0.81, EFHK +0.2/x0.81, KMIA +0.4/x0.89, CYYZ +0.2/x0.81, EPWA +0.3/x0.84, VHHH +0.1/x0.95, ZUUU -0.1/x1.10, LTAC +0.1/x1.00, LLBG -0.0/x0.91, KORD +0.2/x0.91, ZSQD +0.0/x0.92, LEMD -0.5/x1.31, FACT +0.1/x0.84, KAUS +0.3/x0.90, OPKC +0.4/x0.87, KLAX +0.1/x0.85, SAEZ +0.2/x1.01, RKSI +0.3/x0.90, EGLC +0.3/x0.82, EDDM -0.5/x0.99, UUWW +0.1/x0.88, KDAL +0.2/x0.97, NZWN +0.7/x1.11, KDEN -0.2/x0.96, KSFO +0.2/x0.86, EHAM -0.0/x0.78, OEJN +0.4/x0.86, LTFM -0.1/x0.82, ZHHH -0.0/x1.22, RKPK -0.1/x1.36, WMKK +0.2/x0.89, ZSPD +0.4/x1.07, KATL +0.1/x0.91, LIMC +0.5/x0.88, ZBAA +0.4/x1.01, SBGR -0.1/x0.78, ZGGG +0.4/x1.04, RCSS +0.6/x1.03, RPLL +0.2/x1.02, WSSS +0.5/x1.00
**Météo skill par horizon:** lead 0: -413.5% (n=500) | mise autorisée aux horizons [0]
**Paris génériques:** autorisés
**ML familles (apprend puis agit si validé hors échantillon):** weather: ombre (5009 marchés, 8 dates) | crypto: ombre (1056 marchés, 16 dates) | equity: ombre (89 marchés, 3 dates)
**Crypto:** poids 0% | 16 jours d'échéance résolus (preuve requise: 25)
**Actions/indices:** poids 0% | 3 jours d'échéance résolus (preuve requise: 25)
**Niche baserate:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%
**Niche econ:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%

**Livre principal:** 14 clos | réussite 43% | P&L $-237.04 | ROI -52.1%
**Livre exploration:** 44 clos | réussite 55% | P&L $+149.24 | ROI +48.2%
Exploration ouverte: 6 paris, $58.60 exposés
**ROI réalisé par edge d'entrée:** 0.05-0.10: n=12, ROI -24.1% | >=0.10: n=46, ROI -3.6%

**Laboratoire contrefactuel** (1$ par marché résolu, premier instantané, jusqu'au règlement; ✔ VALIDÉ = n≥30, ROI≥3%, t≥1.0; ⚡ SIGNAL = ROI≥15%, n≥5, edge≥0.12)

| Source | Edge ≥ | n | Réussite | ROI | t | |
|---|---|---|---|---|---|---|
| crypto | 0.02 | 53 | 55% | +8.5% | 0.4 |  |
| crypto | 0.03 | 38 | 42% | +5.8% | 0.2 |  |
| crypto | 0.05 | 27 | 33% | +12.6% | 0.3 |  |
| crypto | 0.08 | 9 | 22% | +23.9% | 0.3 | ⚡ SIGNAL (n=9/30, t=0.3/1.0) |
| crypto | 0.12 | 1 | 100% | +325.5% | n/a |  |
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
| gemini | 0.02 | 52 | 62% | +3.3% | 0.2 |  |
| gemini | 0.03 | 51 | 63% | +5.3% | 0.3 |  |
| gemini | 0.05 | 44 | 59% | +4.1% | 0.2 |  |
| gemini | 0.08 | 37 | 54% | -2.1% | -0.1 |  |
| gemini | 0.12 | 29 | 45% | -7.3% | -0.3 |  |
| gemini | 0.25 | 20 | 30% | -11.0% | -0.3 |  |
| ml | 0.02 | 54 | 70% | +3.0% | 0.3 |  |
| ml | 0.03 | 41 | 66% | +3.1% | 0.2 |  |
| ml | 0.05 | 24 | 62% | -2.0% | -0.1 |  |
| ml | 0.08 | 10 | 70% | +40.8% | 1.1 | ⚡ SIGNAL (n=10/30, t=1.1/1.0) |
| ml | 0.12 | 7 | 71% | +57.7% | 1.1 | ⚡ SIGNAL (n=7/30, t=1.1/1.0) |
| ml | 0.25 | 1 | 0% | -100.0% | n/a |  |
| stat | 0.02 | 39 | 90% | +9.6% | 1.4 | ✔ VALIDÉ |
| stat | 0.03 | 11 | 82% | +9.4% | 0.5 |  |
| weather_L0 | 0.02 | 23 | 39% | -22.8% | -0.8 |  |
| weather_L0 | 0.03 | 22 | 41% | -19.3% | -0.6 |  |
| weather_L0 | 0.05 | 21 | 38% | -22.8% | -0.7 |  |
| weather_L0 | 0.08 | 17 | 35% | -22.6% | -0.6 |  |
| weather_L0 | 0.12 | 14 | 29% | -24.6% | -0.5 |  |
| weather_L0 | 0.25 | 7 | 29% | +15.3% | 0.2 | ⚡ SIGNAL (n=7/30, t=0.2/1.0) |
| weather_intraday | 0.02 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.03 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.05 | 20 | 35% | -28.1% | -0.9 |  |
| weather_intraday | 0.08 | 16 | 31% | -29.1% | -0.7 |  |
| weather_intraday | 0.12 | 13 | 23% | -32.8% | -0.7 |  |
| weather_intraday | 0.25 | 6 | 17% | +4.2% | 0.0 |  |
| weather | 0.02 | 23 | 39% | -22.8% | -0.8 |  |
| weather | 0.03 | 22 | 41% | -19.3% | -0.6 |  |
| weather | 0.05 | 21 | 38% | -22.8% | -0.7 |  |
| weather | 0.08 | 17 | 35% | -22.6% | -0.6 |  |
| weather | 0.12 | 14 | 29% | -24.6% | -0.5 |  |
| weather | 0.25 | 7 | 29% | +15.3% | 0.2 | ⚡ SIGNAL (n=7/30, t=0.2/1.0) |

**Niches détectées** (labo contrefactuel, 15 cellules évaluées; ROI par $ au prix d'achat; confiance corrigée des tests multiples z=2.71; 2 moitiés chronologiques positives requises)

| Cellule | n | Réussite | ROI | Borne basse | 1re moitié | 2e moitié | Statut |
|---|---|---|---|---|---|---|---|
| ml|px>.70 | 24 | 100% | +16.2% | +10.0% | +16.5% | +15.9% | CANDIDATE |
| ml|NO&px>.70 | 16 | 100% | +18.6% | +9.9% | +16.2% | +21.0% | CANDIDATE |

**Edge prédit vs ROI réalisé** (paris réels; ratio < 0 = le modèle voit un avantage qui n'existe pas):

| Famille | n | Edge moyen prédit | ROI réalisé | Ratio |
|---|---|---|---|---|
| explore_crypto | 23 | +18.4% | +92.3% | +5.0 |
| explore_equity | 9 | +18.2% | -42.9% | -2.4 |
| explore_gemini | 10 | +14.7% | -2.8% | -0.2 |
| weather | 10 | +9.7% | -39.2% | -4.0 |

**Gouvernance des signaux** (PROMOTED / ACTIVE / CONTAINED / STOPPED):

| Poche | État | Mult | Raison |
|---|---|---|---|
| crypto | CONTAINED | x0.65 | skill incertain crypto +0.3% (n=100) |
| explore_crypto | CONTAINED | x0.65 | skill incertain crypto +0.3% (n=100) |
| explore_equity | STOPPED | x0.00 | skill equity -57.2% < -15% (n=85) |
| explore_gemini | STOPPED | x0.00 | skill gemini -83.3% < -15% (n=81) |
| explore_ml | CONTAINED | x0.65 | skill incertain ml +1.4% (n=100) |
| generic | CONTAINED | x0.65 | skill incertain final -10.7% (n=100) |
| weather | STOPPED | x0.00 | skill weather -814374.3% < -15% (n=100) |

| Pari | Côté | Mise | Entrée | Valeur | Fin | Commentaire Gemini |
|---|---|---|---|---|---|---|
| Will the average Ornn H100 rental price in December 2026 be above $3.20? | NO | $96.57 | 0.85 | $111.37 | 01-01 | Aucun bogue de données détecté. Les règles et la source de résolution sont claires pour le pari sur l'indice Ornn H100 en décembre 2026. |
| Israel x Iran ceasefire continues through December 31? | YES | $96.57 | 0.79 | $110.72 | 12-31 | Pas d'anomalie de données détectée. Le marché géopolitique est valide et cohérent. |
| Will Avengers: Doomsday be the top grossing movie of 2026? | YES | $38.07 | 0.20 | $10.63 | 01-08 | Aucun bogue de données détecté. Les règles et les sources de résolution sont claires. |
| Will the price of Bitcoin be above $44,000 on December 17? | NO | $9.82 | 0.38 | $11.00 | 12-17 | exploration crypto edge +0.243 |
| Will the price of Ethereum be above $1,300 on December 20? | NO | $9.77 | 0.11 | $11.89 | 12-20 | exploration crypto edge +0.198 |
| Will the price of Bitcoin be above $42,000 on December 20? | NO | $9.77 | 0.15 | $14.82 | 12-20 | exploration crypto edge +0.234 |
| Will the price of Ethereum be above $1,400 on December 16? | NO | $9.76 | 0.32 | $17.12 | 12-16 | exploration crypto edge +0.219 |
| US x Iran effective ceasefire continues through December 15, 2026? | YES | $9.76 | 0.69 | $13.33 | 12-15 | exploration ml edge +0.160 |
| Will the price of Bitcoin be above $46,000 on December 16? | NO | $9.72 | 0.38 | $22.29 | 12-16 | exploration crypto edge +0.179 |

## Contexte d'analyse (à coller avec le rapport dans Claude)

Consigne: Tu analyses un rapport de paper trading Polymarket (3 bots comparés ou un seul). Règles: (1) échantillons petits: ne conclus rien sur n<30 grappes; (2) les paris d'une même grappe (même sous-jacent, même jour) comptent pour un seul résultat; (3) sépare ce que les changements listés ci-dessous ont pu modifier de ce qui est antérieur; (4) traite les « Alertes automatiques » en premier; (5) ne propose aucun réglage automatique de seuil: suggestions à valider par un humain. Termine par 3 actions priorisées et ce qu'il faudra regarder dans le prochain rapport.

Généré: 2026-12-16 07:02 UTC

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
Dernier cycle (2026-12-16 07:02 UTC): marchés scorés 294/531, génériques 25/25, nouveaux paris principal 0 + exploration 0
Gemini (usage brut): dernier jour avec appels de probabilités 2026-12-11; aujourd'hui rien; hier {'audit:APPROVE': 4, 'postmortem:OK': 9}
Vetos d'exploration en attente de résolution: 0
Familles d'exploration (grappes, 45 j): explore_crypto: keep (n=23 grappes=14 ROI/grappe +57% IC95 unilat [-42%, +155%]); explore_equity: keep (n=9, grappes=9<10); explore_gemini: keep (n=10 grappes=10 ROI/grappe -3% IC95 unilat [-40%, +34%]); explore_ml: keep (n=2, grappes=2<10)
