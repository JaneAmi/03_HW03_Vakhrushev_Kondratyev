set -euo pipefail

# Load project env (NEBIUS_API_KEY, MLFLOW_TRACKING_URI, …) so the DAG's
# subprocess steps inherit them. Safe if .env is absent.
if [ -f .env ]; then
  set -a; . ./.env; set +a
fi

export AIRFLOW_HOME=~/airflow
export AIRFLOW__CORE__DAGS_FOLDER=$(pwd)/dags
export AIRFLOW__CORE__LOAD_EXAMPLES=false
# Default MLflow to the docker-compose server unless already set.
export MLFLOW_TRACKING_URI="${MLFLOW_TRACKING_URI:-http://localhost:5000}"

mkdir -p $AIRFLOW_HOME

echo '{"admin": "admin"}' > $AIRFLOW_HOME/simple_auth_manager_passwords.json.generated

uv tool run apache-airflow standalone
