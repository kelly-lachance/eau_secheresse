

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

SELECT d.code_bss, d.code_commune_insee, d.nom_commune, d.x, d.y, d.code_departement, d.nom_departement, l.derniere_mesure, l.niveau_du_jour, l.ecart_m, l.ecart_standardise, {{ dbt.datediff('l.derniere_mesure', 'current_date', 'day') }} AS nb_jours_depuis_derniere_mesure,
CASE WHEN {{ dbt.datediff('l.derniere_mesure', 'current_date', 'day') }} <= 30 THEN 'a jour' ELSE 'muette' END AS status_donnee,
CASE WHEN {{ dbt.datediff('l.derniere_mesure', 'current_date', 'day') }} > 30 THEN 'muette'
WHEN l.ecart_standardise IS NULL THEN 'indéterminé'
WHEN l.ecart_standardise < -1 THEN 'sous la normale' 
WHEN l.ecart_standardise > 1 THEN 'au-dessus de la normale'
ELSE 'proche de la normale' END AS classe_etat,
CASE WHEN {{ dbt.datediff('l.derniere_mesure', 'current_date', 'day') }} > 30 THEN 4
WHEN l.ecart_standardise IS NULL THEN 5
WHEN l.ecart_standardise < -1 THEN 1
WHEN l.ecart_standardise > 1 THEN 3
ELSE 2 END AS ordre_classe
FROM {{ref('dim_stations')}} AS d
JOIN ligne AS l
ON l.code_bss = d.code_bss

