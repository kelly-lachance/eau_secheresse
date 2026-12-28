{{config(materialized='incremental', unique_key=['code_bss', 'date_mesure'])}}

SELECT c.code_bss, c.date_mesure, c.niveau_ngf_m, c.qualification, c.profondeur_m
FROM {{ref('stg_chroniques')}} AS c
JOIN {{ref('dim_stations')}} AS d
ON c.code_bss = d.code_bss
{%if is_incremental() %}
WHERE c.date_mesure >= (SELECT MAX(date_mesure) - INTERVAL '30 days' FROM {{ this }})
{% endif %}
