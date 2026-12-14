## Polymarket paper — 2026-12-14 21:01 UTC

Equity $4,864.87 (départ $5,000, -2.7%) | cash $4,474.12 | 17 paris ouverts | exposition $336.67
Paris clos: 50 | taux de réussite 48% | ROI sur mises -26.3%

**Poids appris:** stat 35%, ml 24%, gemini 0% (le prix garde 41%)
**Skill backtest vs prix (Brier):** {'platt': 0.001, 'logit': 0.0145, 'hgb': -0.0532} sur 340 marchés
**Skill LIVE vs prix (résolutions réelles):** stat: +4.6% (n=90) | ml: +2.9% (n=90) | gemini: -118.7% (n=77) | weather: -90.8% (n=500) | crypto: -3.9% (n=500) | equity: -114.5% (n=50) | final: -0.2% (n=500) | weather_raw: n=0, trop tôt | weather_ml: n=0, trop tôt | crypto_raw: +4.2% (n=44) | crypto_ml: -23.3% (n=44) | equity_raw: n=0, trop tôt | equity_ml: n=0, trop tôt
**Météo:** poids 0% | 240 événements résolus (preuve requise: 25) | biais °C / échelle sigma: RJTT +0.1/x0.88, ZGSZ -0.1/x0.91, VILK -0.1/x0.75, LFPB +0.2/x1.06, KLGA +0.3/x0.78, KHOU +0.4/x0.99, KSEA +0.2/x0.73, MPMG +0.3/x0.83, ZUCK +0.0/x0.95, MMMX +0.1/x0.77, EFHK +0.2/x0.77, KMIA +0.6/x0.85, CYYZ +0.2/x0.81, EPWA +0.3/x0.80, VHHH +0.1/x0.94, ZUUU -0.1/x1.12, LTAC +0.3/x0.98, LLBG +0.0/x0.93, KORD +0.2/x0.89, ZSQD +0.0/x0.90, LEMD -0.8/x1.22, FACT +0.1/x0.81, KAUS +0.3/x0.87, OPKC +0.4/x0.83, KLAX +0.1/x0.82, SAEZ +0.1/x0.97, RKSI +0.4/x0.87, EGLC +0.2/x0.78, EDDM -0.7/x0.90, UUWW +0.0/x0.89, KDAL +0.2/x0.96, NZWN +0.8/x1.08, KDEN -0.3/x0.95, KSFO +0.2/x0.83, EHAM -0.1/x0.77, OEJN +0.4/x0.82, LTFM -0.1/x0.82, ZHHH -0.0/x1.25, RKPK -0.1/x1.42, WMKK +0.2/x0.86, ZSPD +0.5/x1.07, KATL +0.2/x0.87, LIMC +0.5/x0.86, ZBAA +0.5/x1.00, SBGR -0.1/x0.77, ZGGG +0.4/x1.04, RCSS +0.7/x1.00, RPLL +0.2/x1.02, WSSS +0.6/x0.97
**Météo skill par horizon:** lead 0: -152.7% (n=352) | mise autorisée aux horizons [0]
**Paris génériques:** autorisés
**ML familles (apprend puis agit si validé hors échantillon):** weather: ombre (4811 marchés, 7 dates) | crypto: ombre (968 marchés, 15 dates) | equity: ombre (54 marchés, 2 dates)
**Crypto:** poids 0% | 15 jours d'échéance résolus (preuve requise: 25)
**Actions/indices:** poids 0% | 2 jours d'échéance résolus (preuve requise: 25)
**Niche baserate:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%
**Niche econ:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%

**Livre principal:** 14 clos | réussite 43% | P&L $-237.04 | ROI -52.1%
**Livre exploration:** 36 clos | réussite 50% | P&L $+47.82 | ROI +18.2%
Exploration ouverte: 14 paris, $105.46 exposés
**ROI réalisé par edge d'entrée:** 0.05-0.10: n=12, ROI -24.1% | >=0.10: n=38, ROI -27.9%

