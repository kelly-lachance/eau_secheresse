import duckdb
import logging
from sklearn.cluster import KMeans
import pandas as pd
from sklearn.metrics import silhouette_score

logging.basicConfig(
     filename="logs/pipeline.log",
     level=logging.INFO,
     format="%(asctime)s %(levelname)-8s %(message)s",
     encoding="utf-8",
)

con = duckdb.connect("data/eau_secheresse.duckdb")

df = con.sql("""SELECT code_bss, corr_3m, corr_6m, corr_12m, corr_24m, meilleure_duree FROM fct_correlation_pluie_nappe""").df()
logging.info(f"Clustering : {df.shape[0]} stations chargées")

#cf script clusteinrg_choix : k = 3 : compromis entre le coude de l'inertie (3-4) et la silhouette, encore élevée à 3 (0,43) avant de chuter à 4

X = df.drop(columns=["code_bss","meilleure_duree"])

modele = KMeans(n_clusters=3, random_state=42, n_init=10)
modele.fit(X)

df["cluster"] = modele.labels_
logging.info("Nombre de station")
logging.info(f"Nombre de station : {df["cluster"].value_counts()}")
moyennes_clusters = df.groupby("cluster")[X.columns].mean()
moyennes_clusters["moyenne"] = moyennes_clusters.mean(axis = 1)
logging.info(f"Moyenne des clusters : {moyennes_clusters}")
logging.info(f"Meilleure duree par cluster : {pd.crosstab(df["cluster"], df["meilleure_duree"])}")

# Logique de nommage dynamique
noms = {}
peu_liee_id = moyennes_clusters["moyenne"].idxmin()
noms[peu_liee_id] = "peu liées à la pluie"

# Parmi les restants, celui qui a la plus forte corr_3m est « réactives »
restants = moyennes_clusters.drop(peu_liee_id)
reactive_id = restants["corr_3m"].idxmax()
noms[reactive_id] = "réactives"

#le dernier est « inertielles
inertielle_id = restants.drop(reactive_id).index[0]
noms[inertielle_id] = "inertielles"

df["profil"] = df["cluster"].map(noms)

logging.info(f"Nommage des clusters : {noms}")

#garde_fous sur la représentativité des clusters
if moyennes_clusters.loc[peu_liee_id, "moyenne"] > 0.3:
    message = f"Garde-fou 1 : le groupe 'peu liées' a une corrélation moyenne de {moyennes_clusters.loc[peu_liee_id, 'moyenne']:.2f} (attendu < 0,3)"
    logging.error(message)
    raise ValueError(message)
ecart_inertielle_id = moyennes_clusters.loc[inertielle_id, "corr_24m"] - moyennes_clusters.loc[inertielle_id, "corr_3m"]
ecart_reactive_id = moyennes_clusters.loc[reactive_id, "corr_24m"] - moyennes_clusters.loc[reactive_id, "corr_3m"]
if ecart_inertielle_id < ecart_reactive_id:
    message = f"Garde-fou 2: écart 24m - 3m groupe inertielle = {ecart_inertielle_id:.2f} < écart 24m - 3m groupe réactive = {ecart_reactive_id:.2f}"
    logging.error(message)
    raise ValueError(message)

logging.info (f"Silhouette du modele : {silhouette_score(X, modele.labels_):.2f}")

#On charge les informations dans la base ml_cluster_stations en local
con.sql("""CREATE OR REPLACE TABLE ml_clusters_stations AS SELECT code_bss, cluster, profil FROM df""")
con.execute("SELECT COUNT(*) FROM ml_clusters_stations")
compteur = con.fetchone()[0]
if compteur == len(df): 
    logging.info(f"Chargement des profils des nappes : information chargée pour {compteur} stations")
else:
    message = f"Le chargement est incomplet : {compteur} lignes chargées sur {len(df)} attendues"
    logging.error(message)
    raise ValueError(message)

con.close()