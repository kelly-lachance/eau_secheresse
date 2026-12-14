from prefect import flow, task
import subprocess
import sys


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
def dbt_build():
    subprocess.run(["dbt", "build"], cwd="eau_dbt", check=True)


@flow(log_prints=True)
def pipeline_quotidien():
    extraire_chroniques()
    load_chroniques()
    extraire_meteo()
    load_meteo()
    dbt_build()

if __name__ == "__main__":
    pipeline_quotidien()
