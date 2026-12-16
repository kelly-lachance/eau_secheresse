import duckdb
import logging
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
import matplotlib.pyplot as plt


logging.basicConfig(
     filename="logs/pipeline.log",
     level=logging.INFO,
     format="%(asctime)s %(levelname)-8s %(message)s",
     encoding="utf-8",
)

con = duckdb.connect("data/eau_secheresse.duckdb" , read_only = True)

df = con.sql("""SELECT code_bss, corr_3m, corr_6m, corr_12m, corr_24m FROM fct_correlation_pluie_nappe""").df()
logging.info(f"Clustering : {df.shape[0]} stations chargées")
print(df.shape)
print(df.isna().sum())
print(df.describe())

#On initie X pour le ML

X = df.drop(columns="code_bss")
inerties = []
scores = []
for k in range(2,11) : 
    modele = KMeans(n_clusters=k, random_state=42, n_init=10)
    modele.fit(X)
    inerties.append(modele.inertia_)                     
    scores.append(silhouette_score(X, modele.labels_))

plt.plot(range(2,11),inerties,marker="o")
plt.xlabel("nombre de groupes k")
plt.ylabel("inertie")
plt.title("Inertie selon le nombre de groupes")
plt.savefig("docs/coude.png")
plt.show()

plt.plot(range(2,11),scores,marker="o")
plt.xlabel("nombre de groupes k")
plt.ylabel("score de silhouette")
plt.title("Score de silhouette selon le nombre de groupe")
plt.savefig("docs/silhouette.png")
plt.show()

con.close()