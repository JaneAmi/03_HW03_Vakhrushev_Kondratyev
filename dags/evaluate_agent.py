"""Airflow DAG: run mini-swe-agent on a SWE-bench subset and evaluate it.

Pipeline:  prepare_run -> run_agent -> run_eval -> summarize_and_log

Every experiment value comes from Airflow params (no hard-coded subset/model/
slice). Each run produces a durable, self-describing ``runs/<run-id>/`` folder and
logs params + metrics + artifact references to MLflow.

Trigger from the Airflow UI ("Trigger DAG w/ config") and edit the params, or via
CLI:  airflow dags trigger evaluate_agent --conf '{"subset":"verified","split":"test","workers":4,"task_slice":"0:3"}'
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

from airflow.decorators import dag, task
from airflow.models.param import Param

# Make the project-root `pipeline/` package importable from the dags folder.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pipeline import (  # noqa: E402
    PROJECT_ROOT as _PROJECT_ROOT,
    build_run_config,
    prepare_run_dir,
    run_agent_batch,
    run_swebench_eval,
)
from pipeline.common import read_json, run_cmd  # noqa: E402
from pipeline.config import DEFAULT_MODEL  # noqa: E402


def _current_params() -> dict:
    """Read the resolved run params (works across Airflow 2.x / 3.x)."""
    try:
        from airflow.sdk import get_current_context  # Airflow 3
    except ImportError:  # Airflow 2
        from airflow.operators.python import get_current_context
    return dict(get_current_context()["params"])


# Required params always have a default so the DAG is triggerable out of the box,
# but nothing about the *experiment* is hard-coded in the task bodies.
PARAMS = {
    # --- required ---
    "subset": Param("verified", type="string", title="SWE-bench subset",
                    description="verified | lite | full (or any mini-swe-agent subset name)"),
    "split": Param("test", type="string", title="Dataset split"),
    "workers": Param(4, type="integer", minimum=1, title="Parallel workers"),
    # --- optional but useful ---
    "model": Param(DEFAULT_MODEL, type="string", title="Model (litellm id)"),
    "task_slice": Param("0:3", type=["string", "null"], title="Instance slice",
                        description="e.g. '0:3' for the first 3 instances; empty = whole subset"),
    "run_id": Param("", type=["string", "null"], title="Run id",
                    description="Leave empty to auto-generate run-<utc-timestamp>"),
    "cost_limit": Param(3, type=["number", "integer"], minimum=0, title="Per-instance cost limit ($)",
                        description="Per-instance $ budget for the agent. 0 = use the mini-swe-agent "
                                    "config default (~$3); a $0 budget would stop the agent immediately."),
    # --- advanced / optional ---
    "agent_config": Param("", type=["string", "null"], title="mini-swe-agent config override"),
    "dataset_name": Param("", type=["string", "null"], title="Explicit HF dataset override"),
    "upload_s3": Param(False, type="boolean", title="Upload run folder to Object Storage"),
}

DEFAULT_ARGS = {
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}


@dag(
    dag_id="evaluate_agent",
    description="Configurable mini-swe-agent -> SWE-bench evaluation pipeline",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    params=PARAMS,
    default_args=DEFAULT_ARGS,
    tags=["mlops", "swe-bench", "evaluation"],
)
def evaluate_agent():

    @task
    def prepare_run() -> dict:
        """Build the run config from params and create runs/<run-id>/config.json."""
        run_config = build_run_config(_current_params())
        run_dir = prepare_run_dir(run_config)
        print(f"[prepare_run] run_id={run_config['run_id']} -> {run_dir}")
        return {"run_config": run_config, "run_dir": str(run_dir)}

    @task(execution_timeout=timedelta(hours=6))
    def run_agent(prepared: dict) -> dict:
        """Run mini-swe-agent batch -> run-agent/{trajectories, preds.json}."""
        run_config, run_dir = prepared["run_config"], Path(prepared["run_dir"])
        preds = run_agent_batch(run_config, run_dir)
        return {**prepared, "preds_path": str(preds)}

    @task(execution_timeout=timedelta(hours=6))
    def run_eval(prepared: dict) -> dict:
        """Run SWE-bench evaluation on preds.json -> run-eval/{logs, reports, summary}."""
        run_config, run_dir = prepared["run_config"], Path(prepared["run_dir"])
        run_swebench_eval(run_config, Path(prepared["preds_path"]), run_dir)
        return prepared

    @task(retries=2)
    def summarize_and_log(prepared: dict) -> dict:
        """Metrics -> manifest -> (upload) -> MLflow, via the project uv env.

        Runs in a `uv run` subprocess so mlflow/boto3 need not be installed in the
        Airflow interpreter (works with standalone Airflow and in-container alike).
        """
        run_dir = Path(prepared["run_dir"])
        cmd = ["uv", "run", "python", "-m", "pipeline.log_run", "--run-dir", str(run_dir)]
        if _current_params().get("upload_s3"):
            cmd.append("--upload")
        run_cmd(cmd, cwd=_PROJECT_ROOT, log_path=run_dir / "summarize.stdout.log")

        result = read_json(run_dir / "mlflow_run.json")
        print(f"[summarize_and_log] {result}")
        return result

    summarize_and_log(run_eval(run_agent(prepare_run())))


evaluate_agent()
