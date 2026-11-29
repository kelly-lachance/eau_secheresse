{{ config(materialized='table') }}

SELECT code_bss, MONTH(date_mesure) AS mois, ROUND(AVG(niveau_ngf_m),3) AS niveau_moyen, STDDEV_SAMP(niveau_ngf_m) AS ecart_type_m, COUNT(DISTINCT YEAR(date_mesure)) AS nb_annee
FROM {{ref('fct_niveaux_journaliers')}}
WHERE YEAR(date_mesure) < 2026
GROUP BY MONTH(date_mesure), code_bss

