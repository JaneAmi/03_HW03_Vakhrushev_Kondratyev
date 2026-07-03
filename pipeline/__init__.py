"""Evaluation pipeline helpers for the mini-swe-agent -> SWE-bench workflow.

Import surface used by dags/evaluate_agent.py::

    build_run_config(params)                       -> dict
    prepare_run_dir(run_config)                    -> Path
    run_agent_batch(run_config, run_dir)           -> Path (preds.json)
    run_swebench_eval(run_config, preds, run_dir)  -> Path (run-eval dir)
    collect_metrics(run_config, run_dir)           -> dict
    build_manifest(run_config, run_dir, metrics)   -> dict
    upload_run_to_s3(run_dir, run_config)          -> str | None
    log_mlflow_run(run_config, metrics, run_dir)   -> dict
"""
from .common import PROJECT_ROOT, RUNS_ROOT, model_slug
from .config import build_run_config
from .run_dir import prepare_run_dir, run_dir_for
from .agent import run_agent_batch, build_agent_cmd
from .eval import run_swebench_eval, build_eval_cmd
from .metrics import collect_metrics
from .manifest import build_manifest
from .storage import upload_run_to_s3
from .mlflow_utils import log_mlflow_run

__all__ = [
    "PROJECT_ROOT",
    "RUNS_ROOT",
    "model_slug",
    "build_run_config",
    "prepare_run_dir",
    "run_dir_for",
    "run_agent_batch",
    "build_agent_cmd",
    "run_swebench_eval",
    "build_eval_cmd",
    "collect_metrics",
    "build_manifest",
    "upload_run_to_s3",
    "log_mlflow_run",
]
