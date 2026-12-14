{% if target.type == 'snowflake' %}
SELECT 
v:code_bss::STRING AS code_bss,
f.value::DATE AS date_mesure,
v:daily.precipitation_sum[f.index]::FLOAT AS pluie_mm,
v:daily.et0_fao_evapotranspiration[f.index]::FLOAT AS et0_mm,
v:daily.precipitation_sum[f.index]::FLOAT - v:daily.et0_fao_evapotranspiration[f.index]::FLOAT AS pluie_efficace_mm
FROM {{source('brut','raw_meteo')}},
LATERAL FLATTEN(input => v:daily.time) f
QUALIFY ROW_NUMBER() OVER (PARTITION BY code_bss, date_mesure ORDER BY fichier DESC) =1


{% else %}
SELECT code_bss, date AS date_mesure, precipitation_sum AS pluie_mm, et0_fao_evapotranspiration AS et0_mm, precipitation_sum - et0_fao_evapotranspiration AS pluie_efficace_mm
FROM {{source('brut','raw_meteo')}}

{% endif %}