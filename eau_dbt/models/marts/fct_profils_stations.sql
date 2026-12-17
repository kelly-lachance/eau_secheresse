SELECT 
    d.code_bss, 
    d.code_commune_insee, 
    d.nom_commune,
    d.x AS longitude,
    d.y AS latitude,
    co.corr_3m, 
    co.corr_6m, 
    co.corr_12m, 
    co.corr_24m, 
    co.meilleure_corr,
    co.meilleure_duree,
    cl.cluster,
    cl.profil
FROM {{ref('dim_stations')}} AS d
LEFT JOIN {{ref('fct_correlation_pluie_nappe')}} AS co
ON d.code_bss = co.code_bss
LEFT JOIN {{ref('stg_clusters_stations')}} AS cl
ON co.code_bss = cl.code_bss

