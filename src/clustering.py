import duckdb
import logging
from sklearn.cluster import KMeans
import pandas as pd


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
print("Nombre de station")
print(df["cluster"].value_counts())
print(" ")
print("Moyenne des clusters")
print(df.groupby("cluster")[X.columns].mean())
print(pd.crosstab(df["cluster"], df["meilleure_duree"]))


noms = {
    0: "réactives",
    1: "peu liées à la pluie",
    2: "inertielles",
}
df["profil"] = df["cluster"].map(noms)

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
