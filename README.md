# E2E evaluation pipeline: mini-swe-agent → SWE-bench

Airflow pipeline that runs [mini-swe-agent](https://github.com/SWE-agent/mini-swe-agent)
on a subset of [SWE-bench](https://www.swebench.com/) tasks, evaluates the
generated patches, writes a durable `runs/<run-id>/` folder, and logs
params/metrics/artifacts to MLflow.

```
prepare_run ──▶ run_agent ──▶ run_eval ──▶ summarize_and_log
  config.json    trajectories   SWE-bench    metrics.json + manifest.json
                 + preds.json    logs/reports  + MLflow run (+ optional S3)
```

## Layout

| Path | What |
|---|---|
| `dags/evaluate_agent.py` | Configurable DAG (the deliverable). Params: `subset`, `split`, `workers`, `model`, `task_slice`, `run_id`, `cost_limit`, … |
| `dags/mini-swe-bench-single.py` | Original starter DAG (kept for reference). |
| `pipeline/` | Helper package: `config`, `run_dir`, `agent`, `eval`, `metrics`, `manifest`, `mlflow_utils`, `storage`, `log_run`. |
| `scripts/run_agent.sh`, `scripts/run_eval.sh` | Parametrized wrappers (env-driven) mirroring the pipeline. |
| `docker-compose.yaml` | MLflow (default) + Airflow (`--profile airflow`). |
| `Dockerfile`, `docker/airflow.Dockerfile` | Execution images. |
| `runs/sample-verified-0-3/` | Committed sample run showing the artifact structure. |
| `REPORT.md` | Architecture, how to run on the VM, results, rerun instructions. |

## Quick start (on the Nebius VM)

```bash
cp .env.example .env          # add NEBIUS_API_KEY
uv sync                       # install mini-swe-agent, swebench, mlflow

# 1) MLflow (docker compose) — reachable at http://localhost:5000
docker compose up -d
export MLFLOW_TRACKING_URI=http://localhost:5000

# 2) Airflow on the host (so agent + eval can use the host Docker daemon)
bash run-airflow-standalone.sh     # UI at http://localhost:8080 (admin/admin)
```

Trigger `evaluate_agent` from the UI ("Trigger DAG w/ config") or:

```bash
airflow dags trigger evaluate_agent \
  --conf '{"subset":"verified","split":"test","workers":4,"task_slice":"0:3"}'
```

Each run lands in `runs/<run-id>/` (see `manifest.json` for the index) and appears
in MLflow under experiment `swe-bench-agent-eval`.

See **REPORT.md** for the full architecture, deployment options, and rerun guide.

## Run artifact structure

```
runs/<run-id>/
  config.json          # exact params used (reproducibility)
  run-agent/
    <instance>/<instance>.traj.json   # agent trajectory per task
    preds.json                        # SWE-bench predictions
    minisweagent.log, batch.stdout.log
  run-eval/
    <model_slug>.<run-id>.json        # SWE-bench summary report
    logs/run_evaluation/.../report.json, test_output.txt, ...
  metrics.json         # parsed metrics (resolved_rate, counts)
  manifest.json        # index to every input/output + storage location
  mlflow_run.json      # MLflow run id / experiment / tracking uri
```
