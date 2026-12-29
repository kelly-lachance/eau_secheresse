# Eau & sécheresse : suivi des nappes phréatiques d'Île-de-France

Pipeline de données **ELT** qui collecte chaque jour le niveau des nappes phréatiques franciliennes depuis l'API publique **Hub'Eau**. Il les historise dans une base locale **DuckDB**, les transforme avec **dbt** en indicateurs de sécheresse, et le même projet dbt tourne aussi dans l'entrepôt cloud **Snowflake**. Chaque jour, les tables brutes sont aussi exportées en **Parquet** dans un data lake **Google Cloud Storage**, lisible depuis **BigQuery**, où le même projet dbt tourne aussi. Un dashboard **Power BI**, branché sur les marts BigQuery, montre l'état des nappes, leurs profils de réaction à la pluie et l'histoire de chaque station.

> Projet personnel de data engineering, construit pas à pas. Ingénieure agronome de formation, j'ai choisi un sujet où la donnée sert directement un enjeu agricole et environnemental : la disponibilité de l'eau souterraine.

---

## Pourquoi ce projet ?

Les nappes phréatiques alimentent l'irrigation, l'eau potable et les cours d'eau en été. Suivre leur niveau dans le temps permet de repérer une sécheresse qui s'installe, bien avant qu'elle soit visible en surface. Le réseau national de piézomètres (ADES / BRGM) publie ces mesures en open data via l'API Hub'Eau. Ce projet les transforme en un jeu de données propre, historisé et mis à jour automatiquement.

## Architecture

```
API Hub'Eau (piézométrie) ─┐
                           ├─> Python (extract + load) ─> DuckDB
API Open-Meteo (pluie)  ───┘          │                       │
                                      │              dbt : staging -> marts + tests
                    orchestration Prefect (quotidienne)       │   (DuckDB local + Snowflake)
                         │
                         └─> export Parquet ─> Cloud Storage (data lake) ─> BigQuery (tables externes)
                                                                              │  dbt (marts)
                                                                              └─> Power BI
```

Principe **ELT** : on stocke d'abord la donnée **brute**, telle que l'API la renvoie (fichiers JSON puis tables `raw_*`), et on ne la transforme qu'ensuite. Si une règle de calcul change, il suffit de rejouer la transformation sans réinterroger l'API.

## Avancement

| Étape | Statut |
|---|---|
| 1. Exploration de l'API, extraction et chargement brut | ✅ terminé (22/11/2026) |
| 2. Ingestion fiable et incrémentale, migration vers DuckDB | ✅ terminé (28/11/2026) |
| 3. Transformations dbt (staging, faits/dimensions, tests), cible Snowflake | ✅ terminé (01/12/2026) |
| 4. Croisement avec la météo (Open-Meteo), orchestration Prefect, clustering KMeans | ✅ terminé (17/12/2026) |
| 5. Cloud : data lake sur GCP (Cloud Storage, Parquet), dbt sur BigQuery | ✅ terminé (20/12/2026) |
| 6. Restitution Power BI sur BigQuery | ✅ terminé (26/12/2026) |
| 7. Finalisation : nettoyage du code, vérification des 3 cibles dbt | ✅ terminé (27/12/2026) |
| 8. Travail en équipe : branches + pull requests, fraîcheur des sources, intégration continue (GitHub Actions) | ✅ terminé (28/12/2026) |

## Les données en chiffres (au 28/11/2026)

- **6 471 stations** piézométriques référencées en Île-de-France (8 départements).
- **64 stations retenues** pour le suivi : un historique d'au moins 10 ans, encore actives en 2026 et au moins 3 300 mesures.
- **635 236 mesures** journalières en base, une par station et par jour : 634 890 issues du chargement initial de l'historique, le reste ajouté par les passages incrémentaux quotidiens depuis le 24/11/2026. Certaines séries remontent à plus de 50 ans, comme celle de la station 01825X0091/P1 à Mareil-le-Guyon (78), suivie depuis 1972.

| Département | Stations référencées | Stations retenues |
|---|---:|---:|
| 75 Paris | 2 069 | 1 |
| 77 Seine-et-Marne | 1 256 | 35 |
| 78 Yvelines | 177 | 11 |
| 91 Essonne | 146 | 11 |
| 92 Hauts-de-Seine | 1 053 | 0 |
| 93 Seine-Saint-Denis | 707 | 0 |
| 94 Val-de-Marne | 623 | 0 |
| 95 Val-d'Oise | 440 | 6 |

Paris et la petite couronne comptent beaucoup de stations, mais presque aucune ne passe le filtre. Il s'agit probablement de points de mesure ponctuels (chantiers, études), dont l'historique est trop court ou interrompu. C'est pourquoi la grande couronne concentre les stations retenues.

## Ce qui est en place

### Extraction (`src/extract.py`, `src/extract_chroniques.py`, module commun `src/api_hubeau.py`)
- Appels à l'API Hub'Eau avec `requests` : paramètres, en-tête `User-Agent` et délai d'attente maximal (timeout).
- **Pagination** complète : on suit le lien `next` jusqu'à `null`, avec un garde-fou sur le nombre maximal de pages.
- **Relances automatiques** (`appeler_api`) : 3 tentatives espacées de 15 s en cas de timeout, d'erreur serveur 5xx ou de problème réseau. Une erreur 4xx arrête tout de suite le script, car c'est la requête qu'il faut corriger.
- **Contrôles qualité** : le nombre de lignes reçues doit égaler le `count` annoncé par l'API, et le nombre de fichiers produits doit égaler le nombre de stations suivies.
- Les réponses brutes sont sauvegardées en JSON dans `data/brut/` (non versionné).
- **Mode incrémental** : pour chaque station, le script lit en base la date de la dernière mesure (`MAX(date_mesure)`) et ne demande à l'API que les mesures à partir de cette date. Chaque passage écrit **un seul fichier daté** regroupant toutes les stations (`chroniques_incr_<AAAA-MM-JJ>.json`) : l'historique brut reste intact, et chaque mesure porte sa propre clé (station + date).
- **Garde-fou contre l'échec silencieux** : si aucune des 64 stations ne renvoie de mesure, le script s'arrête en erreur au lieu d'afficher « OK ».

