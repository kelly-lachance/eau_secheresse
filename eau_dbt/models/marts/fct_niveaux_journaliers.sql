{{config(
    materialized='incremental', 
    unique_key=['code_bss', 'date_mesure'],
    partition_by=({'field': 'date_mesure', 'data_type': 'date', 'granularity': 'month'} if target.type =='bigquery' else none),
    cluster_by=['code_bss']
    )}}

SELECT c.code_bss, c.date_mesure, c.niveau_ngf_m, c.qualification, c.profondeur_m
FROM {{ref('stg_chroniques')}} AS c
JOIN {{ref('dim_stations')}} AS d
ON c.code_bss = d.code_bss
{%if is_incremental() %}
WHERE date_mesure >= (SELECT {{ dbt.dateadd('day', -30, 'MAX(date_mesure)') }} FROM {{ this }})
{% endif %}
