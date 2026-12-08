{#{% if target.type == 'snowflake' %}
SELECT v:code_bss::STRING AS code_bdd, v:date::DATE AS date_mesure, v:precipitation_sum::FLOAT AS precipitation_mm, v.et0_fao_evapotranspiration::FLOAT AS et0_fao_evapotranspiration_mm, (v.precipitation_sum::FLOAT - v.et0_fao_evapotranspiration::FLOAT) AS pluie_efficace_mm
FROM {{ source('brut','raw_meteo') }}
QUALIFY ROW_NUMBER() OVER (PARTITION BY code_bss, date ORDER BY fichier DESC) = 1


{% else %}#}
SELECT code_bss, date AS date_mesure, precipitation_sum AS pluie_mm, et0_fao_evapotranspiration AS et0_mm, precipitation_sum - et0_fao_evapotranspiration AS pluie_efficace_mm
FROM {{source('brut','raw_meteo')}}

{#{% endif %}#}