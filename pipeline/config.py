"""Turn Airflow params into a validated, self-describing run config.

`build_run_config` is the single place that decides defaults and derives values
(dataset name, model slug, run id). No experiment values are hard-coded in the
DAG itself -- everything flows from Airflow params through this function.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

from .common import model_slug

# subset -> SWE-bench dataset used by the evaluation harness.
# The agent side (`mini-extra swebench --subset`) takes the short name directly.
SUBSET_TO_DATASET = {
    "verified": "princeton-nlp/SWE-bench_Verified",
    "lite": "princeton-nlp/SWE-bench_Lite",
    "full": "princeton-nlp/SWE-bench",
}

DEFAULT_MODEL = "nebius/moonshotai/Kimi-K2.6"


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def build_run_config(params: dict) -> dict:
    """Build a run config dict from Airflow params.

    Required params: ``split``, ``subset``, ``workers``.
    Optional params: ``model``, ``task_slice``, ``run_id``, ``cost_limit``,
    ``agent_config``, ``dataset_name``.
    """
    params = dict(params or {})

    split = params.get("split")
    subset = params.get("subset")
    workers = params.get("workers")
    missing = [k for k, v in {"split": split, "subset": subset, "workers": workers}.items() if v in (None, "")]
    if missing:
        raise ValueError(f"Missing required Airflow params: {', '.join(missing)}")

    subset = str(subset).lower()
    model = params.get("model") or DEFAULT_MODEL

    # dataset_name may be overridden explicitly; otherwise derive from subset.
    dataset_name = params.get("dataset_name") or SUBSET_TO_DATASET.get(subset)
    if not dataset_name:
        raise ValueError(
            f"Unknown subset {subset!r}; pass an explicit `dataset_name` or use one of "
            f"{sorted(SUBSET_TO_DATASET)}"
        )

    run_id = params.get("run_id") or f"run-{_utc_stamp()}"

    task_slice = params.get("task_slice") or None  # e.g. "0:3"; None => whole subset
    cost_limit = params.get("cost_limit", 0)
    # agent_config: optional path to a mini-swe-agent benchmark yaml. Empty => use
    # the tool's packaged default (avoids depending on a cloned upstream repo).
    agent_config = params.get("agent_config") or os.environ.get("MSWEA_CONFIG") or None

    return {
        "run_id": str(run_id),
        "split": str(split),
        "subset": subset,
        "workers": int(workers),
        "model": str(model),
        "model_slug": model_slug(str(model)),
        "task_slice": str(task_slice) if task_slice else None,
        "cost_limit": cost_limit,
        "dataset_name": dataset_name,
        "agent_config": agent_config,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
