## Polymarket paper — 2026-12-07 18:01 UTC

Equity $4,730.13 (départ $5,000, -5.4%) | cash $4,334.18 | 16 paris ouverts | exposition $406.66
Paris clos: 15 | taux de réussite 47% | ROI sur mises -68.6%

**Poids appris:** stat 0%, ml 10%, gemini 0% (le prix garde 90%)
**Skill backtest vs prix (Brier):** {'platt': -0.0102, 'logit': 0.0189, 'hgb': -0.0345} sur 257 marchés
**Skill LIVE vs prix (résolutions réelles):** stat: +12.0% (n=7) | ml: +22.3% (n=7) | gemini: +81.2% (n=6) | weather: -90.8% (n=500) | crypto: -40.0% (n=396) | equity: n=4, trop tôt | final: -0.1% (n=500) | weather_raw: n=0, trop tôt | weather_ml: n=0, trop tôt | crypto_raw: n=0, trop tôt | crypto_ml: n=0, trop tôt | equity_raw: n=0, trop tôt | equity_ml: n=0, trop tôt
**Météo:** poids 0% | 240 événements résolus (preuve requise: 25) | biais °C / échelle sigma: RJTT +0.1/x0.88, ZGSZ -0.1/x0.91, VILK -0.1/x0.75, LFPB +0.2/x1.06, KLGA +0.3/x0.78, KHOU +0.4/x0.99, KSEA +0.2/x0.73, MPMG +0.3/x0.83, ZUCK +0.0/x0.95, MMMX +0.1/x0.77, EFHK +0.2/x0.77, KMIA +0.6/x0.85, CYYZ +0.2/x0.81, EPWA +0.3/x0.80, VHHH +0.1/x0.94, ZUUU -0.1/x1.12, LTAC +0.3/x0.98, LLBG +0.0/x0.93, KORD +0.2/x0.89, ZSQD +0.0/x0.90, LEMD -0.8/x1.22, FACT +0.1/x0.81, KAUS +0.3/x0.87, OPKC +0.4/x0.83, KLAX +0.1/x0.82, SAEZ +0.1/x0.97, RKSI +0.4/x0.87, EGLC +0.2/x0.78, EDDM -0.7/x0.90, UUWW +0.0/x0.89, KDAL +0.2/x0.96, NZWN +0.8/x1.08, KDEN -0.3/x0.95, KSFO +0.2/x0.83, EHAM -0.1/x0.77, OEJN +0.4/x0.82, LTFM -0.1/x0.82, ZHHH -0.0/x1.25, RKPK -0.1/x1.42, WMKK +0.2/x0.86, ZSPD +0.5/x1.07, KATL +0.2/x0.87, LIMC +0.5/x0.86, ZBAA +0.5/x1.00, SBGR -0.1/x0.77, ZGGG +0.4/x1.04, RCSS +0.7/x1.00, RPLL +0.2/x1.02, WSSS +0.6/x0.97
**Météo skill par horizon:** lead 0: -152.7% (n=352) | mise autorisée aux horizons [0]
**Paris génériques:** bloqués (ml/gemini sans skill LIVE prouvé)
**ML familles (apprend puis agit si validé hors échantillon):** weather: ombre (4811 marchés, 7 dates) | crypto: ACTIF (660 marchés, 8 dates) | equity: ombre (8 marchés, 1 dates)
**Crypto:** poids 0% | 8 jours d'échéance résolus (preuve requise: 25)
**Actions/indices:** poids 0% | 1 jours d'échéance résolus (preuve requise: 25)
**Niche baserate:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%
**Niche econ:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%

**Livre principal:** 13 clos | réussite 38% | P&L $-264.93 | ROI -73.8%
**Livre exploration:** 2 clos | réussite 100% | P&L $+5.77 | ROI +30.5%
Exploration ouverte: 12 paris, $78.82 exposés
**ROI réalisé par edge d'entrée:** 0.05-0.10: n=7, ROI -64.1% | >=0.10: n=8, ROI -71.9%

