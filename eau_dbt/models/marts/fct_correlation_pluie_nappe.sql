WITH correlation AS (
SELECT nm.code_bss, CORR(ecart_moyen_m, anomalie_pe_3m) AS corr_3m, CORR(ecart_moyen_m, anomalie_pe_6m) AS corr_6m, CORR(ecart_moyen_m, anomalie_pe_12m) AS corr_12m, CORR(ecart_moyen_m, anomalie_pe_24m) AS corr_24m, COUNT(*) AS nb_mois
FROM {{ref('fct_niveaux_mensuels')}} AS nm
INNER JOIN {{ref('int_meteo_anomalie')}} AS ma
ON nm.code_bss = ma.code_bss
AND nm.mois = ma.mois
GROUP BY nm.code_bss
)

SELECT code_bss, corr_3m, corr_6m, corr_12m, corr_24m, nb_mois, GREATEST(corr_3m,corr_6m,corr_12m, corr_24m) AS meilleure_corr, 
CASE WHEN GREATEST(corr_3m,corr_6m,corr_12m,corr_24m) = corr_3m THEN 3 
WHEN GREATEST(corr_3m,corr_6m,corr_12m,corr_24m) = corr_6m THEN 6 
WHEN GREATEST(corr_3m,corr_6m,corr_12m,corr_24m) = corr_12m THEN 12 
ELSE 24 END AS meilleure_duree
FROM correlation