**Laboratoire contrefactuel** (1$ par marché résolu, premier instantané, jusqu'au règlement; ✔ VALIDÉ = n≥30, ROI≥3%, t≥1.0; ⚡ SIGNAL = ROI≥15%, n≥5, edge≥0.12)

| Source | Edge ≥ | n | Réussite | ROI | t | |
|---|---|---|---|---|---|---|
| crypto | 0.02 | 39 | 62% | -1.0% | -0.1 |  |
| crypto | 0.03 | 24 | 46% | -11.2% | -0.4 |  |
| crypto | 0.05 | 14 | 29% | -17.9% | -0.4 |  |
| crypto | 0.08 | 4 | 0% | -100.0% | n/a |  |
| equity | 0.02 | 15 | 33% | +14.2% | 0.3 |  |
| equity | 0.03 | 15 | 33% | +14.2% | 0.3 |  |
| equity | 0.05 | 11 | 27% | -8.9% | -0.1 |  |
| equity | 0.08 | 7 | 29% | +8.7% | 0.1 |  |
| equity | 0.12 | 6 | 17% | -80.7% | -4.2 |  |
| equity | 0.25 | 3 | 0% | -100.0% | n/a |  |
| final | 0.02 | 18 | 56% | -0.6% | -0.0 |  |
| final | 0.03 | 15 | 60% | +11.5% | 0.3 |  |
| final | 0.05 | 10 | 50% | +18.3% | 0.3 |  |
| final | 0.08 | 6 | 33% | -47.5% | -1.4 |  |
| final | 0.12 | 3 | 33% | -55.6% | -1.3 |  |
| gemini | 0.02 | 50 | 60% | -14.8% | -1.4 |  |
| gemini | 0.03 | 49 | 61% | -13.1% | -1.2 |  |
| gemini | 0.05 | 42 | 57% | -17.4% | -1.4 |  |
| gemini | 0.08 | 35 | 51% | -28.3% | -2.3 |  |
| gemini | 0.12 | 27 | 41% | -41.7% | -3.0 |  |
| gemini | 0.25 | 18 | 22% | -62.9% | -3.7 |  |
| ml | 0.02 | 48 | 69% | -1.3% | -0.1 |  |
| ml | 0.03 | 36 | 64% | +1.1% | 0.1 |  |
| ml | 0.05 | 23 | 65% | +2.3% | 0.1 |  |
| ml | 0.08 | 9 | 78% | +56.5% | 1.5 | ⚡ SIGNAL (n=9/30, t=1.5/1.0) |
| ml | 0.12 | 7 | 71% | +57.7% | 1.1 | ⚡ SIGNAL (n=7/30, t=1.1/1.0) |
| ml | 0.25 | 1 | 0% | -100.0% | n/a |  |
| stat | 0.02 | 28 | 96% | +15.3% | 2.9 |  |
| stat | 0.03 | 9 | 89% | +21.0% | 1.3 |  |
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

**Niches détectées** (labo contrefactuel, 12 cellules évaluées; ROI par $ au prix d'achat; confiance corrigée des tests multiples z=2.64; 2 moitiés chronologiques positives requises)

| Cellule | n | Réussite | ROI | Borne basse | 1re moitié | 2e moitié | Statut |
|---|---|---|---|---|---|---|---|
| ml|NO&px>.70 | 16 | 100% | +18.6% | +10.2% | +16.2% | +21.0% | CANDIDATE |
| ml|px>.70 | 22 | 100% | +16.5% | +9.9% | +16.7% | +16.2% | CANDIDATE |

**Edge prédit vs ROI réalisé** (paris réels; ratio < 0 = le modèle voit un avantage qui n'existe pas):

| Famille | n | Edge moyen prédit | ROI réalisé | Ratio |
|---|---|---|---|---|
| explore_crypto | 19 | +18.9% | +49.6% | +2.6 |
| explore_equity | 5 | +19.9% | -100.0% | -5.0 |
| explore_gemini | 10 | +14.7% | -2.8% | -0.2 |
| weather | 10 | +9.7% | -39.2% | -4.0 |

| Pari | Côté | Mise | Entrée | Valeur | Fin | Commentaire Gemini |
|---|---|---|---|---|---|---|
| Will the average Ornn H100 rental price in December 2026 be above $3.20? | NO | $96.57 | 0.85 | $111.14 | 01-01 | Aucun bogue de données détecté. Les règles et la source de résolution sont claires pour le pari sur l'indice Ornn H100 en décembre 2026. |
| Israel x Iran ceasefire continues through December 31? | YES | $96.57 | 0.79 | $109.49 | 12-31 | Pas d'anomalie de données détectée. Le marché géopolitique est valide et cohérent. |
| Will Avengers: Doomsday be the top grossing movie of 2026? | YES | $38.07 | 0.20 | $53.34 | 01-08 | Aucun bogue de données détecté. Les règles et les sources de résolution sont claires. |
| Will the price of Bitcoin be above $44,000 on December 17? | NO | $9.82 | 0.38 | $3.67 | 12-17 | exploration crypto edge +0.243 |
| Will the price of Ethereum be above $1,300 on December 20? | NO | $9.77 | 0.11 | $7.65 | 12-20 | exploration crypto edge +0.198 |
| Will the price of Bitcoin be above $42,000 on December 20? | NO | $9.77 | 0.15 | $5.39 | 12-20 | exploration crypto edge +0.234 |
| Will the price of Ethereum be above $1,400 on December 16? | NO | $9.76 | 0.32 | $8.41 | 12-16 | exploration crypto edge +0.219 |
| US x Iran effective ceasefire continues through December 15, 2026? | YES | $9.76 | 0.69 | $9.97 | 12-15 | exploration ml edge +0.160 |
| Will the price of Ethereum be above $1,500 on December 15? | NO | $9.75 | 0.61 | $14.74 | 12-15 | exploration crypto edge +0.148 |
| Will the price of Ethereum be between $1,300 and $1,400 on December 15? | YES | $9.74 | 0.18 | $10.57 | 12-15 | exploration crypto edge +0.153 |
| Will the price of Bitcoin be above $46,000 on December 16? | NO | $9.72 | 0.38 | $9.59 | 12-16 | exploration crypto edge +0.179 |
| Will the price of Bitcoin be between $44,000 and $46,000 on December 15? | YES | $9.70 | 0.24 | $11.09 | 12-15 | exploration crypto edge +0.150 |
| Will the price of Bitcoin be above $50,000 on December 15? | NO | $9.67 | 0.44 | $21.32 | 12-15 | exploration crypto edge +0.193 |
| Will Tesla (TSLA) close above $350 on December 14? | NO | $2.00 | 0.34 | $0.00 | 12-14 | exploration equity edge +0.190 |
| Will Google (GOOGL) close above $265 on December 14? | NO | $2.00 | 0.15 | $0.01 | 12-14 | exploration equity edge +0.160 |

## Contexte d'analyse (à coller avec le rapport dans Claude)

Consigne: Tu analyses un rapport de paper trading Polymarket (3 bots comparés ou un seul). Règles: (1) échantillons petits: ne conclus rien sur n<30 grappes; (2) les paris d'une même grappe (même sous-jacent, même jour) comptent pour un seul résultat; (3) sépare ce que les changements listés ci-dessous ont pu modifier de ce qui est antérieur; (4) traite les « Alertes automatiques » en premier; (5) ne propose aucun réglage automatique de seuil: suggestions à valider par un humain. Termine par 3 actions priorisées et ce qu'il faudra regarder dans le prochain rapport.

Généré: 2026-12-14 21:01 UTC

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

Réglages actifs: GEMINI_MODE=blend, GEMINI_PROBS=False, GEMINI_AUDIT=True, GEMINI_HARM_SKILL=-0.3, EXPLORE_BANDIT=True, EXPLORE_ANTI_NICHE=True, EXPLORE_QUARANTINE=True, EXPLORE_BREAKER=True, EXPLORE_AUDIT=True, EXPLORE_AUDIT_SRCS={'equity'}, WEATHER_BLOCK_SKILL=-0.5, HIST_MAX=25, GENERIC_ENABLED=True, GENERIC_BET=False, STRATEGY_VERSION=2026-12-08-learn1
Dernier cycle (2026-12-14 21:01 UTC): marchés scorés 290/508, génériques 27/27, nouveaux paris principal 0 + exploration 0
Gemini (usage brut): dernier jour avec appels de probabilités 2026-12-11; aujourd'hui {'audit:APPROVE': 4, 'postmortem:OK': 5}; hier {'postmortem:OK': 4}
Vetos d'exploration en attente de résolution: 0
Familles d'exploration (grappes, 45 j): explore_crypto: keep (n=19 grappes=12 ROI/grappe +26% IC95 unilat [-82%, +134%]); explore_equity: keep (n=5, grappes=5<10); explore_gemini: keep (n=10 grappes=10 ROI/grappe -3% IC95 unilat [-40%, +34%]); explore_ml: keep (n=2, grappes=2<10)