### Chargement (`src/load.py`)
- Base DuckDB `data/eau_secheresse.duckdb` (un seul fichier, sans serveur) avec deux tables brutes :
  - `raw_stations` : clé primaire `code_bss` ;
  - `raw_chroniques` : **clé primaire composite** (`code_bss`, `date_mesure`), soit une mesure par station et par jour.
- Chargement **idempotent** avec `INSERT OR REPLACE` : relancer le script ne crée jamais de doublon.
- Lecture du JSON **directement en SQL** avec `read_json_auto` : plus de boucle Python ni d'`executemany`, le fichier du jour est chargé en une seule requête `INSERT OR REPLACE ... SELECT`.
- Types stricts : dates en `DATE`, coordonnées et niveaux en `DOUBLE`, horodatage en `BIGINT` (millisecondes).
- La liste des stations suivies est **calculée en SQL** à partir de `raw_stations`, et non écrite en dur.
- **Contrôle du chargement incrémental** : le nombre de mesures reçues est compté dans le fichier, puis un `COUNT` avant et après le chargement vérifie `0 ≤ lignes ajoutées ≤ mesures reçues`. Le journal indique les mesures reçues, ajoutées et remplacées : au moins 64 remplacements sont attendus à chaque passage, un par station, à cause du chevauchement volontaire d'un jour.
- Le script s'arrête en erreur si le fichier du jour est absent. Il signale ensuite en `WARNING` les stations sans mesure depuis plus de 30 jours (16 au 28/11).
- **Validé en conditions réelles** : sous SQLite le 24/11/2026 (ce premier passage a révélé 15 doublons, corrigés, voir ci-dessous), puis sous DuckDB le 28/11/2026 (181 mesures reçues, 117 ajoutées, 64 remplacées ; une relance automatique de l'API a réussi à la 3e tentative).

### Météo (`src/extract_meteo.py`, `src/load_meteo.py`)
- **Pluie et évapotranspiration de référence (ET₀)** journalières, depuis l'API historique **Open-Meteo**, aux coordonnées de chacune des 64 stations, depuis le 01/01/2015 : un an de marge avant les mesures de nappe, car la pluie met des mois à atteindre une nappe inertielle.
- **Format différent de Hub'Eau** : l'API renvoie les données en colonnes (une liste par variable). Le chargement les remet en lignes avec `UNNEST` en SQL, dans `raw_meteo` (clé : station + date).
- **Incrémental** : chaque station repart de sa dernière date déjà chargée, avec une semaine de décalage sur aujourd'hui (l'archive météo est publiée avec quelques jours de retard). Le premier passage a récupéré 278 208 jours, le suivant 384 (dont 64 remplacés), en moins de 2 minutes au lieu de 16.
- **Contrôles** : nombre de stations interrogées, aucune station sans données, nombre de jours reçus comparé au nombre attendu (jours × stations), comptage reçues / ajoutées en base. Un second chargement du même fichier n'ajoute aucune ligne (idempotence vérifiée).

### Migration vers DuckDB (`src/init_duckdb.py`)
- Reconstruction complète de la base DuckDB **à partir des seuls fichiers bruts**, sans réinterroger l'API : `read_json_auto` lit les fichiers JSON directement en SQL.
- Les fichiers de mesures sont chargés **un par un, dans l'ordre chronologique** (historique, puis incrémentaux triés par date) : avec `INSERT OR REPLACE`, la dernière version chargée d'une mesure gagne, donc une correction ne peut jamais être écrasée par une version provisoire plus ancienne.
- **Migration vérifiée** en comparant les deux bases avec `EXCEPT` (DuckDB lit la base SQLite via `ATTACH`) : mêmes 635 105 couples (station, date), zéro écart.
- Ce script sert désormais de **full refresh** (reconstruction en cas de base corrompue ou de changement de schéma), à côté du chargement incrémental quotidien. Il supprime puis recrée les trois tables brutes (stations, mesures, météo) : le 07/12/2026, il a reconstruit 6 471 stations, 635 236 mesures et 278 528 jours de météo à l'identique, uniquement depuis `data/brut/`.
- Tout le pipeline quotidien (`extract_chroniques.py` et `load.py`) lit et écrit désormais dans DuckDB ; SQLite n'est plus utilisé.

### Transformations dbt (`eau_dbt/`)
Le **T** de l'ELT : des modèles SQL versionnés, que dbt exécute dans DuckDB dans l'ordre de leurs dépendances (`source()`, `ref()`), puis qu'il teste.

![Graphe des modèles dbt (dbt docs)](docs/dbt_lineage.png)

```
raw_stations ──> stg_stations ──> dim_stations ──────────────────────────────┐
raw_chroniques ─> stg_chroniques ─> fct_niveaux_journaliers ─> int_normales_mensuelles
                                         │                                    │
                                         └─────────> fct_ecart_normale <──────┘ ──> etat_actuel_nappes
                                                           │
                                                   fct_niveaux_mensuels ──┐
raw_meteo ─> stg_meteo ─> int_meteo_mensuelle ─> int_meteo_cumul           ├─> fct_correlation_pluie_nappe
                                                   ─> int_meteo_anomalie ──┘
```

