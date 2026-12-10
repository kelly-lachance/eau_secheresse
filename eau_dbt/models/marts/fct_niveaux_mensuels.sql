SELECT code_bss, DATE_TRUNC('MONTH', date_mesure)::DATE AS mois, AVG(niveau_du_jour) AS niveau_moyen_m, AVG(ecart_m) AS ecart_moyen_m, COUNT(*) AS nb_mesures
FROM {{ref('fct_ecart_normale')}}
GROUP BY DATE_TRUNC('MONTH', date_mesure)::DATE, code_bss