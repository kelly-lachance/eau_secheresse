SELECT code_bss, mois,
pe_3m - AVG(pe_3m) OVER(PARTITION BY code_bss, EXTRACT (MONTH FROM mois)) AS anomalie_pe_3m,
pe_6m - AVG(pe_6m) OVER(PARTITION BY code_bss, EXTRACT (MONTH FROM mois)) AS anomalie_pe_6m,
pe_12m - AVG(pe_12m) OVER(PARTITION BY code_bss, EXTRACT (MONTH FROM mois)) AS anomalie_pe_12m,
pe_24m - AVG(pe_24m) OVER(PARTITION BY code_bss, EXTRACT (MONTH FROM mois)) AS anomalie_pe_24m
FROM {{ref('int_meteo_cumul')}}
