"""Create and lay out the durable ``runs/<run-id>/`` directory."""
from __future__ import annotations

from pathlib import Path

from .common import RUNS_ROOT, write_json


def run_dir_for(run_id: str, runs_root: Path | None = None) -> Path:
    return (runs_root or RUNS_ROOT) / run_id


def prepare_run_dir(run_config: dict, runs_root: Path | None = None) -> Path:
    """Create ``runs/<run-id>/`` with its subfolders and write ``config.json``.

    Layout::

        runs/<run-id>/
          config.json
          run-agent/     (trajectories + preds.json go here)
          run-eval/      (SWE-bench logs + reports + summary go here)
    """
    run_dir = run_dir_for(run_config["run_id"], runs_root)
    (run_dir / "run-agent").mkdir(parents=True, exist_ok=True)
    (run_dir / "run-eval").mkdir(parents=True, exist_ok=True)
    write_json(run_dir / "config.json", run_config)
    return run_dir
