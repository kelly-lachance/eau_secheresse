

SELECT j.code_bss, j.date_mesure, EXTRACT (MONTH FROM j.date_mesure) AS mois, j.niveau_ngf_m AS niveau_du_jour, nm.niveau_moyen AS normale_mois, ROUND((j.niveau_ngf_m - nm.niveau_moyen),2) AS ecart_m, ROUND((j.niveau_ngf_m - nm.niveau_moyen) / NULLIF(nm.ecart_type_m,0),2) AS ecart_standardise
FROM {{ref('fct_niveaux_journaliers')}} AS j
JOIN {{ref('int_normales_mensuelles')}} AS nm
ON j.code_bss = nm.code_bss
AND EXTRACT (MONTH FROM j.date_mesure) = nm.mois
