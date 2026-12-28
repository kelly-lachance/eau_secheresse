import duckdb


con = duckdb.connect("ci/ci.duckdb")
con.execute("""DROP TABLE IF EXISTS raw_stations""")
con.execute("""DROP TABLE IF EXISTS raw_chroniques""")
con.execute("""DROP TABLE IF EXISTS raw_meteo""")
con.execute("""DROP TABLE IF EXISTS ml_clusters_stations""")

con.execute ("""
    CREATE TABLE IF NOT EXISTS raw_stations (
    code_bss TEXT PRIMARY KEY,
    date_debut_mesure DATE,
    date_fin_mesure DATE,
    code_commune_insee TEXT,
    nom_commune TEXT,
    x DOUBLE,
    y DOUBLE,
    altitude_station DOUBLE,
    nb_mesures_piezo INTEGER,
    code_departement TEXT,
    nom_departement TEXT,
    profondeur_investigation DOUBLE
    )
""")


con.execute ("""
    CREATE TABLE IF NOT EXISTS raw_chroniques (
    code_bss TEXT,
    date_mesure DATE,
    timestamp_mesure BIGINT,
    niveau_nappe_eau DOUBLE,
    qualification TEXT,
    profondeur_nappe DOUBLE,
    PRIMARY KEY (code_bss, date_mesure)
    )
""")


con.execute ("""
    CREATE TABLE IF NOT EXISTS raw_meteo (
    code_bss TEXT,
    date DATE,
    precipitation_sum DOUBLE,
    et0_fao_evapotranspiration DOUBLE,
    PRIMARY KEY (code_bss, date)
    )
""")

con.execute("""
CREATE TABLE IF NOT EXISTS ml_clusters_stations (
code_bss TEXT PRIMARY KEY, 
cluster INT, 
profil TEXT)
""")

con.close()