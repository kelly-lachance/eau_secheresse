SELECT code_bss, CAST ({{ dbt.date_trunc('month', 'date_mesure') }} AS DATE) AS mois, AVG(niveau_du_jour) AS niveau_moyen_m, AVG(ecart_m) AS ecart_moyen_m, COUNT(*) AS nb_mesures
FROM {{ref('fct_ecart_normale')}}
GROUP BY CAST ({{ dbt.date_trunc('month', 'date_mesure') }} AS DATE), code_bss