"""Shared paths and small utilities for the evaluation pipeline."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Sequence

# Project root = the directory that contains `dags/`, `scripts/`, `pipeline/`.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Where all run folders live. Overridable so the same code works on a VM,
# in a container, or against a mounted volume.
RUNS_ROOT = Path(os.environ.get("RUNS_ROOT", PROJECT_ROOT / "runs")).resolve()


def model_slug(model: str) -> str:
    """mini-swe-agent / SWE-bench replace '/' with '__' in file and dir names.

    e.g. ``nebius/moonshotai/Kimi-K2.6`` -> ``nebius__moonshotai__Kimi-K2.6``.
    """
    return model.replace("/", "__")


def write_json(path: Path, data: dict, *, sort_keys: bool = False) -> Path:
    """Write ``data`` as pretty JSON, creating parent dirs. Returns the path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=sort_keys) + "\n")
    return path


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def run_cmd(
    cmd: Sequence[str],
    *,
    cwd: Path,
    extra_env: dict | None = None,
    log_path: Path | None = None,
) -> None:
    """Run a subprocess, streaming combined stdout/stderr to ``log_path``.

    Raises ``CalledProcessError`` on a non-zero exit so the Airflow task fails
    loudly and can be retried.
    """
    env = {**os.environ, **(extra_env or {})}
    printable = " ".join(str(c) for c in cmd)
    print(f"[run_cmd] cwd={cwd}\n[run_cmd] $ {printable}", flush=True)

    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "w") as log:
            log.write(f"$ {printable}\n\n")
            log.flush()
            proc = subprocess.run(
                [str(c) for c in cmd],
                cwd=str(cwd),
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                text=True,
            )
    else:
        proc = subprocess.run([str(c) for c in cmd], cwd=str(cwd), env=env)

    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, printable)
