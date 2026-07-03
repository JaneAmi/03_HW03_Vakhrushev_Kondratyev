# Airflow image for the docker-compose `airflow` profile.
#
# The DAG orchestrates work but delegates the heavy lifting to `uv run`
# subprocesses (agent, eval, and the metrics/MLflow post-processing), so this
# image only needs: Airflow + the `uv` binary + a Docker client to reach the
# mounted host daemon. mlflow/boto3 live in the project's uv venv, not here.
FROM apache/airflow:2.10.4-python3.12

USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
      git curl ca-certificates docker.io \
 && rm -rf /var/lib/apt/lists/*

# uv binary for the subprocess steps.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

# Let the airflow user talk to the mounted /var/run/docker.sock.
RUN groupadd -g 999 docker2 2>/dev/null || true; \
    usermod -aG docker airflow 2>/dev/null || true

USER airflow