**Laboratoire contrefactuel** (1$ par marché résolu, premier instantané, jusqu'au règlement; ✔ VALIDÉ = n≥30, ROI≥3%, t≥1.0; ⚡ SIGNAL = ROI≥15%, n≥5, edge≥0.12)

| Source | Edge ≥ | n | Réussite | ROI | t | |
|---|---|---|---|---|---|---|
| crypto | 0.02 | 1 | 0% | -100.0% | n/a |  |
| final | 0.02 | 14 | 50% | +1.8% | 0.0 |  |
| final | 0.03 | 12 | 58% | +18.7% | 0.4 |  |
| final | 0.05 | 8 | 50% | +32.0% | 0.4 |  |
| final | 0.08 | 5 | 40% | -37.0% | -0.9 |  |
| final | 0.12 | 2 | 50% | -33.3% | -0.5 |  |
| gemini | 0.02 | 3 | 100% | +20.5% | 2.1 |  |
| gemini | 0.03 | 3 | 100% | +20.5% | 2.1 |  |
| gemini | 0.05 | 2 | 100% | +25.9% | 1.8 |  |
| gemini | 0.08 | 1 | 100% | +40.4% | n/a |  |
| gemini | 0.12 | 1 | 100% | +40.4% | n/a |  |
| ml | 0.02 | 5 | 80% | -6.9% | -0.3 |  |
| ml | 0.03 | 2 | 50% | -29.8% | -0.4 |  |
| stat | 0.02 | 1 | 100% | +15.6% | n/a |  |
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
| weather | 10 | +9.7% | -39.2% | -4.0 |

| Pari | Côté | Mise | Entrée | Valeur | Fin | Commentaire Gemini |
|---|---|---|---|---|---|---|
| Will James Talarico be TIME Person of the Year 2026? | NO | $96.63 | 0.78 | $87.29 | 12-31 | Aucun bogue de données détecté. Le marché politique semble cohérent et les prix respectent les règles de clôture. |
| Will the average Ornn H100 rental price in December 2026 be above $3.20? | NO | $96.57 | 0.85 | $98.26 | 01-01 | Aucun bogue de données détecté. Les règles et la source de résolution sont claires pour le pari sur l'indice Ornn H100 en décembre 2026. |
| Israel x Iran ceasefire continues through December 31? | YES | $96.57 | 0.79 | $100.88 | 12-31 | Pas d'anomalie de données détectée. Le marché géopolitique est valide et cohérent. |
| Will Avengers: Doomsday be the top grossing movie of 2026? | YES | $38.07 | 0.20 | $43.87 | 01-08 | Aucun bogue de données détecté. Les règles et les sources de résolution sont claires. |
| Will FURIA Win the PGL Major Singapore 2026? | NO | $9.46 | 0.77 | $9.77 | 12-15 | exploration gemini edge +0.185 |
| Government shutdown by December 12? | NO | $9.46 | 0.81 | $9.17 | 12-13 | exploration gemini edge +0.145 |
| Will Paris Saint-Germain FC win on 2026-12-08? | NO | $9.46 | 0.49 | $9.56 | 12-08 | exploration gemini edge +0.085 |
| Will FC Barcelona win on 2026-12-08? | NO | $9.46 | 0.51 | $9.37 | 12-08 | exploration gemini edge +0.075 |
| Will Kevin Davis win the 2026 Brantford—Brant South by-election? | NO | $9.46 | 0.91 | $9.01 | 12-07 | exploration ml edge +0.061 |
| Will Elon Musk post 300-319 tweets from December 1 to December 8, 2026? | NO | $9.45 | 0.78 | $12.18 | 12-08 | exploration gemini edge +0.075 |
| Will NVIDIA (NVDA) close above $140 on December 7? | YES | $7.07 | 0.26 | $0.06 | 12-07 | exploration equity edge +0.172 |
| S&P 500 (SPY) closes above $725 on December 7? | YES | $3.00 | 0.76 | $0.20 | 12-07 | exploration equity edge +0.240 |
| Will Thomas Aeschi win the Swiss Federal Council by-election? | NO | $3.00 | 0.74 | $3.42 | 12-10 | exploration ml edge +0.160 |
| Will Google (GOOGL) close above $285 on December 7? | NO | $3.00 | 0.30 | $0.41 | 12-07 | exploration equity edge +0.194 |
| Will Meta (META) close above $630 on December 7? | NO | $3.00 | 0.36 | $0.01 | 12-07 | exploration equity edge +0.238 |
