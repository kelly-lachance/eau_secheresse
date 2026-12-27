SELECT code_bss, profil, 3 AS duree_mois, corr_3m AS correlation
FROM {{ref('fct_profils_stations')}}

UNION ALL

SELECT code_bss, profil, 6 AS duree_mois, corr_6m AS correlation
FROM {{ref('fct_profils_stations')}}

UNION ALL

SELECT code_bss, profil, 12 AS duree_mois, corr_12m AS correlation
FROM {{ref('fct_profils_stations')}}

UNION ALL

SELECT code_bss, profil, 24 AS duree_mois, corr_24m AS correlation
FROM {{ref('fct_profils_stations')}}
