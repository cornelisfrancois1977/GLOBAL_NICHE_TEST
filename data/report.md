## Polymarket paper — 2026-12-09 13:01 UTC

Equity $4,784.85 (départ $5,000, -4.3%) | cash $4,302.10 | 19 paris ouverts | exposition $424.56
Paris clos: 25 | taux de réussite 44% | ROI sur mises -62.5%

**Poids appris:** stat 0%, ml 0%, gemini 0% (le prix garde 100%)
**Skill backtest vs prix (Brier):** {'platt': -0.0098, 'logit': 0.0028, 'hgb': -0.0701} sur 273 marchés
**Skill LIVE vs prix (résolutions réelles):** stat: -0.0% (n=23) | ml: -0.9% (n=23) | gemini: -22.5% (n=21) | weather: -90.8% (n=500) | crypto: -33.7% (n=440) | equity: -114.5% (n=50) | final: -1.0% (n=500) | weather_raw: n=0, trop tôt | weather_ml: n=0, trop tôt | crypto_raw: n=0, trop tôt | crypto_ml: n=0, trop tôt | equity_raw: n=0, trop tôt | equity_ml: n=0, trop tôt
**Météo:** poids 0% | 240 événements résolus (preuve requise: 25) | biais °C / échelle sigma: RJTT +0.1/x0.88, ZGSZ -0.1/x0.91, VILK -0.1/x0.75, LFPB +0.2/x1.06, KLGA +0.3/x0.78, KHOU +0.4/x0.99, KSEA +0.2/x0.73, MPMG +0.3/x0.83, ZUCK +0.0/x0.95, MMMX +0.1/x0.77, EFHK +0.2/x0.77, KMIA +0.6/x0.85, CYYZ +0.2/x0.81, EPWA +0.3/x0.80, VHHH +0.1/x0.94, ZUUU -0.1/x1.12, LTAC +0.3/x0.98, LLBG +0.0/x0.93, KORD +0.2/x0.89, ZSQD +0.0/x0.90, LEMD -0.8/x1.22, FACT +0.1/x0.81, KAUS +0.3/x0.87, OPKC +0.4/x0.83, KLAX +0.1/x0.82, SAEZ +0.1/x0.97, RKSI +0.4/x0.87, EGLC +0.2/x0.78, EDDM -0.7/x0.90, UUWW +0.0/x0.89, KDAL +0.2/x0.96, NZWN +0.8/x1.08, KDEN -0.3/x0.95, KSFO +0.2/x0.83, EHAM -0.1/x0.77, OEJN +0.4/x0.82, LTFM -0.1/x0.82, ZHHH -0.0/x1.25, RKPK -0.1/x1.42, WMKK +0.2/x0.86, ZSPD +0.5/x1.07, KATL +0.2/x0.87, LIMC +0.5/x0.86, ZBAA +0.5/x1.00, SBGR -0.1/x0.77, ZGGG +0.4/x1.04, RCSS +0.7/x1.00, RPLL +0.2/x1.02, WSSS +0.6/x0.97
**Météo skill par horizon:** lead 0: -152.7% (n=352) | mise autorisée aux horizons [0]
**Paris génériques:** bloqués (ml/gemini sans skill LIVE prouvé)
**ML familles (apprend puis agit si validé hors échantillon):** weather: ombre (4811 marchés, 7 dates) | crypto: ACTIF (704 marchés, 9 dates) | equity: ombre (54 marchés, 2 dates)
**Crypto:** poids 0% | 9 jours d'échéance résolus (preuve requise: 25)
**Actions/indices:** poids 0% | 2 jours d'échéance résolus (preuve requise: 25)
**Niche baserate:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%
**Niche econ:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%

**Livre principal:** 13 clos | réussite 38% | P&L $-264.93 | ROI -73.8%
**Livre exploration:** 12 clos | réussite 50% | P&L $-8.40 | ROI -10.7%
Exploration ouverte: 15 paris, $96.72 exposés
**ROI réalisé par edge d'entrée:** 0.05-0.10: n=11, ROI -49.9% | >=0.10: n=14, ROI -72.8%

