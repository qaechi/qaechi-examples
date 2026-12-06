# Airflow with the qaechi-batch client, for the DAGs in dags/.
ARG AIRFLOW_VERSION=3.4.0
ARG PYTHON_VERSION=3.12
FROM apache/airflow:slim-${AIRFLOW_VERSION}-python${PYTHON_VERSION}
ARG AIRFLOW_VERSION
ARG PYTHON_VERSION
COPY requirements.txt /requirements.txt
# Airflow's constraints keep its own dependencies at the versions it was released with.
RUN pip install --no-cache-dir "apache-airflow==${AIRFLOW_VERSION}" -r /requirements.txt \
      --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"
# The SQLite directory, owned by the airflow user: a new named volume takes this ownership.
USER root
RUN mkdir -p /opt/airflow/db && chown airflow: /opt/airflow/db
USER airflow
