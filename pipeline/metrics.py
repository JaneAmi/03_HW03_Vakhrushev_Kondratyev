"""Parse SWE-bench evaluation output into a compact metrics.json."""
from __future__ import annotations

from pathlib import Path

from .common import read_json, write_json


def _find_summary(eval_dir: Path, run_config: dict) -> Path | None:
    """Locate the ``<model_slug>.<run_id>.json`` summary the harness writes."""
    expected = eval_dir / f"{run_config['model_slug']}.{run_config['run_id']}.json"
    if expected.exists():
        return expected
    # Fall back to any top-level summary json (robust to naming differences).
    candidates = [
        p for p in eval_dir.glob("*.json")
        if not p.name.startswith(".")
    ]
    return candidates[0] if len(candidates) == 1 else None


def _reports(eval_dir: Path) -> list[Path]:
    """All per-instance report.json files, regardless of run_id/model subdir."""
    return sorted(eval_dir.glob("logs/run_evaluation/*/*/*/report.json"))


def collect_metrics(run_config: dict, run_dir: Path) -> dict:
    """Aggregate evaluation results into a metrics dict and write metrics.json."""
    eval_dir = run_dir / "run-eval"
    agent_out = run_dir / "run-agent"

    num_predictions = 0
    preds_path = agent_out / "preds.json"
    if preds_path.exists():
        num_predictions = len(read_json(preds_path))

    metrics: dict = {
        "run_id": run_config["run_id"],
        "model": run_config["model"],
        "subset": run_config["subset"],
        "split": run_config["split"],
        "num_predictions": num_predictions,
    }

    summary = _find_summary(eval_dir, run_config)
    if summary is not None:
        s = read_json(summary)
        metrics.update(
            {
                "total_instances": s.get("total_instances"),
                "submitted_instances": s.get("submitted_instances"),
                "completed_instances": s.get("completed_instances"),
                "resolved_instances": s.get("resolved_instances", 0),
                "unresolved_instances": s.get("unresolved_instances"),
                "empty_patch_instances": s.get("empty_patch_instances"),
                "error_instances": s.get("error_instances"),
                "summary_file": summary.name,
            }
        )
    else:
        # No summary: aggregate report.json files directly.
        reports = _reports(eval_dir)
        resolved = sum(1 for r in reports if next(iter(read_json(r).values())).get("resolved"))
        metrics.update(
            {
                "submitted_instances": num_predictions,
                "completed_instances": len(reports),
                "resolved_instances": resolved,
                "unresolved_instances": len(reports) - resolved,
            }
        )

    submitted = metrics.get("submitted_instances") or num_predictions or 0
    resolved = metrics.get("resolved_instances") or 0
    metrics["resolved_rate"] = round(resolved / submitted, 4) if submitted else 0.0

    write_json(run_dir / "metrics.json", metrics)
    return metrics
