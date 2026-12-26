# Pin the official Apache Airflow 3.4.1 image (Python 3.13)
FROM apache/airflow:3.4.1

# Install dbt-postgres inside its own virtual environment so dbt packages
# never clash with Airflow packages.
USER root
COPY requirements-dbt.txt /tmp/requirements-dbt.txt
RUN python -m venv /opt/dbt-venv \
    && /opt/dbt-venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/dbt-venv/bin/pip install --no-cache-dir -r /tmp/requirements-dbt.txt \
    && rm /tmp/requirements-dbt.txt \
    && chmod -R a+rX /opt/dbt-venv

# Install lightweight ingestion dependencies as the airflow user
USER airflow
COPY --chown=airflow:0 requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

# Pre-create writable runtime directories for named volumes
RUN mkdir -p /opt/airflow/auth /opt/airflow/logs \
    && chown -R airflow:0 /opt/airflow/auth /opt/airflow/logs

# Make our src/cryptoflow Python package importable from every DAG
ENV PYTHONPATH="/opt/airflow/src"
