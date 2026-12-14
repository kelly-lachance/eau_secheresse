import json
import duckdb
from datetime import date, timedelta, datetime
from api_hubeau import appeler_api
import logging
import time

logging.basicConfig(
     filename="logs/pipeline.log",
     level=logging.INFO,
     format="%(asctime)s %(levelname)-8s %(message)s",
     encoding="utf-8",

)


con = duckdb.connect("data/eau_secheresse.duckdb")
URL_METEO = "https://archive-api.open-meteo.com/v1/archive"
derniere_date = "2015-01-01"
daily = "precipitation_sum,et0_fao_evapotranspiration"
timezone = "Europe/Paris"


con.execute("""SELECT code_bss, x, y FROM raw_stations 
WHERE date_debut_mesure <= '2016-01-01'
  AND date_fin_mesure  >= '2026-01-01'
  AND nb_mesures_piezo >= 3300""")
stations = con.fetchall()

con.execute("""SELECT code_bss, MAX(date) FROM raw_meteo
GROUP BY code_bss""")
date_max_meteo = con.fetchall()
date_meteo = {}
for code_bss, derniere_date in date_max_meteo :
    date_meteo[code_bss] = derniere_date
  
con.close()
logging.info(f"{len(stations)} stations suivies")


mesures_meteo = []
nb_stations_interrogees = 0
for code_bss, x, y in stations : 
    parametres_meteo = {"latitude" : y, "longitude" : x, "start_date" : date_meteo.get(code_bss, "2015-01-01"), "end_date" : date.today() - timedelta(days=7), "daily" : daily,"timezone": timezone } 
    reponse = appeler_api(URL_METEO,parametres_meteo)
    donnees_meteo = reponse.json()
    donnees_meteo["code_bss"] = code_bss
    mesures_meteo.append(donnees_meteo)
    nb_stations_interrogees+= 1
    time.sleep(1)
    
if nb_stations_interrogees == len(stations): 
    logging.info(f"Le chargement est complet, vous avez chargé {nb_stations_interrogees}  / {len(stations)} stations")
else : 
    message = f"Le chargement est incomplet, vous avez chargé {nb_stations_interrogees} / {len(stations)} stations"
    logging.error(message)
    raise ValueError(message)

compteur = 0
for d in mesures_meteo :
    if len(d["daily"]["time"]) != 0 :
         compteur += len(d["daily"]["time"])    
    else : 
         message = f"Problème lors du chargement des données, le compteur des données météo est à 0 pour la station {d["code_bss"]}"
         logging.error(message)
         raise ValueError(message)
logging.info(f"Total de nouvelles données reçues : {compteur}")

horodatage = datetime.now().strftime("%Y-%m-%d_%H%M%S")
mon_fichier_meteo = f"data/brut/meteo_{horodatage}.json"
with open(mon_fichier_meteo, "w", encoding="utf-8") as f:
        json.dump(mesures_meteo, f, ensure_ascii=False, indent=2)
logging.info(f"Données écrites dans {mon_fichier_meteo}")

