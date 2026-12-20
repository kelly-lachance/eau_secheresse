SELECT n.code_bss, d.nom_commune, n.mois, n.niveau_moyen_m, n.ecart_moyen_m, m.cumul_pluie_efficace_mm, m.pe_12m, m.pe_24m, me.nb_jours
FROM {{ref('fct_niveaux_mensuels')}} AS n
LEFT JOIN {{ref('int_meteo_cumul')}} AS m
ON n.code_bss = m.code_bss
AND n.mois = m.mois
LEFT JOIN {{ref('int_meteo_mensuelle')}} AS me
ON n.code_bss = me.code_bss
AND n.mois = me.mois
JOIN {{ref('dim_stations')}} AS d
ON n.code_bss = d.code_bss
WHERE n.mois >= DATE '2015-01-01'