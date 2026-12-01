{% if target.type == 'snowflake' %}
SELECT v:code_bss::STRING AS code_bss, v:date_mesure::DATE AS date_mesure, v:niveau_nappe_eau::FLOAT AS niveau_ngf_m, v:qualification::STRING AS qualification, v:profondeur_nappe::FLOAT AS profondeur_m
FROM {{ source('brut','raw_chroniques') }}
QUALIFY ROW_NUMBER() OVER (PARTITION BY code_bss, date_mesure ORDER BY fichier DESC) =1


{% else %}
SELECT code_bss, date_mesure, niveau_nappe_eau AS niveau_ngf_m, qualification,profondeur_nappe AS profondeur_m
FROM {{source('brut','raw_chroniques')}}

{% endif %}