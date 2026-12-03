## Polymarket paper — 2026-12-03 01:02 UTC

Equity $4,843.48 (départ $5,000, -3.1%) | cash $4,737.74 | 12 paris ouverts | exposition $262.26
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
| Will the highest temperature in London be 14°C on December 2? | NO | $61.67 | 0.32 | $0.00 | 12-02 | Pari cohérent. Station EGLC, date et unité conformes. L'écart entre le modèle et le prix du marché reflète une estimation valide du risque sur la borne météo. |
| Will Bitcoin reach $62,500 in November? | YES | $36.90 | 0.18 | $1.99 | 12-01 | Pari cohérent. Spot à 60 058$ proche du strike de 62 500$ avec volatilité implicite cohérente et liquidité suffisante pour 1,2 jour restant. |
| Will the highest temperature in Munich be 0°C on December 2? | NO | $16.99 | 0.59 | $29.01 | 12-02 | Les observations intrajournalières montrent un maximum déjà à -3°C, incompatible avec une maximale de 0°C. Le pari NO est donc cohérent avec les données météorologiques actuelles. |
| Will the highest temperature in Milan be 7°C or higher on December 2? | NO | $15.49 | 0.19 | $0.00 | 12-02 | Données cohérentes : obsérvation max actuelle de 5°C inférieure au seuil de 7°C le jour j, avec un écart-type faible et une liquidité adaptée. |
| Will the highest temperature in Amsterdam be 10°C on December 2? | NO | $12.95 | 0.34 | $35.28 | 12-02 | Pari cohérent : l'observation intradJOURMax de 7°C rend un maximum de 10°C peu probable malgré une prévision à 9.4°C. L'edge est faible mais crédible. |
| Will the highest temperature in London be 11°C on December 3? | NO | $12.02 | 0.32 | $12.02 | 12-03 | Pari cohérent. Station EGLC correcte, prévision moyenne de 10,8°C proche de la bande 11°C, écart de prix modéré et liquidité suffisante pour paper-trading. |
| Will the highest temperature in Chongqing be 20°C on December 2? | YES | $10.74 | 0.82 | $13.01 | 12-02 | Les observations intraday confirment un maximum déjà atteint à 20°C pour la station ZUCK. Cohérent avec les données météo. |
| Will the highest temperature in Warsaw be 0°C on December 2? | NO | $6.71 | 0.44 | $0.00 | 12-02 | Pari cohérent : prévision météo (-0.5°C) proche de zéro, sigma cohérent, pas de contradiction intra-day. Données et règles vérifiées. |
| Will the highest temperature in Istanbul be 6°C on December 2? | NO | $6.13 | 0.60 | $0.01 | 12-02 | Données météo cohérentes : observé max 5.0°C, station LTFM, cible 6°C. L'observation intrajournalière soutient la position 'NO' avec un bon edge. |
| Will the highest temperature in Cape Town be 24°C on December 2? | NO | $5.99 | 0.85 | $7.00 | 12-02 | Pari cohérent : la température observée maximale est déjà de 21°C avec un modèle à 22°C, rendant le seuil de 24°C très improbable. |
| Will the highest temperature in Chengdu be 21°C on December 2? | YES | $5.67 | 0.79 | $7.22 | 12-02 | Observation correspond exactement au pari (21°C à ZUUU). Entrée cohérente avec la probabilité du modèle pour cette échéance très proche. |
