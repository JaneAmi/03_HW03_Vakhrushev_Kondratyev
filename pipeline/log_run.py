"""Post-processing entrypoint: metrics -> manifest -> (upload) -> MLflow.

Run inside the *project* uv env (which has mlflow/boto3), invoked by the DAG as::

    uv run python -m pipeline.log_run --run-dir runs/<run-id> [--upload]

This keeps mlflow/boto3 out of the Airflow interpreter, so the same DAG works
whether Airflow runs via `run-airflow-standalone.sh` (isolated uv tool env) or in
a container. Results are written to ``<run-dir>/mlflow_run.json`` for the DAG to
read back.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .common import read_json, write_json
from .manifest import build_manifest
from .metrics import collect_metrics
from .mlflow_utils import log_mlflow_run
from .storage import upload_run_to_s3


def process_run(run_dir: Path, *, upload: bool = False) -> dict:
    run_dir = Path(run_dir).resolve()
    run_config = read_json(run_dir / "config.json")

    metrics = collect_metrics(run_config, run_dir)

    artifact_uri = upload_run_to_s3(run_dir, run_config) if upload else None
    build_manifest(run_config, run_dir, metrics, artifact_uri)

    mlflow_info = log_mlflow_run(run_config, metrics, run_dir, artifact_uri)

    result = {
        "run_id": run_config["run_id"],
        "metrics": metrics,
        "artifact_uri": artifact_uri,
        "mlflow": mlflow_info,
    }
    write_json(run_dir / "mlflow_run.json", result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, help="Path to runs/<run-id>/")
    parser.add_argument("--upload", action="store_true", help="Upload run folder to Object Storage")
    args = parser.parse_args()

    result = process_run(Path(args.run_dir), upload=args.upload)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
