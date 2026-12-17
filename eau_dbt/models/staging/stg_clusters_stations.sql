SELECT 
    code_bss, 
    cluster, 
    profil 
FROM {{ source('ml', 'ml_clusters_stations') }}