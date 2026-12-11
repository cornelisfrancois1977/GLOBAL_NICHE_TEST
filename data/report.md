## Polymarket paper — 2026-12-11 17:01 UTC

Equity $4,881.62 (départ $5,000, -2.4%) | cash $4,428.06 | 24 paris ouverts | exposition $414.06
Paris clos: 34 | taux de réussite 50% | ROI sur mises -27.0%

**Poids appris:** stat 0%, ml 0%, gemini 0% (le prix garde 100%)
**Skill backtest vs prix (Brier):** {'platt': -0.0039, 'logit': 0.0132, 'hgb': -0.0847} sur 294 marchés
**Skill LIVE vs prix (résolutions réelles):** stat: +5.2% (n=44) | ml: -6.5% (n=44) | gemini: -184.1% (n=42) | weather: -90.8% (n=500) | crypto: -24.1% (n=500) | equity: -114.5% (n=50) | final: -0.3% (n=500) | weather_raw: n=0, trop tôt | weather_ml: n=0, trop tôt | crypto_raw: n=0, trop tôt | crypto_ml: n=0, trop tôt | equity_raw: n=0, trop tôt | equity_ml: n=0, trop tôt
**Météo:** poids 0% | 240 événements résolus (preuve requise: 25) | biais °C / échelle sigma: RJTT +0.1/x0.88, ZGSZ -0.1/x0.91, VILK -0.1/x0.75, LFPB +0.2/x1.06, KLGA +0.3/x0.78, KHOU +0.4/x0.99, KSEA +0.2/x0.73, MPMG +0.3/x0.83, ZUCK +0.0/x0.95, MMMX +0.1/x0.77, EFHK +0.2/x0.77, KMIA +0.6/x0.85, CYYZ +0.2/x0.81, EPWA +0.3/x0.80, VHHH +0.1/x0.94, ZUUU -0.1/x1.12, LTAC +0.3/x0.98, LLBG +0.0/x0.93, KORD +0.2/x0.89, ZSQD +0.0/x0.90, LEMD -0.8/x1.22, FACT +0.1/x0.81, KAUS +0.3/x0.87, OPKC +0.4/x0.83, KLAX +0.1/x0.82, SAEZ +0.1/x0.97, RKSI +0.4/x0.87, EGLC +0.2/x0.78, EDDM -0.7/x0.90, UUWW +0.0/x0.89, KDAL +0.2/x0.96, NZWN +0.8/x1.08, KDEN -0.3/x0.95, KSFO +0.2/x0.83, EHAM -0.1/x0.77, OEJN +0.4/x0.82, LTFM -0.1/x0.82, ZHHH -0.0/x1.25, RKPK -0.1/x1.42, WMKK +0.2/x0.86, ZSPD +0.5/x1.07, KATL +0.2/x0.87, LIMC +0.5/x0.86, ZBAA +0.5/x1.00, SBGR -0.1/x0.77, ZGGG +0.4/x1.04, RCSS +0.7/x1.00, RPLL +0.2/x1.02, WSSS +0.6/x0.97
**Météo skill par horizon:** lead 0: -152.7% (n=352) | mise autorisée aux horizons [0]
**Paris génériques:** bloqués (ml/gemini sans skill LIVE prouvé)
**ML familles (apprend puis agit si validé hors échantillon):** weather: ombre (4811 marchés, 7 dates) | crypto: ACTIF (792 marchés, 11 dates) | equity: ombre (54 marchés, 2 dates)
**Crypto:** poids 0% | 11 jours d'échéance résolus (preuve requise: 25)
**Actions/indices:** poids 0% | 2 jours d'échéance résolus (preuve requise: 25)
**Niche baserate:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%
**Niche econ:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 0%

**Livre principal:** 14 clos | réussite 43% | P&L $-237.04 | ROI -52.1%
**Livre exploration:** 20 clos | réussite 55% | P&L $+79.17 | ROI +61.4%
Exploration ouverte: 21 paris, $182.85 exposés
**ROI réalisé par edge d'entrée:** 0.05-0.10: n=12, ROI -24.1% | >=0.10: n=22, ROI -30.0%

