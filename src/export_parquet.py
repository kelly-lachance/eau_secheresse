import duckdb
import logging

logging.basicConfig(
     filename="logs/pipeline.log",
     level=logging.INFO,
     format="%(asctime)s %(levelname)-8s %(message)s",
     encoding="utf-8",
)

def verifier_export(table, chemin) : 
    con.execute(f"SELECT COUNT(*) FROM {table}")
    compteur_avant = con.fetchone()[0]
    con.execute(f"SELECT COUNT(*) FROM read_parquet('{chemin}')")
    compteur_apres = con.fetchone()[0]
    if compteur_avant == compteur_apres : 
        logging.info(f"Succès : Nombre de lignes chargées de {table} dans la base parquet = {compteur_apres} sur {compteur_avant} lignes initiales")
    else: 
        message = f"Erreur : Nombre de lignes chargées de {table} dans la base parquet = {compteur_apres} sur {compteur_avant} lignes initiales"
        logging.error(message)
        raise ValueError(message)
    
con = duckdb.connect("data/eau_secheresse.duckdb", read_only=True)

#exporte raw_stations en un seul fichier format parquet
con.execute("""COPY (SELECT *  FROM raw_stations)
TO 'data/lake/stations.parquet'
(FORMAT parquet);""")

#exporte raw_chroniques en fichiers partitionnés par année, format parquet
con.execute("""COPY (SELECT *, YEAR(date_mesure) AS annee FROM raw_chroniques)
TO 'data/lake/chroniques'
(FORMAT parquet, PARTITION_BY (annee), OVERWRITE true);""")

#exporte raw_meteo en fichiers partitionnés par année, format parquet
con.execute("""COPY (SELECT *, YEAR(date) AS annee FROM raw_meteo)
TO 'data/lake/meteo'
(FORMAT parquet, PARTITION_BY (annee), OVERWRITE true);""")


#exporte clusters au format parquet
con.execute("""COPY (SELECT * FROM ml_clusters_stations)
TO 'data/lake/clusters.parquet'
(FORMAT parquet);""")

verifier_export('raw_stations','data/lake/stations.parquet')
verifier_export('raw_chroniques','data/lake/chroniques/**/*.parquet')
verifier_export('raw_meteo','data/lake/meteo/**/*.parquet')
verifier_export('ml_clusters_stations','data/lake/clusters.parquet')

con.close()



