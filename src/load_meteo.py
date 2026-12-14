from datetime import date
import logging
import duckdb
import glob


logging.basicConfig(
     filename="logs/pipeline.log",
     level=logging.INFO,
     format="%(asctime)s %(levelname)-8s %(message)s",
     encoding="utf-8",
)


con = duckdb.connect("data/eau_secheresse.duckdb")
#Chargement des données météo dans la table raw_meteo.duckdb
con.execute ("""
    CREATE TABLE IF NOT EXISTS raw_meteo (
    code_bss TEXT,
    date DATE,
    precipitation_sum DOUBLE,
    et0_fao_evapotranspiration DOUBLE,
    PRIMARY KEY (code_bss, date)
    )
""")

con.execute("SELECT COUNT(*) FROM raw_meteo")
compteur_avant = con.fetchone()[0]
liste_incr_meteo = sorted(glob.glob("data/brut/meteo_*.json"))
if not liste_incr_meteo: 
    message = f"Fichiers météo absents : {liste_incr_meteo}"
    logging.error(message)
    raise ValueError(message)
elif date.today().isoformat() not in liste_incr_meteo[-1] :  
    message = f"Fichier météo ancien : {liste_incr_meteo[-1]}"
    logging.error(message)
    raise ValueError(message)
else : 
    fichier_meteo = liste_incr_meteo[-1]
con.execute(f"""SELECT COUNT(*) FROM (SELECT code_bss, UNNEST(daily.time)::DATE AS date, UNNEST(daily.precipitation_sum) AS precipitation_sum,UNNEST(daily.et0_fao_evapotranspiration) AS et0_fao_evapotranspiration
            FROM read_json_auto('{fichier_meteo}'))""")
nb_recues = con.fetchone()[0]
logging.info(f"Nombre de données météo du fichier {fichier_meteo} à ajouter dans la base : {nb_recues}")
con.execute(f"""INSERT OR REPLACE INTO raw_meteo (code_bss, date, precipitation_sum, et0_fao_evapotranspiration)
                SELECT code_bss, UNNEST(daily.time)::DATE AS date, UNNEST(daily.precipitation_sum) AS precipitation_sum,UNNEST(daily.et0_fao_evapotranspiration) AS et0_fao_evapotranspiration
                FROM read_json_auto('{fichier_meteo}')""")
con.execute(f"SELECT COUNT(*) FROM raw_meteo")
compteur_apres = con.fetchone()[0]
ajoutee = compteur_apres - compteur_avant
logging.info(f"Nouvelles données météo chargées : {ajoutee} sur un total de {compteur_apres}")

con.close()