- **Trois couches**, matérialisées par dossier dans `dbt_project.yml` : `staging` et `intermediate` en vues, `marts` en tables.
- **Staging** (`stg_*`, vues) : une vue par table brute, avec des noms de colonnes explicites et leur unité (`niveau_ngf_m`, `profondeur_m`, `pluie_efficace_mm`). `stg_meteo` calcule la **pluie efficace** du jour : pluie moins évapotranspiration, c'est-à-dire l'eau qui peut réellement s'infiltrer.
- **Modèle en étoile** (tables) : `dim_stations`, une ligne par station suivie (commune, département, coordonnées, altitude), porte la règle de sélection des 64 stations ; `fct_niveaux_journaliers`, une ligne par station et par jour, ne garde que les stations de la dimension. Une station qui sort du filtre disparaît donc automatiquement des tables finales.
- **Chargement incrémental** : `fct_niveaux_journaliers` est un modèle `incremental` (clé `code_bss` + `date_mesure`). Chaque passage ne retraite que les 30 derniers jours au lieu de réécrire 636 000 lignes : la fenêtre de rattrapage récupère les mesures provisoires republiées et celles des stations qui publient en retard, et la clé remplace les lignes déjà présentes au lieu de les dupliquer. `--full-refresh` reconstruit la table de zéro.
- **Indicateur de sécheresse** : `int_normales_mensuelles` calcule, pour chaque station et chaque mois, le niveau moyen et l'écart-type sur les années complètes passées ; `fct_ecart_normale` compare chaque mesure à la normale de son mois, en mètres (`ecart_m`) et en **écart standardisé** (`ecart_standardise`, écart divisé par l'écart-type), sur le principe de l'indicateur piézométrique standardisé (IPS) du BRGM.
- **Pluie et nappes** (couche `intermediate`) : `int_meteo_mensuelle` agrège la pluie efficace par mois ; `int_meteo_cumul` calcule des **cumuls glissants sur 3, 6, 12 et 24 mois** par fonctions de fenêtrage (`SUM() OVER (PARTITION BY station ORDER BY mois RANGE BETWEEN INTERVAL n MONTH PRECEDING AND CURRENT ROW)`), laissés à NULL tant que la fenêtre est incomplète ; `int_meteo_anomalie` les **désaisonnalise** en retirant la moyenne du même mois calendaire pour la station.
- **`fct_correlation_pluie_nappe`** : une ligne par station, avec la corrélation entre l'écart mensuel de la nappe à sa normale (`fct_niveaux_mensuels`) et l'anomalie de pluie efficace sur chaque durée (`CORR`), la meilleure corrélation (`GREATEST`) et la durée correspondante. C'est la base du futur clustering des stations.
- **`etat_actuel_nappes`** : une ligne par station avec sa dernière mesure, son écart à la normale, l'ancienneté de la mesure et un statut (`à jour` / `muette` au-delà de 30 jours). C'est la table que lira le dashboard.
- **Historique des états (snapshot)** : `snap_etat_nappes` photographie `etat_actuel_nappes` à chaque passage (stratégie `check` sur `classe_etat`) et n'ajoute une version que lorsque la classe d'une station change. On sait ainsi depuis quand une nappe est sous la normale ou muette (`dbt_valid_from`, `dbt_valid_to` vide pour l'état en cours). Historique démarré le 29/12/2026 ; c'est la seule table qu'un `--full-refresh` ne peut pas reconstruire.
- **Tests** : unicité du grain de chaque modèle (station, couple station + date ou station + mois), valeurs non nulles, intégrité entre faits et dimension (`relationships`), valeurs autorisées (`accepted_values`). Au 13/12/2026 : 13 modèles et 51 tests, tous au vert. `dbt build` construit et teste chaque modèle dans l'ordre, et ne reconstruit pas ce qui dépend d'un modèle en échec.

### Intégration continue (`.github/workflows/ci.yml`)
Chaque modification passe par une branche et une pull request. À chaque pull request, GitHub Actions vérifie automatiquement le projet sur une machine neuve, avant toute relecture :
- installation des dépendances exactes (`pip install -r requirements.txt`, versions figées, dont `dbt-core`) ;
- création d'une base DuckDB **vide mais avec la structure des tables brutes** (`ci/init_ci.py`) et d'une connexion dbt jetable sans aucun secret (`ci/profiles.yml`) ;
- `dbt build` : tous les modèles sont compilés et exécutés, et les tests tournent (PASS=92 au 28/12/2026).

Une erreur de code (SQL cassé, colonne renommée, `ref()` vers un modèle inexistant) fait passer la pull request au rouge avant qu'elle n'atteigne `main` ; testé volontairement avec un `ref('dim_station')` erroné. Sur des tables vides, les tests de données passent toujours : ce sont les tests du run quotidien et le contrôle de fraîcheur qui surveillent les données.

**Fraîcheur des sources** : `dbt source freshness` avertit si la dernière mesure de `raw_chroniques` a plus de 7 jours, et passe en erreur au-delà de 14 jours. Les seuils ont été calibrés après une vraie alerte : fin décembre 2026, Hub'Eau n'a rien publié pendant les fêtes alors que le pipeline tournait normalement.

### Orchestration (`flows/pipeline_quotidien.py`)
- Un flow **Prefect** enchaîne dix étapes quotidiennes, chacune dans sa propre task : extraction des chroniques, chargement, extraction météo, chargement météo, `dbt build --exclude source:ml+`, clustering, `dbt build --select source:ml+`, export Parquet, envoi du lake vers Cloud Storage (`gcloud storage rsync`), puis `dbt build --target bigquery` pour reconstruire les marts dans BigQuery à partir du lake à jour (environ 5 minutes en tout). Le clustering lit un mart dbt et dbt relit son résultat : on construit donc d'abord tout ce qui ne dépend pas du clustering, on relance le modèle, puis on reconstruit ce qui en dépend. Une même task `dbt_build` reçoit ses options en argument. Chaque task lance le script correspondant avec `subprocess.run(..., check=True)` : si un script s'arrête en erreur, la task échoue et les étapes suivantes ne sont pas exécutées.
- **Deux niveaux de relance** : `appeler_api` relance trois fois à 15 s d'intervalle (micro-coupures), et Prefect relance les tasks d'extraction deux fois à 10 min d'intervalle (pannes plus longues de l'API).
- **Une task ne doit jamais bloquer** : le 23/12, le `dbt build` sur BigQuery est resté figé sept heures (probablement une mise en veille du poste en pleine requête) avant d'échouer. Cet appel a désormais un délai maximal de 10 minutes et deux relances espacées d'une minute. Comme la task `dbt_build` sert trois fois dans le flow, ces options ne s'appliquent qu'à l'appel BigQuery, via `dbt_build.with_options(timeout_seconds=600, retries=2, retry_delay_seconds=60)`. Le DAG Airflow a le même garde-fou (`execution_timeout`, `retries`, `retry_delay`).
- **Planification** : le flow est servi par `.serve()` avec un déploiement `pipeline-quotidien` planifié par `Cron("0 9 * * *", timezone="Europe/Paris")`, soit tous les jours à 9 h, heure de Paris (Prefect raisonne en UTC par défaut). Le chemin de `dbt` est construit à partir de `sys.executable` pour toujours utiliser celui de l'environnement virtuel.
- **Version Airflow** (`dags/pipeline_quotidien_airflow.py`) : le même pipeline écrit en DAG Airflow, avec des `BashOperator` enchaînés par `>>`, des relances sur les deux extractions, un fuseau donné par la `start_date` (`pendulum`) et `catchup=False`, puisque l'extraction incrémentale rattrape déjà les jours manqués. Ce DAG n'est pas exécuté (Airflow demande Linux, via WSL ou Docker) : il sert à comparer les deux orchestrateurs.
- Le serveur Prefect local (`prefect server start`) conserve l'historique de chaque exécution : état, durée et logs de chaque étape. Un passage complet prend une dizaine de minutes, dont plus de la moitié pour les 64 appels à Hub'Eau.

