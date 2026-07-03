# REPORT — E2E evaluation pipeline for coding-agent experiments

**Author:** Evgenia K · **Module:** MLOps, "End-to-end ML pipeline"

Turns the ad-hoc `scripts/` (run mini-swe-agent, then run SWE-bench eval, by hand
on one VM) into a configurable, observable, reproducible Airflow pipeline.

---

## 1. Architecture

```
Airflow DAG: evaluate_agent
┌────────────┐   ┌───────────┐   ┌──────────┐   ┌────────────────────┐
│ prepare_run│──▶│ run_agent │──▶│ run_eval │──▶│ summarize_and_log  │
└────────────┘   └───────────┘   └──────────┘   └────────────────────┘
 build config    mini-swe-agent   SWE-bench       metrics.json,
 → config.json   batch → traj +   harness →       manifest.json,
                 preds.json       logs/reports    MLflow run, (S3)
```

Each task is thin; the logic lives in a small, unit-testable `pipeline/` package:

| Helper | Responsibility |
|---|---|
| `build_run_config(params)` | Validate Airflow params, derive `dataset_name`/`model_slug`/`run_id`. Single source of experiment values. |
| `prepare_run_dir(cfg)` | Create `runs/<run-id>/` skeleton, write `config.json`. |
| `run_agent_batch(cfg, dir)` | `uv run mini-extra swebench …` → `run-agent/`. |
| `run_swebench_eval(cfg, preds, dir)` | `uv run python -m swebench.harness.run_evaluation …` → `run-eval/`. |
| `collect_metrics(cfg, dir)` | Parse SWE-bench summary/reports → `metrics.json`. |
| `build_manifest(cfg, dir, metrics)` | `manifest.json` indexing every artifact + storage location. |
| `upload_run_to_s3(dir, cfg)` | Optional Object Storage upload (Nebius/S3). |
| `log_mlflow_run(cfg, metrics, dir)` | Log params, metrics, artifacts to MLflow. |
| `log_run` (module) | Runs metrics→manifest→upload→MLflow inside the project uv env. |

### Key design decisions

- **Nothing about the experiment is hard-coded in the DAG.** `subset`, `split`,
  `workers`, `model`, `task_slice`, `run_id`, `cost_limit` are Airflow `Param`s;
  the task bodies only pass them through `build_run_config`. Cost limit is injected
  as a config override (`-c agent.cost_limit=…`) because the batch runner has no
  `--cost-limit` flag.
- **The DAG orchestrates; `uv run` subprocesses do the heavy lifting.** Agent, eval,
  and the metrics/MLflow post-step all run via `uv run`, so `mlflow`/`boto3`/
  `swebench` need not exist in the Airflow interpreter. This is what lets the *same*
  DAG run under `run-airflow-standalone.sh` (an isolated `uv tool` env) **and** in a
  container — a real portability win, verified by importing `pipeline` with only the
  stdlib present.
- **Every run is a self-contained folder.** `manifest.json` points at config, preds,
  trajectories, eval logs/reports, metrics, and records where the full artifacts live
  (local path + optional `s3://…` URI). Hand someone `runs/<run-id>/` and they can
  reconstruct the whole experiment.
- **Retries/timeouts** on agent/eval (6 h `execution_timeout`, 1 retry) and the
  summarize step (2 retries) for durability.

---

## 2. How to run on the VM

Prereqs (per assignment README): 8 CPU / 32 GB VM, Docker + uv installed,
`NEBIUS_API_KEY`.

```bash
cd 03_MLOps/hw3
cp .env.example .env         # set NEBIUS_API_KEY
uv sync                      # mini-swe-agent, swebench, mlflow

# MLflow via docker compose (reachable from the VM)
docker compose up -d
export MLFLOW_TRACKING_URI=http://localhost:5000

# Airflow on the host (recommended — see §3)
bash run-airflow-standalone.sh
# forward 8080 + 5000, open http://localhost:8080 (admin/admin)
```

**Trigger** `evaluate_agent` from the UI (*Trigger DAG w/ config*, edit params) or:

```bash
airflow dags trigger evaluate_agent \
  --conf '{"subset":"verified","split":"test","workers":4,"task_slice":"0:3","cost_limit":0}'
```

Start small (`task_slice: "0:3"`) — the first eval run pulls per-instance Docker
images and can take a while.

---

## 3. Deployment options & execution isolation

| Mode | Command | Notes |
|---|---|---|
| **Standalone Airflow + compose MLflow** (recommended) | `bash run-airflow-standalone.sh` + `docker compose up -d` | Agent + eval run on the host, so they use the host Docker daemon directly (both spawn per-instance SWE-bench containers). Most reliable for the first run. |
| **Full compose** | `docker compose --profile airflow up -d --build` | Airflow (LocalExecutor, `docker/airflow.Dockerfile`) + Postgres + MLflow. Host `/var/run/docker.sock` is mounted so the DAG's `uv run` subprocesses reach the daemon. |

