from datetime import timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator
import pendulum

PROJET = "C:/Eau et secheresse/"
DBT = "C:/Eau et secheresse/eau_dbt/"

with DAG (
    dag_id="pipeline_quotidien",
    schedule="0 9 * * *",
    start_date = pendulum.datetime(2026, 12, 1, tz="Europe/Paris"),
    catchup = False,
    ) as dag:

    tache_extract_chroniques = BashOperator(
        task_id="extract_chroniques", 
        bash_command=(
            f'cd "{PROJET}" && '
            "python src/extract_chroniques.py"
        ),
        retries=2, 
        retry_delay=timedelta(minutes=10)
    )

    tache_load_chroniques = BashOperator(
        task_id="load_chroniques", 
        bash_command=(
            f'cd "{PROJET}" && '
            "python src/load.py"
            )
    )
    tache_extract_meteo = BashOperator(
        task_id="extract_meteo", 
        bash_command=(
            f'cd "{PROJET}" && '
            "python src/extract_meteo.py"
            ),
        retries=2, 
        retry_delay=timedelta(minutes=10)
    )
    tache_load_meteo = BashOperator(
        task_id="load_meteo", 
        bash_command=(
            f'cd "{PROJET}" && '
            "python src/load_meteo.py"
            )
    )
    
    tache_dbt_build_exclude_ml = BashOperator(
        task_id="dbt_build_exclude_ml", 
        bash_command=(
            f'cd "{DBT}" && '
            " dbt build --exclude source:ml+"
        )
    ) 
    tache_clustering = BashOperator(
        task_id="clustering", 
        bash_command=(
            f'cd "{PROJET}" && '
            "python src/clustering.py"
            )
    )
    
    tache_dbt_build_ml = BashOperator(
        task_id="dbt_build_ml", 
        bash_command=(
            f'cd "{DBT}" && '
            " dbt build --select source:ml+"
        )
    )

    tache_export = BashOperator(
        task_id="export_parquet", 
        bash_command=(
            f'cd "{PROJET}" && '
            "python src/export_parquet.py"
        )
    )

    tache_lake = BashOperator(
        task_id="envoyer_lake", 
        bash_command=(
            f'cd "{PROJET}" && '
            "gcloud storage rsync data/lake gs://eau-secheresse-99/lake --recursive --delete-unmatched-destination-objects"
        )
    )

    tache_dbt_bigquery = BashOperator(
        task_id="dbt_bigquery", 
        bash_command=(
            f'cd "{DBT}" && '
            " dbt build --target bigquery"
        ),
        execution_timeout=timedelta(minutes=10),
        retries=2, 
        retry_delay=timedelta(minutes=1)
    )

    (tache_extract_chroniques
    >> tache_load_chroniques
    >> tache_extract_meteo
    >> tache_load_meteo
    >> tache_dbt_build_exclude_ml
    >> tache_clustering
    >> tache_dbt_build_ml
    >> tache_export
    >> tache_lake
    >> tache_dbt_bigquery
    )
