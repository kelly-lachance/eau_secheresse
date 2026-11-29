{{ config(materialized='table') }}

WITH derniere AS (
    SELECT code_bss, MAX(date_mesure) AS derniere_mesure
    FROM {{ref('fct_ecart_normale')}}
    GROUP BY code_bss 
),

ligne AS (
SELECT e.code_bss, de.derniere_mesure, e.niveau_du_jour, e.ecart_m, e.ecart_standardise
FROM {{ref('fct_ecart_normale')}} AS e
JOIN derniere AS de
ON e.code_bss = de.code_bss
AND e.date_mesure = de.derniere_mesure
)

SELECT d.code_bss, d.code_commune_insee, d.nom_commune, d.x, d.y, d.code_departement, d.nom_departement, l.derniere_mesure, l.niveau_du_jour, l.ecart_m, l.ecart_standardise, (current_date - l.derniere_mesure) AS nb_jours_depuis_derniere_mesure,
CASE WHEN (current_date - l.derniere_mesure) <= 30 THEN 'a jour' ELSE 'muette' END AS status_donnee
FROM {{ref('dim_stations')}} AS d
JOIN ligne AS l
ON l.code_bss = d.code_bss