**Isolation:** SWE-bench evaluation already runs *each instance in its own Docker
container* (per-instance images), and mini-swe-agent runs the agent in a Docker
sandbox — so the actual work is containerized in both modes. The provided
`Dockerfile` additionally packages the agent/eval environment for a `DockerOperator`
-style deployment; the full-compose profile is the production path.

**MLflow tracking URI** is configurable (`MLFLOW_TRACKING_URI`). Unset → local
`file:./mlruns` store (zero-infra fallback); set → the compose server at `:5000`.

**Object Storage (optional):** set `ARTIFACT_S3_BUCKET` (+ `AWS_ENDPOINT_URL` for
Nebius, credentials) and pass `upload_s3: true`. The run folder is uploaded and the
`s3://…` URI is written into `manifest.json` and logged to MLflow. Disabled by
default and non-fatal on error (a missing bucket just leaves `storage.remote: null`).
_Not exercised in this run: the Nebius bucket `gray-cephalopod-bucket-e` was created,
but the academy project's IAM did not permit issuing S3 access keys for the user or
service accounts (`permission_denied`), so no credentials could be provisioned. The
upload path (`pipeline/storage.py`) is implemented and verified via its local no-op
fallback._

---

## 4. Artifact layout (reproducibility)

```
runs/<run-id>/
  config.json          exact params → reconstruct the run
  run-agent/
    <instance>/<instance>.traj.json    agent trajectory
    preds.json                          SWE-bench predictions
    minisweagent.log, batch.stdout.log, exit_statuses_*.yaml
  run-eval/
    <model_slug>.<run-id>.json          SWE-bench summary
    logs/run_evaluation/<run-id>/<model_slug>/<instance>/
        report.json, test_output.txt, run_instance.log, patch.diff, eval.sh
  metrics.json         resolved_rate + counts
  manifest.json        index of everything + storage location
  mlflow_run.json      MLflow run id / experiment / tracking uri
```

A committed example lives at [`runs/sample-verified-0-3/`](runs/sample-verified-0-3/),
reconstructed from the provided `sample/` outputs and processed by the real
`collect_metrics` + `build_manifest` helpers (validates the parsing code end-to-end).

---

## 5. Results (one completed run)

**Live run executed on a Nebius CPU VM** (8 vCPU / 32 GiB, Ubuntu 24.04) via the
Airflow UI — SWE-bench Verified, split `test`, slice `0:3`, workers 4, model
`nebius/moonshotai/Kimi-K2.6`, `cost_limit 3`. DAG run finished in ~5 min
(`run_agent` ~4m20s), all four tasks green.

| Metric | Value |
|---|---|
| submitted | 3 |
| completed | 3 |
| resolved | 1 |
| resolved_rate | **0.333** |
| empty_patch / error | 0 / 0 |

Per-instance (from `manifest.json`): `astropy__astropy-12907` ✅ resolved (504-char
patch); `astropy__astropy-13033`, `astropy__astropy-13236` ❌ unresolved (patches
produced — 1865 / 1236 chars — but tests still failing). Params + metrics logged to
MLflow (`http://localhost:5000`, experiment `swe-bench-agent-eval`); the committed
[`runs/sample-verified-0-3/`](runs/sample-verified-0-3/) mirrors this structure and
was processed by the same `collect_metrics` + `build_manifest` helpers.

Screenshots: `screenshots/airflow_dag.png` (Airflow grid),
`screenshots/mlflow_runs.png` (MLflow runs).

### Operational notes (gotchas worth recording)
- **`NEBIUS_API_KEY` must be the AI Studio / Token Factory key** Verify with `curl … /v1/models` → `200`.
- **`cost_limit` is a real $ budget for the batch runner**, not an on/off flag.
  `agent.cost_limit=0` = $0 budget = agent stops immediately (empty patch). The DAG
  therefore treats `cost_limit <= 0` as "use the mini-swe-agent default (~$3)" and
  only overrides for a positive value; the UI default is `3`.
- On macOS, `localhost:5000` is often taken by **AirPlay Receiver** (403); forward
  MLflow to another local port or disable AirPlay Receiver.

---

## 6. Rerun by run-id

- Re-trigger with the same `run_id` in the conf to reproduce/overwrite a run
  (the agent batch resumes existing predictions unless `--redo-existing`).
- Everything needed to reproduce is in `runs/<run-id>/config.json`; feed those
  values back as the DAG conf.
- Compare runs in the MLflow UI (experiment `swe-bench-agent-eval`) by
  `resolved_rate`, `subset`, `model`, `task_slice`.

## 7. Status

- **Validated locally:** DAG + `pipeline/` package import/compile, command
  builders, `collect_metrics`/`build_manifest` against real sample data, the
  committed sample run folder, `docker compose config` for both profiles.
- **Executed live on a Nebius VM:** standalone Airflow + docker-compose MLflow;
  the `0:3` Verified run above ran end-to-end (agent → eval → metrics → MLflow) and
  produced `resolved_rate 0.333`. Screenshots in `screenshots/`.
