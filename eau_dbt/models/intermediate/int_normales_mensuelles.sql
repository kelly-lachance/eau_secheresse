
SELECT code_bss, EXTRACT (MONTH FROM date_mesure) AS mois, ROUND(AVG(niveau_ngf_m),3) AS niveau_moyen, STDDEV_SAMP(niveau_ngf_m) AS ecart_type_m, COUNT(DISTINCT EXTRACT (YEAR FROM date_mesure)) AS nb_annee
FROM {{ref('fct_niveaux_journaliers')}}
WHERE EXTRACT (YEAR FROM date_mesure) < 2026
GROUP BY EXTRACT (MONTH FROM date_mesure), code_bss

