{{ config(materialized='table') }}

SELECT j.code_bss, j.date_mesure, MONTH(j.date_mesure) AS mois, j.niveau_ngf_m AS niveau_du_jour, nm.niveau_moyen AS normale_mois, ROUND((j.niveau_ngf_m - nm.niveau_moyen),2) AS ecart_m, ROUND((j.niveau_ngf_m - nm.niveau_moyen) / nm.ecart_type_m,2) AS ecart_standardise
FROM {{ref('fct_niveaux_journaliers')}} AS j
JOIN {{ref('normales_mensuelles')}} AS nm
ON j.code_bss = nm.code_bss
AND MONTH(j.date_mesure) = nm.mois
