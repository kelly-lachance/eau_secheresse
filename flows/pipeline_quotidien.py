from prefect import flow, task
import subprocess
import sys
from prefect.schedules import Cron
import os



@task(retries=2, retry_delay_seconds=600)
def extraire_chroniques():
    subprocess.run([sys.executable, "src/extract_chroniques.py"], check=True)

@task
def load_chroniques():
    subprocess.run([sys.executable, "src/load.py"], check=True)


@task(retries=2, retry_delay_seconds=600)
def extraire_meteo():
    subprocess.run([sys.executable, "src/extract_meteo.py"], check=True)


@task
def load_meteo():
    subprocess.run([sys.executable, "src/load_meteo.py"], check=True)

@task
def dbt_build(option):
    chemin = os.path.dirname(sys.executable)
    chemin_complet = os.path.join(chemin, "dbt")
    subprocess.run([chemin_complet, "build"] + option , cwd="eau_dbt", check=True)
   

@task
def clustering():
    subprocess.run([sys.executable, "src/clustering.py"], check=True)

@flow(log_prints=True)
def pipeline_quotidien():
    extraire_chroniques()
    load_chroniques()
    extraire_meteo()
    load_meteo()
    dbt_build(["--exclude", "source:ml+"])
    clustering()
    dbt_build(["--select", "source:ml+"])


if __name__ == "__main__":
    pipeline_quotidien.serve(
    name="pipeline-quotidien",
    schedule=Cron("0 9 * * *", timezone="Europe/Paris"),
)
