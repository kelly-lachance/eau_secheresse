{% if target.type == 'snowflake' %}
SELECT v:code_bss::STRING AS code_bss, 
v:date_debut_mesure::DATE AS date_debut_mesure, 
v:date_fin_mesure::DATE AS date_fin_mesure, 
v:code_commune_insee::STRING AS code_commune_insee, 
v:nom_commune::STRING AS nom_commune,
v:x::FLOAT AS x,
v:y::FLOAT AS y,
v:altitude_station::FLOAT AS altitude_station,
v:nb_mesures_piezo::INT AS nb_mesures_piezo,
v:code_departement::STRING AS code_departement,
v:nom_departement::STRING AS nom_departement,
v:profondeur_investigation::FLOAT AS profondeur_investigation
FROM {{source('brut','raw_stations')}}
QUALIFY ROW_NUMBER() OVER (PARTITION BY code_bss ORDER BY fichier DESC) =1

{% else %}
SELECT code_bss,date_debut_mesure,date_fin_mesure,code_commune_insee,nom_commune,x,y,altitude_station,nb_mesures_piezo,code_departement,nom_departement,profondeur_investigation
FROM {{source('brut','raw_stations')}}

{% endif %}