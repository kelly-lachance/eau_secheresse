{{ config(materialized='table') }}

SELECT code_bss, DATE_TRUNC('MONTH', date_mesure)::DATE AS mois, SUM(pluie_mm)AS cumul_pluie_mm, SUM(et0_mm) AS cumul_et0_mm, SUM(pluie_efficace_mm) AS cumul_pluie_efficace_mm, COUNT(*) AS nb_jours
FROM {{ref('stg_meteo')}}
GROUP BY mois, code_bss