**Laboratoire contrefactuel** (1$ par marché résolu, premier instantané, jusqu'au règlement; ✔ VALIDÉ = n≥30, ROI≥3%, t≥1.0; ⚡ SIGNAL = ROI≥15%, n≥5, edge≥0.12)

| Source | Edge ≥ | n | Réussite | ROI | t | |
|---|---|---|---|---|---|---|
| crypto | 0.02 | 4 | 50% | -11.8% | -0.2 |  |
| crypto | 0.03 | 1 | 100% | +63.9% | n/a |  |
| equity | 0.02 | 15 | 33% | +14.2% | 0.3 |  |
| equity | 0.03 | 15 | 33% | +14.2% | 0.3 |  |
| equity | 0.05 | 11 | 27% | -8.9% | -0.1 |  |
| equity | 0.08 | 7 | 29% | +8.7% | 0.1 |  |
| equity | 0.12 | 6 | 17% | -80.7% | -4.2 |  |
| equity | 0.25 | 3 | 0% | -100.0% | n/a |  |
| final | 0.02 | 15 | 47% | -5.0% | -0.1 |  |
| final | 0.03 | 13 | 54% | +9.6% | 0.2 |  |
| final | 0.05 | 9 | 44% | +17.3% | 0.3 |  |
| final | 0.08 | 6 | 33% | -47.5% | -1.4 |  |
| final | 0.12 | 3 | 33% | -55.6% | -1.3 |  |
| gemini | 0.02 | 14 | 71% | +6.7% | 0.3 |  |
| gemini | 0.03 | 13 | 77% | +14.9% | 0.7 |  |
| gemini | 0.05 | 10 | 70% | +3.2% | 0.1 |  |
| gemini | 0.08 | 5 | 60% | -5.1% | -0.1 |  |
| gemini | 0.12 | 2 | 50% | -29.8% | -0.4 |  |
| gemini | 0.25 | 1 | 0% | -100.0% | n/a |  |
| ml | 0.02 | 14 | 64% | -10.7% | -0.5 |  |
| ml | 0.03 | 10 | 60% | -7.5% | -0.3 |  |
| ml | 0.05 | 7 | 57% | -3.2% | -0.1 |  |
| ml | 0.08 | 4 | 75% | +41.9% | 0.8 |  |
| ml | 0.12 | 4 | 75% | +41.9% | 0.8 |  |
| ml | 0.25 | 1 | 0% | -100.0% | n/a |  |
| stat | 0.02 | 5 | 80% | -7.2% | -0.3 |  |
| stat | 0.03 | 1 | 0% | -100.0% | n/a |  |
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

**Niches détectées** (labo contrefactuel, 0 cellules évaluées; ROI par $ au prix d'achat; confiance corrigée des tests multiples z=1.64; 2 moitiés chronologiques positives requises)

Aucune niche ne passe encore les seuils (normal tant que n est faible: il faut ≥15 événements par cellule).

**Edge prédit vs ROI réalisé** (paris réels; ratio < 0 = le modèle voit un avantage qui n'existe pas):

| Famille | n | Edge moyen prédit | ROI réalisé | Ratio |
|---|---|---|---|---|
| explore_equity | 5 | +19.9% | -100.0% | -5.0 |
| explore_gemini | 5 | +11.9% | +18.4% | +1.5 |
| weather | 10 | +9.7% | -39.2% | -4.0 |

| Pari | Côté | Mise | Entrée | Valeur | Fin | Commentaire Gemini |
|---|---|---|---|---|---|---|
| Will James Talarico be TIME Person of the Year 2026? | NO | $96.63 | 0.78 | $92.89 | 12-31 | Aucun bogue de données détecté. Le marché politique semble cohérent et les prix respectent les règles de clôture. |
| Will the average Ornn H100 rental price in December 2026 be above $3.20? | NO | $96.57 | 0.85 | $106.51 | 01-01 | Aucun bogue de données détecté. Les règles et la source de résolution sont claires pour le pari sur l'indice Ornn H100 en décembre 2026. |
| Israel x Iran ceasefire continues through December 31? | YES | $96.57 | 0.79 | $105.80 | 12-31 | Pas d'anomalie de données détectée. Le marché géopolitique est valide et cohérent. |
| Will Avengers: Doomsday be the top grossing movie of 2026? | YES | $38.07 | 0.20 | $60.49 | 01-08 | Aucun bogue de données détecté. Les règles et les sources de résolution sont claires. |
| Will the price of Bitcoin be above $50,000 on December 9? | YES | $9.47 | 0.12 | $31.67 | 12-09 | exploration crypto edge +0.248 |
| Will the price of Bitcoin be above $48,000 on December 10? | YES | $9.47 | 0.46 | $15.40 | 12-10 | exploration crypto edge +0.162 |
| Will the price of Bitcoin be between $44,000 and $46,000 on December 12? | YES | $9.47 | 0.18 | $4.61 | 12-12 | exploration crypto edge +0.206 |
| Will the price of Bitcoin be between $42,000 and $44,000 on December 13? | YES | $9.47 | 0.12 | $3.03 | 12-13 | exploration crypto edge +0.154 |
| Will Bitcoin dip to $42,000 December 7-13? | NO | $9.47 | 0.81 | $10.35 | 12-14 | exploration gemini edge +0.145 |
| Will FURIA Win the PGL Major Singapore 2026? | NO | $9.46 | 0.77 | $9.77 | 12-15 | exploration gemini edge +0.185 |
| Government shutdown by December 12? | NO | $9.46 | 0.81 | $8.58 | 12-13 | exploration gemini edge +0.145 |
| Will the price of Ethereum be above $1,400 on December 10? | YES | $9.45 | 0.62 | $12.25 | 12-10 | exploration crypto edge +0.145 |
| Will the price of Ethereum be between $1,400 and $1,500 on December 11? | YES | $3.00 | 0.32 | $3.71 | 12-11 | exploration crypto edge +0.249 |
| Will the price of Bitcoin be between $50,000 and $52,000 on December 9? | YES | $3.00 | 0.14 | $6.30 | 12-09 | exploration crypto edge +0.248 |
| Will the price of Ethereum be between $1,200 and $1,300 on December 10? | YES | $3.00 | 0.12 | $0.27 | 12-10 | exploration crypto edge +0.242 |
