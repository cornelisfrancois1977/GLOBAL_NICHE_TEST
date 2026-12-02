## Polymarket paper — 2026-12-02 07:02 UTC

Equity $4,869.81 (départ $5,000, -2.6%) | cash $4,777.37 | 8 paris ouverts | exposition $222.63
Paris clos: 0

**Poids appris:** stat 0%, ml 48%, gemini 0% (le prix garde 52%)
**Skill backtest vs prix (Brier):** {'platt': -0.0129, 'logit': 0.0286, 'hgb': -0.0269} sur 250 marchés
**Skill LIVE vs prix (résolutions réelles):** stat: n=0, trop tôt | ml: n=0, trop tôt | gemini: n=0, trop tôt | weather: n=0, trop tôt | crypto: n=0, trop tôt | equity: n=0, trop tôt | final: n=0, trop tôt | weather_raw: n=0, trop tôt | weather_ml: n=0, trop tôt | crypto_raw: n=0, trop tôt | crypto_ml: n=0, trop tôt | equity_raw: n=0, trop tôt | equity_ml: n=0, trop tôt
**Météo:** poids 30% | 0 événements résolus (preuve requise: 25)
**Crypto:** poids 15% | 0 jours d'échéance résolus (preuve requise: 25)
**Actions/indices:** poids 15% | 0 jours d'échéance résolus (preuve requise: 25)
**Niche baserate:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 15%
**Niche econ:** COLLECTE 0/40 | skill LIVE n/a | t=n/a | 0 échéances résolues | poids 15%

| Pari | Côté | Mise | Entrée | Valeur | Fin | Commentaire Gemini |
|---|---|---|---|---|---|---|
| Will Ethereum dip to $1,600 in November? | YES | $71.00 | 0.35 | $0.20 | 12-01 | Pari cohérent : le spot est proche du strike de 1600$, la volatilité justifie la probabilité et le marché offre une liquidité suffisante pour cette opportunité. |
| Will the highest temperature in London be 14°C on December 2? | NO | $61.67 | 0.32 | $43.07 | 12-02 | Pari cohérent. Station EGLC, date et unité conformes. L'écart entre le modèle et le prix du marché reflète une estimation valide du risque sur la borne météo. |
| Will Bitcoin reach $62,500 in November? | YES | $36.90 | 0.18 | $1.99 | 12-01 | Pari cohérent. Spot à 60 058$ proche du strike de 62 500$ avec volatilité implicite cohérente et liquidité suffisante pour 1,2 jour restant. |
| Will the highest temperature in Munich be 0°C on December 2? | NO | $16.99 | 0.59 | $16.26 | 12-02 | Les observations intrajournalières montrent un maximum déjà à -3°C, incompatible avec une maximale de 0°C. Le pari NO est donc cohérent avec les données météorologiques actuelles. |
| Will the highest temperature in Amsterdam be 10°C on December 2? | NO | $12.95 | 0.34 | $12.95 | 12-02 | Pari cohérent : l'observation intradJOURMax de 7°C rend un maximum de 10°C peu probable malgré une prévision à 9.4°C. L'edge est faible mais crédible. |
| Will the highest temperature in Chongqing be 20°C on December 2? | YES | $10.74 | 0.82 | $7.16 | 12-02 | Les observations intraday confirment un maximum déjà atteint à 20°C pour la station ZUCK. Cohérent avec les données météo. |
| Will the highest temperature in Warsaw be 0°C on December 2? | NO | $6.71 | 0.44 | $5.13 | 12-02 | Pari cohérent : prévision météo (-0.5°C) proche de zéro, sigma cohérent, pas de contradiction intra-day. Données et règles vérifiées. |
| Will the highest temperature in Chengdu be 21°C on December 2? | YES | $5.67 | 0.79 | $5.67 | 12-02 | Observation correspond exactement au pari (21°C à ZUUU). Entrée cohérente avec la probabilité du modèle pour cette échéance très proche. |