**Laboratoire contrefactuel** (1$ par marché résolu, premier instantané, jusqu'au règlement; ✔ VALIDÉ = n≥30, ROI≥3%, t≥1.0; ⚡ SIGNAL = ROI≥15%, n≥5, edge≥0.12)

| Source | Edge ≥ | n | Réussite | ROI | t | |
|---|---|---|---|---|---|---|
| crypto | 0.02 | 15 | 87% | +24.5% | 1.7 |  |
| crypto | 0.03 | 5 | 100% | +49.5% | 5.1 |  |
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
| gemini | 0.02 | 30 | 57% | -16.2% | -1.1 |  |
| gemini | 0.03 | 29 | 59% | -13.3% | -0.9 |  |
| gemini | 0.05 | 25 | 52% | -22.2% | -1.3 |  |
| gemini | 0.08 | 19 | 42% | -42.2% | -2.6 |  |
| gemini | 0.12 | 14 | 29% | -62.1% | -3.7 |  |
| gemini | 0.25 | 10 | 0% | -100.0% | n/a |  |
| ml | 0.02 | 28 | 64% | -17.4% | -1.3 |  |
| ml | 0.03 | 21 | 57% | -21.2% | -1.3 |  |
| ml | 0.05 | 15 | 53% | -23.5% | -1.1 |  |
| ml | 0.08 | 5 | 60% | +13.5% | 0.3 |  |
| ml | 0.12 | 5 | 60% | +13.5% | 0.3 |  |
| ml | 0.25 | 1 | 0% | -100.0% | n/a |  |
| stat | 0.02 | 12 | 92% | +14.5% | 1.2 |  |
| stat | 0.03 | 6 | 83% | +15.7% | 0.6 |  |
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

**Niches détectées** (labo contrefactuel, 4 cellules évaluées; ROI par $ au prix d'achat; confiance corrigée des tests multiples z=2.24; 2 moitiés chronologiques positives requises)

| Cellule | n | Réussite | ROI | Borne basse | 1re moitié | 2e moitié | Statut |
|---|---|---|---|---|---|---|---|
| ml|px>.70 | 15 | 100% | +17.7% | +10.4% | +15.9% | +19.4% | CANDIDATE |
| crypto|e<.05 | 15 | 87% | +24.5% | -8.3% | +20.3% | +28.1% | CANDIDATE |

**Edge prédit vs ROI réalisé** (paris réels; ratio < 0 = le modèle voit un avantage qui n'existe pas):

| Famille | n | Edge moyen prédit | ROI réalisé | Ratio |
|---|---|---|---|---|
| explore_crypto | 8 | +20.7% | +175.0% | +8.5 |
| explore_equity | 5 | +19.9% | -100.0% | -5.0 |
| explore_gemini | 5 | +11.9% | +18.4% | +1.5 |
| weather | 10 | +9.7% | -39.2% | -4.0 |

| Pari | Côté | Mise | Entrée | Valeur | Fin | Commentaire Gemini |
|---|---|---|---|---|---|---|
| Will the average Ornn H100 rental price in December 2026 be above $3.20? | NO | $96.57 | 0.85 | $106.96 | 01-01 | Aucun bogue de données détecté. Les règles et la source de résolution sont claires pour le pari sur l'indice Ornn H100 en décembre 2026. |
| Israel x Iran ceasefire continues through December 31? | YES | $96.57 | 0.79 | $110.72 | 12-31 | Pas d'anomalie de données détectée. Le marché géopolitique est valide et cohérent. |
| Will Avengers: Doomsday be the top grossing movie of 2026? | YES | $38.07 | 0.20 | $70.34 | 01-08 | Aucun bogue de données détecté. Les règles et les sources de résolution sont claires. |
| Will the price of Bitcoin be above $44,000 on December 17? | NO | $9.82 | 0.38 | $6.28 | 12-17 | exploration crypto edge +0.243 |
| Will the price of Ethereum be between $1,200 and $1,300 on December 14? | YES | $9.82 | 0.11 | $3.71 | 12-14 | exploration crypto edge +0.143 |
| Will Elon Musk post 380-399 tweets from December 4 to December 11, 2026? | NO | $9.80 | 0.75 | $0.00 | 12-11 | exploration gemini edge +0.198 |
| Will the price of Ethereum be above $1,400 on December 16? | NO | $9.76 | 0.32 | $10.81 | 12-16 | exploration crypto edge +0.219 |
| US x Iran effective ceasefire continues through December 15, 2026? | YES | $9.76 | 0.69 | $11.52 | 12-15 | exploration ml edge +0.160 |
| Will the price of Bitcoin be above $48,000 on December 14? | NO | $9.76 | 0.57 | $11.75 | 12-14 | exploration crypto edge +0.144 |
| Will the price of Ethereum be above $1,500 on December 15? | NO | $9.75 | 0.61 | $11.41 | 12-15 | exploration crypto edge +0.148 |
| Will Ethereum dip to $1,300 December 7-13? | NO | $9.72 | 0.74 | $11.35 | 12-14 | exploration gemini edge +0.205 |
| Will the price of Bitcoin be above $46,000 on December 16? | NO | $9.72 | 0.38 | $10.37 | 12-16 | exploration crypto edge +0.179 |
| Will the price of Bitcoin be above $50,000 on December 15? | NO | $9.67 | 0.44 | $18.47 | 12-15 | exploration crypto edge +0.193 |
| Will the price of Ethereum be above $1,600 on December 11? | YES | $9.66 | 0.23 | $0.42 | 12-11 | exploration crypto edge +0.190 |
| Will the price of Bitcoin be above $52,000 on December 11? | YES | $9.64 | 0.34 | $0.29 | 12-11 | exploration crypto edge +0.146 |
