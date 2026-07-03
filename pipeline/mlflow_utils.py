"""Log a run's params, metrics, and artifact references to MLflow.

Tracking URI comes from ``MLFLOW_TRACKING_URI``. If unset it defaults to a local
file store (``file:<project>/mlruns``) so logging works with zero infrastructure;
point it at the docker-compose MLflow server (``http://localhost:5000``) for a
shared, comparable experiment view.
"""
from __future__ import annotations

import os
from pathlib import Path

from .common import PROJECT_ROOT

DEFAULT_EXPERIMENT = "swe-bench-agent-eval"

# Keys from the config worth logging as MLflow params.
_PARAM_KEYS = ("run_id", "split", "subset", "workers", "model", "task_slice", "cost_limit", "dataset_name")


def _tracking_uri() -> str:
    return os.environ.get("MLFLOW_TRACKING_URI") or f"file:{PROJECT_ROOT / 'mlruns'}"


def log_mlflow_run(
    run_config: dict,
    metrics: dict,
    run_dir: Path,
    artifact_uri: str | None = None,
) -> dict:
    """Log one MLflow run. Returns tracking info (uri, experiment, mlflow run id)."""
    import mlflow

    tracking_uri = _tracking_uri()
    experiment = os.environ.get("MLFLOW_EXPERIMENT_NAME", DEFAULT_EXPERIMENT)
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(experiment)

    with mlflow.start_run(run_name=run_config["run_id"]) as active:
        mlflow.log_params({k: run_config.get(k) for k in _PARAM_KEYS})

        numeric = {k: v for k, v in metrics.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
        mlflow.log_metrics(numeric)

        mlflow.set_tags(
            {
                "model": run_config["model"],
                "subset": run_config["subset"],
                "split": run_config["split"],
                "artifact_local_path": str(run_dir),
                "artifact_remote_uri": artifact_uri or "",
            }
        )

        # Attach the small, human-readable descriptors as MLflow artifacts.
        for name in ("config.json", "metrics.json", "manifest.json"):
            f = run_dir / name
            if f.exists():
                mlflow.log_artifact(str(f))

        info = {
            "mlflow_run_id": active.info.run_id,
            "experiment": experiment,
            "tracking_uri": tracking_uri,
        }

    print(f"[mlflow] logged run {info['mlflow_run_id']} to {tracking_uri} (experiment={experiment})")
    return info
