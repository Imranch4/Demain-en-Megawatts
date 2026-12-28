FROM apache/airflow:slim-3.4.1-python3.13
USER root
RUN mkdir -p /opt/airflow/meta /opt/projet && chown -R airflow:0 /opt/airflow/meta /opt/projet
USER airflow
# requests et tzdata : versions choisies par Airflow.
RUN pip install --no-cache-dir databricks-sdk==0.180.0 python-dotenv==1.2.5 requests tzdata pandas==3.1.2 pyarrow==27.0.0