### Clustering des stations (`src/clustering_choix_k.py`, `src/clustering.py`)
- **KMeans** (scikit-learn) sur le profil de réponse à la pluie de chaque station : ses quatre corrélations `corr_3m`, `corr_6m`, `corr_12m`, `corr_24m`, lues dans `fct_correlation_pluie_nappe`. Pas de standardisation : les quatre variables sont des corrélations, de même unité et de dispersion voisine (écarts-types de 0,25 à 0,33).
- `meilleure_duree` est volontairement **laissée hors du modèle** : elle est calculée à partir des corrélations, et elle sert ensuite à vérifier le résultat.
- **Choix de k = 3** : méthode du coude (l'inertie s'aplatit après 3-4 groupes) et score de silhouette (0,48 à k = 2, 0,43 à k = 3, 0,39 à k = 4). k = 3 est le meilleur compromis entre ces deux critères, et il s'interprète bien. `random_state` et `n_init=10` sont fixés pour la reproductibilité.
- **Nommage d'après le profil, pas d'après le numéro** : le groupe dont la corrélation moyenne est la plus basse devient « peu liées à la pluie » ; parmi les deux autres, la plus forte corrélation à 3 mois désigne les « réactives » ; le dernier est « inertielles ».
- **Garde-fous avant écriture** : le script s'arrête (et la tâche Prefect passe en échec) si le groupe « peu liées » dépasse 0,3 de corrélation moyenne, ou si l'écart `corr_24m - corr_3m` des inertielles n'est pas supérieur à celui des réactives. La table de la veille est alors conservée. Le score de silhouette de chaque passage est journalisé (référence : 0,43) pour repérer une dérive qui imposerait de revoir k.
- Le résultat (`code_bss`, `cluster`, `profil`) est écrit dans la table DuckDB `ml_clusters_stations`, avec un contrôle du nombre de lignes. Pour dbt, c'est une source (`ml`), qui passe par `stg_clusters_stations` puis alimente le mart **`fct_profils_stations`** : une ligne par station avec commune, longitude, latitude, corrélations, meilleure durée et profil, prête pour une carte.

### Journalisation
- Module `logging` : chaque script écrit dans `logs/pipeline.log` (non versionné), avec horodatage et niveau.
- `INFO` pour le déroulement normal, `WARNING` pour les anomalies non bloquantes (relance d'un appel API, station muette depuis plus de 30 jours), `ERROR` juste avant chaque arrêt, `DEBUG` pour le détail (pages, dernière date par station), activable au besoin.
- Le module commun `api_hubeau.py` émet ses messages sans configurer la journalisation : c'est le script appelant (puis l'orchestrateur) qui décide où ils vont.

## Ce que les données ont déjà montré

**Fraîcheur des données.** Au 22/11/2026, 48 stations ont une mesure datée de moins de 5 jours. 15 stations sont figées à la mi-septembre, la plupart à la même date, ce qui suggère un réseau qui transmet par lots. Une dernière station est muette depuis juin. Un dashboard devra afficher la date de dernière mesure pour qu'une station silencieuse ne passe pas pour une nappe stable.

**Fiabilité de la source.** L'API a connu deux incidents pendant le développement. Le 18/11, elle renvoyait une page HTML d'erreur avec un code 200. Le 22/11, l'endpoint `/chroniques` renvoyait 0 résultat pour toutes les stations de France, alors que `/stations` fonctionnait. Ces incidents ont motivé les relances automatiques et le garde-fou contre l'échec silencieux.

