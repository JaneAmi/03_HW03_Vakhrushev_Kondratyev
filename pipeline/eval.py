"""Run the SWE-bench evaluation harness and land outputs under run-eval/.

Mirrors ``scripts/swe-bench-eval.sh``. We set ``cwd`` to ``run-eval/`` so the
harness writes everything inside the run folder:

    run-eval/
      <model_slug>.<run_id>.json                     (summary report)
      logs/run_evaluation/<run_id>/<model_slug>/...   (per-instance reports+logs)
"""
from __future__ import annotations

from pathlib import Path

from .common import PROJECT_ROOT, run_cmd


def build_eval_cmd(run_config: dict, preds_path: Path) -> list[str]:
    return [
        "uv", "run", "python", "-m", "swebench.harness.run_evaluation",
        "--dataset_name", run_config["dataset_name"],
        "--predictions_path", str(preds_path),
        "--max_workers", str(run_config["workers"]),
        "--run_id", run_config["run_id"],
        "--split", run_config["split"],
    ]


def run_swebench_eval(run_config: dict, preds_path: Path, run_dir: Path) -> Path:
    """Evaluate ``preds.json``; return the ``run-eval/`` directory."""
    eval_dir = run_dir / "run-eval"
    eval_dir.mkdir(parents=True, exist_ok=True)

    cmd = build_eval_cmd(run_config, Path(preds_path).resolve())
    # cwd=eval_dir so logs/ and the summary json land inside the run folder.
    run_cmd(
        cmd,
        cwd=eval_dir,
        extra_env={"PYTHONUNBUFFERED": "1"},
        log_path=eval_dir / "eval.stdout.log",
    )
    return eval_dir