**Données provisoires et choix de la clé.** Le premier passage incrémental a reçu 205 mesures et ajouté 156 lignes, alors qu'on en attendait 141 : 205 moins les 64 mesures de la dernière date déjà en base. En cherchant les couples (station, date) présents deux fois, on a trouvé 15 doublons, tous sur la dernière journée du téléchargement précédent. Par exemple, pour la station 01258X0020/S1 au 20/11, l'API publiait d'abord une mesure de 7 h (47,22 m), puis l'a remplacée par une mesure de fin de journée (47,24 m), avec un autre horodatage. La clé initiale (`code_bss`, `timestamp_mesure`) traitait ces deux versions comme deux mesures distinctes. La clé est donc passée à (`code_bss`, `date_mesure`) : la table a été sauvegardée, recréée puis rechargée à partir des fichiers bruts, sans réinterroger l'API. Résultat : 635 031 lignes et zéro doublon.

**Une migration qui révèle une perte de données.** La première reconstruction de DuckDB depuis le brut a donné 93 lignes de moins que SQLite. La comparaison avec `EXCEPT` les a localisées : 48 stations, toutes entre le 18 et le 21/11. Ces mesures provenaient du premier passage incrémental, dont les fichiers (un par station à l'époque) avaient été supprimés lors du passage au fichier unique : elles n'existaient plus que dans la base, plus dans le brut. Elles ont été récupérées par un appel ponctuel à l'API, enregistré comme un fichier brut à part entière. Au passage, un test a montré que le paramètre `date_fin_mesure` de Hub'Eau **exclut** la date de fin, alors que `date_debut_mesure` l'inclut.

**Un orchestrateur révèle une faille.** Le premier jour avec Prefect, le flow a été lancé deux fois. Les fichiers bruts ne portaient que la date du jour : le second passage a écrasé le premier, qui contenait seize jours de mesures. Les données étaient bien en base, mais plus dans le brut, et une reconstruction complète les aurait perdues. Correctifs : les fichiers sont désormais **horodatés** (`chroniques_incr_AAAA-MM-JJ_HHMMSS.json`) et le chargement prend le plus récent, en vérifiant qu'il date du jour. Les périodes perdues ont été réinterrogées et enregistrées en fichiers de rattrapage. Une première reconstruction a encore révélé 36 mesures manquantes, des 26 et 27/11 : certaines stations publient avec plusieurs jours de retard, et leur dernière date en base était antérieure à celle du rattrapage. Après un second rattrapage, la reconstruction depuis le seul brut redonne exactement la base (636 048 mesures, 279 040 jours de météo, `EXCEPT` vide). Principe retenu : la couche brute ne s'écrase jamais, on ne fait qu'y ajouter.

**Trois familles de nappes.** Le clustering sépare les 64 stations en trois profils :

| Profil | Stations | Corrélation moyenne 3 / 6 / 12 / 24 mois | Lecture |
|---|---|---|---|
| Réactives | 25 | 0,35 / 0,50 / 0,60 / 0,51 | répondent dès quelques mois, culminent à un an |
| Inertielles | 27 | -0,03 / 0,09 / 0,34 / 0,59 | aucune réaction à court terme, mémoire de deux ans ou plus |
| Peu liées à la pluie | 12 | -0,19 / -0,22 / -0,19 / -0,04 | négatives partout : nappes captives, pompages ou échanges avec une rivière, à creuser |

Le groupe « peu liées à la pluie » contient **exactement les 12 stations** que le seuil de corrélation (< 0,3) avait repérées, alors que KMeans ne connaît pas ce seuil : les deux méthodes se confirment. Le tableau croisé avec `meilleure_duree` montre aussi ce que le clustering apporte en plus d'une règle simple. Quatre stations dont la meilleure durée est de 24 mois sont classées parmi les réactives : leur corrélation est déjà forte à court terme, et c'est la forme complète de la réponse qui compte.

**Un modèle qui tourne, des tests qui passent, un résultat faux.** Le lendemain du premier clustering, le passage automatique de 9 h a ajouté une journée de données. Les corrélations ont bougé de quelques millièmes, et KMeans a échangé les numéros des groupes 0 et 2, malgré un `random_state` fixé. Les noms étaient associés aux numéros par un dictionnaire écrit à la main : les 27 nappes inertielles auraient été étiquetées « réactives », sans qu'aucun test dbt ne le voie, puisque les valeurs restaient dans la liste autorisée. Le nommage se fait désormais d'après le profil de chaque groupe, et des garde-fous vérifient que ces profils ont toujours le sens attendu.

**L'état des nappes au 26/12/2026.** Sur les 64 stations, 32 sont proches de leur normale, 9 au-dessus et 7 en dessous. Surtout, **16 stations sont muettes** (plus de 30 jours sans mesure), soit une sur quatre, et presque toutes en Seine-et-Marne : l'indicateur de fraîcheur prévu dès la semaine 1 est donc indispensable au dashboard.

**La signature des profils, et une piste géographique.** Le graphique « signature » retrouve les moyennes du clustering : les réactives culminent à 12 mois, les inertielles montent jusqu'à 24 mois, les peu liées restent négatives mais remontent à 24 mois. Sur la carte, ces nappes peu liées se regroupent au **sud-ouest de la région**, vers la Beauce et ses calcaires. Deux hypothèses, à vérifier : une nappe très profonde, qui réagirait à une pluie de plus de 24 mois, et/ou l'effet des pompages d'irrigation. Croiser chaque station avec son aquifère (référentiel BDLISA) permettrait de trancher.

**Une nappe inertielle, en image.** À Bois-d'Arcy (78), l'écart de la nappe est lisse et ignore les variations de la pluie sur 12 mois. Il ne suit que les grandes périodes, avec retard : après les pluies de 2024, il culmine en 2025 ; en 2026, la pluie cumulée sur 24 mois s'effondre, mais la nappe ne baisse que lentement. Une nappe de ce type réagit à la sécheresse des deux dernières années plutôt qu'à celle de l'année en cours : sa baisse a de bonnes chances de se poursuivre.

**Pourquoi standardiser l'écart.** Au 29/11/2026, la nappe la plus basse en mètres est celle de Penchard (77), à 2,84 m sous sa normale de novembre. Mais cette nappe varie habituellement de plusieurs mètres : rapporté à sa variabilité, cet écart est banal, et elle sort du classement standardisé. À l'inverse, à Montchauvet (78), un écart de 13 cm seulement représente 1,8 écart-type, car la nappe y est très stable. Un écart en mètres ne se compare donc pas d'une station à l'autre, alors qu'un écart standardisé si.

### Seconde cible : Snowflake
Le même projet dbt s'exécute aussi dans **Snowflake**, l'entrepôt de données cloud, à côté de DuckDB en local (deux cibles dans `profiles.yml`, `dbt build --target snowflake`).

- **Chargement du brut** : les fichiers JSON sont déposés dans un *stage* interne, puis copiés par `COPY INTO` dans des tables à une colonne `VARIANT` (le JSON tel quel), avec le nom du fichier d'origine (`METADATA$FILENAME`). Le schéma `RAW` garde ce brut intact ; dbt construit ses modèles dans le schéma `ANALYTICS`.
- **Un seul code dbt pour deux bases** : seule la couche staging s'adapte à la cible (`{% if target.type == 'snowflake' %}`). Côté Snowflake, elle extrait les champs du JSON (`v:code_bss::STRING`) et dédoublonne avec `QUALIFY ROW_NUMBER() OVER (PARTITION BY code_bss, date_mesure ORDER BY fichier DESC) = 1`. Le brut contient en effet 635 544 lignes (une mesure provisoire est republiée le lendemain), et Snowflake ne fait pas respecter les clés primaires. Les marts, eux, sont identiques sur les deux cibles.
- **La météo aussi** : Open-Meteo renvoie une ligne par station et par fichier, avec les dates et les valeurs rangées dans des listes parallèles. Côté Snowflake, `LATERAL FLATTEN` déplie la liste des dates et sa position (`index`) sert à lire la pluie et l'ET₀ du même jour (`v:daily.precipitation_sum[f.index]`). Le même `QUALIFY` retire le jour de chevauchement entre deux fichiers : 278 592 lignes brutes, 278 528 après dédoublonnage, comme dans DuckDB.
- **Écrire du SQL portable** : `INTERVAL 2 MONTH` est accepté par DuckDB mais refusé par Snowflake ; la forme `INTERVAL '2 months'` fonctionne sur les deux et évite une branche par base.
- **Résultat vérifié** : `dbt build --target snowflake` passe en entier (13 modèles, 51 tests, le 14/12/2026), et les deux cibles donnent les mêmes chiffres (635 236 mesures, 64 stations, mêmes écarts à la normale).
- **Toujours compatible après le passage à BigQuery** : le 27/12/2026, après la réécriture du SQL en version portable, `dbt build --target snowflake --exclude source:ml+` passe encore en entier (14 modèles, 59 tests, PASS=73 en 44 s). Le brut de Snowflake n'est plus rechargé depuis mi-décembre (essai gratuit de 30 jours) : ses chiffres s'arrêtent à cette date, la cible quotidienne étant BigQuery.
- **Sécurité** : dbt se connecte avec un utilisateur technique dédié (`DBT_USER`, type `SERVICE`) authentifié par **paire de clés RSA** ; ni mot de passe ni clé dans le dépôt. Les objets appartiennent au rôle `SYSADMIN`, pas au super-administrateur.

### Data lake sur GCP (`src/export_parquet.py`)
- **Export Parquet** : DuckDB écrit les trois tables brutes en Parquet avec `COPY ... (FORMAT parquet, PARTITION_BY (annee))`. Les chroniques et la météo sont rangées dans un dossier par année (`annee=2025/`, partitionnement de type Hive). Une fonction compare ensuite le nombre de lignes de chaque table avec celui relu dans les fichiers (`read_parquet`) et arrête le script en cas d'écart. Le lake pèse **7,2 Mo** pour 75 fichiers, contre 431 Mo de JSON bruts : environ 60 fois moins.
- **Envoi dans Cloud Storage** : `gcloud storage rsync --recursive --delete-unmatched-destination-objects` synchronise le dossier local avec le bucket. Seuls les fichiers modifiés sont envoyés, et un fichier supprimé en local l'est aussi dans le bucket. Cette étape est la dernière task du flow Prefect, qui vérifie d'abord que `gcloud` est bien trouvé.
- **Lecture par BigQuery** : des **tables externes** pointent sur les fichiers du bucket, sans copier la donnée. L'option `hive_partition_uri_prefix` transforme les dossiers `annee=...` en colonne `annee` : une requête filtrée sur une année ne lit que son dossier (*partition pruning*), donc moins de données facturées. Les comptages BigQuery sont identiques à ceux de DuckDB.
- **Mart pour la restitution** : `fct_evolution_mensuelle_nappe` réunit, par station et par mois depuis 2015, le niveau de la nappe, son écart à la normale, la pluie efficace (mois, cumuls 12 et 24 mois) et le nombre de jours de météo, pour repérer le mois en cours, incomplet.
- **dbt sur BigQuery** : troisième cible dbt (`dbt build --target bigquery --exclude source:ml+`), qui lit les tables externes du lake et écrit ses modèles dans un dataset séparé, `analytics`, comme `RAW` / `ANALYTICS` dans Snowflake. Connexion sans fichier de clé (`gcloud auth application-default login`, `method: oauth`) et plafond de 1 Go lu par requête (`maximum_bytes_billed`). Résultat : 13 modèles, 51 tests, PASS=64, et des chiffres identiques à DuckDB (répartition des meilleures durées 3/6/20/35, mêmes cumuls incomplets).
- **Rendre le SQL portable** : plutôt que de multiplier les `if target.type`, le SQL a été réécrit pour fonctionner sur les trois bases. `CAST(... AS DATE)` au lieu de `::DATE`, `EXTRACT(MONTH FROM ...)` au lieu de `MONTH()`, `STRING` au lieu de `VARCHAR`, et les macros multi-bases de dbt (`dbt.date_trunc`, `dbt.datediff`) là où la syntaxe diffère. BigQuery n'acceptant `RANGE BETWEEN` que sur un nombre, les cumuls glissants trient sur un numéro de mois (année × 12 + mois), ce qui garde la détection des mois manquants.
- **Coût maîtrisé** : projet GCP dédié, bucket en `us-central1` (offre Always Free de 5 Go), alerte de budget à 1 € par mois, accès public bloqué. Le lake et les requêtes restent dans les quotas gratuits.

### Restitution Power BI (`powerbi/PBI_eau_secheresse.pbix`)
Power BI Desktop lit les marts du dataset `analytics` de BigQuery en mode **Import** : les données sont copiées dans le rapport, qui reste fluide et ne relance pas de requête facturée à chaque clic. Les tables forment une étoile autour de `dim_stations` (relations 1 → plusieurs, filtrage dans un seul sens). Les visuels viennent d'une **maquette faite avant l'outil** : une question métier, puis le mart qui y répond, puis le visuel.

- **Page 1, état actuel** : carte des 64 stations colorée par `classe_etat` (sous la normale, proche, au-dessus, muette), indicateurs clés et répartition. Les classes sont calculées dans dbt (`etat_actuel_nappes`, à partir de l'écart standardisé, seuils à ±1), avec une colonne `ordre_classe` pour le tri et des tests `accepted_values`. La date de dernière mesure est une mesure DAX (`MAX`), pour que l'agrégation soit explicite.
- **Page 2, profils des nappes** : carte et répartition des trois profils du clustering, et un graphique « signature » : la corrélation moyenne nappe-pluie selon la durée de pluie (3, 6, 12, 24 mois), par profil. Il vient d'un mart dédié, `fct_correlation_par_duree`, qui passe les quatre colonnes de corrélation en lignes par `UNION ALL` (256 lignes), plutôt que par Power Query, pour que la transformation reste versionnée et testée dans dbt.
- **Page 3, une nappe et sa pluie** : pour la station choisie, l'écart de la nappe à sa normale face à la pluie efficace cumulée sur 12 et 24 mois (deux axes), avec son profil et la durée de pluie qui l'explique le mieux. Le mois en cours, incomplet, est écarté grâce au nombre de jours de météo.
- **Lisibilité** : palette divergente orange / bleu accessible aux daltoniens pour l'état, couleurs propres aux profils, marqueurs de formes différentes, nappe en couleur et pluies en gris sur la page 3.

![Page 1 : état actuel des nappes](docs/pbi_1_etat_actuel.png)
![Page 2 : profils des nappes](docs/pbi_2_profils.png)
![Page 3 : une nappe et sa pluie](docs/pbi_3_nappe_pluie.png)

**Des nappes qui ont de la mémoire.** Pour chaque station, on a cherché quelle durée de pluie passée explique le mieux l'écart de la nappe à sa normale. Avec des fenêtres de 3, 6 et 12 mois, 51 stations sur 64 réagissaient d'abord aux 12 derniers mois, mais 24 stations n'avaient qu'un lien faible avec la pluie (meilleure corrélation inférieure à 0,3), et leur corrélation montait encore à 12 mois. L'ajout d'une fenêtre de **24 mois** a divisé par deux ces liens faibles (de 24 à 12) : **35 stations réagissent d'abord à la pluie des deux dernières années**, 20 à celle de la dernière année, et seulement 9 à des durées de 3 ou 6 mois. Les nappes d'Île-de-France (craie, calcaires de Champigny et de Beauce) sont donc majoritairement très inertielles. Les 12 stations restantes, dont 7 au maximum de 24 mois, sont soit plus lentes encore, soit influencées par autre chose que la pluie (pompages, cours d'eau).

**Une nappe inertielle.** À Mareil-le-Guyon (78), la normale mensuelle culmine en mai et atteint son minimum en décembre : la pluie d'hiver met plusieurs mois à traverser le sol avant de recharger la nappe. Ce décalage distingue les nappes inertielles des nappes réactives, et servira de variable au clustering des stations.

## Lancer le projet

```bash
python -m venv .venv
source .venv/bin/activate        # Windows : .venv\Scripts\activate
pip install -r requirements.txt

python src/extract.py            # 1. stations d'Île-de-France -> data/brut/
python src/load.py               # 2. chargement de raw_stations
python src/extract_chroniques.py # 3. mesures des 64 stations suivies
python src/load.py               # 4. chargement de raw_chroniques
python src/extract_meteo.py      # 5. météo aux coordonnées des stations suivies
python src/load_meteo.py         # 6. chargement de raw_meteo
```

Les étapes dépendent les unes des autres : la liste des stations suivies vient de `raw_stations`, et la date de reprise de l'incrémental vient de `raw_chroniques`. Pour reconstruire entièrement la base DuckDB depuis les fichiers bruts : `python src/init_duckdb.py`.

Puis les transformations et les tests : `cd eau_dbt` puis `dbt build` (la connexion à la base se règle dans `~/.dbt/profiles.yml`, avec `path: ../data/eau_secheresse.duckdb`). Pour Snowflake : `dbt build --target snowflake`, avec une cible `snowflake` dans le même `profiles.yml` (compte, `DBT_USER`, `private_key_path`, rôle, warehouse, base `EAU_SECHERESSE`, schéma `ANALYTICS`).

Au quotidien, tout cet enchaînement est lancé par Prefect : `prefect server start` dans un premier terminal, puis `python flows/pipeline_quotidien.py` depuis la racine du projet dans un second. Ce script reste ouvert et déclenche le flow chaque jour à 9 h. Pour le lancer à la demande : `prefect deployment run "pipeline-quotidien/pipeline-quotidien"` dans un troisième terminal.

Le dashboard s'ouvre avec Power BI Desktop (`powerbi/PBI_eau_secheresse.pbix`) ; **Accueil → Actualiser** recharge les marts depuis BigQuery (connexion avec un compte Google ayant accès au projet).

## Choix techniques

| Choix | Pourquoi |
|---|---|
| Stockage du JSON brut avant chargement | Rejouer le chargement sans réinterroger l'API, et garder une trace de ce que la source a réellement renvoyé |
| Clé composite `code_bss` + `date_mesure` | La chronique est journalière : une seule valeur par station et par jour. Une version plus récente d'une mesure remplace donc la version provisoire au lieu de créer un doublon |
| Incrémental qui repart de la **dernière date** (et non du lendemain) | Récupérer une éventuelle correction de la dernière mesure ; le doublon est absorbé par `INSERT OR REPLACE` |
| Dates au format ISO `AAAA-MM-JJ` | L'ordre alphabétique correspond à l'ordre chronologique, donc `MAX()` et les comparaisons fonctionnent sur du texte |
| SQLite pour démarrer, DuckDB ensuite | SQLite pour apprendre les bases sans serveur ; DuckDB, base orientée colonnes, pour l'analytique |
| DuckDB en local, Snowflake comme seconde cible dbt | Découvrir un entrepôt cloud tout en gardant un projet qui fonctionne gratuitement en local |
| Brut en `VARIANT` dans Snowflake, nettoyage dans dbt | Charger sans dépendre du format du JSON ; le typage et le dédoublonnage sont versionnés et testés comme le reste des transformations |
| Utilisateur de service + paire de clés pour dbt | Pas de mot de passe à stocker ; c'est la méthode recommandée par Snowflake pour les connexions automatisées |
| SQL portable plutôt que des branches par base | Un seul code pour DuckDB, Snowflake et BigQuery ; les différences de syntaxe passent par les macros multi-bases de dbt |
| Power BI en mode Import sur les marts BigQuery | Rapport fluide, pas de requête facturée à chaque clic ; les données sont rafraîchies une fois par jour, comme le pipeline |
| Incrémental avec fenêtre de rattrapage de 30 jours, pas `> MAX(date)` | Un filtre strict sur la dernière date perdrait sans bruit toute mesure arrivée en retard, puisque le filtre s'applique avant la clé d'unicité |
| CI sur une base DuckDB vide plutôt que sur BigQuery | Gratuit, rapide (environ 1 min) et sans aucun secret dans GitHub ; vérifie le code, les données restant vérifiées par le run quotidien |
| Transformations du dashboard dans dbt, pas dans Power Query | Classes d'état, ordre de tri, passage des colonnes en lignes : tout reste versionné, testé et réutilisable par un autre outil |

## Limites connues et prochaines étapes

- Les `CREATE TABLE` sont dupliqués entre `load.py` et `init_duckdb.py` : à regrouper dans un module commun pour éviter que les deux schémas divergent.
- Le filtre des 64 stations suivies est écrit deux fois : dans les scripts d'extraction (qui lisent le brut, avant dbt) et dans `dim_stations`. À centraliser (fichier de configuration ou seed dbt) pour qu'ils ne divergent pas.
- La normale mensuelle est une moyenne de toutes les mesures journalières : les années les mieux mesurées pèsent davantage. L'IPS officiel part de moyennes mensuelles par année.
- Les objets Snowflake (warehouse, base, stage, tables brutes) sont créés à la main dans une feuille SQL, à versionner dans `snowflake/setup.sql`.
- La météo est celle de la maille de grille Open-Meteo qui contient la station (réanalyse sur des mailles de plusieurs kilomètres), pas une mesure sur le site même.
- La fenêtre la plus longue est de 24 mois : une station dont la réaction est plus lente encore y est rangée aussi. Aller plus loin demanderait un historique météo antérieur à 2015, car chaque mois de fenêtre en plus retire un mois de comparaison.
- Les normales sont calculées sur toute la durée de chaque série (jusqu'à 1892 pour une station) : une période de référence fixe, par exemple 1991-2020, rendrait les stations plus comparables entre elles.
- Le flow Prefect tourne sur le poste local : il ne s'exécute que si l'ordinateur est allumé et que les deux terminaux (serveur Prefect et `.serve`) sont ouverts ; après un redémarrage, il faut les relancer. L'extraction repartant de la dernière date en base, un passage manqué est rattrapé au suivant.
- Le nombre de groupes (k = 3) est fixé à la main : si la silhouette journalisée baisse nettement, il faudra relancer `clustering_choix_k.py` et revoir ce choix.
- L'envoi vers Cloud Storage dépend de `gcloud` installé et connecté sur le poste local ; en production, on utiliserait un compte de service plutôt qu'un compte personnel.
- Le clustering est calculé dans DuckDB ; BigQuery le lit via le lake (`clusters.parquet`, table externe `ml_clusters_stations`). Snowflake, lui, l'ignore (`--exclude source:ml+`).
- Le rapport Power BI est actualisé à la main depuis Power BI Desktop : une publication sur le service Power BI permettrait une actualisation planifiée après le pipeline.
- Pistes : croiser les stations avec leur aquifère (BDLISA) pour expliquer les nappes peu liées à la pluie ; une version Streamlit du dashboard ; la qualité des eaux (nitrates) via Hub'Eau.

## Sources

- [Hub'Eau, API Piézométrie](https://hubeau.eaufrance.fr/page/api-piezometrie) : données ADES / BRGM, licence ouverte Etalab.
- [Open-Meteo, API historique](https://open-meteo.com/en/docs/historical-weather-api) : précipitations et évapotranspiration de référence (ET₀), licence CC BY 4.0.
