"""Build manifest.json -- the index that makes a run folder self-describing.

Someone handed only ``runs/<run-id>/`` should be able to open manifest.json and
find every input, output, log, report, and where the full artifacts live.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from .common import read_json, write_json


def _rel(path: Path, root: Path) -> str | None:
    return str(path.relative_to(root)) if path.exists() else None


def _instance_table(run_dir: Path) -> list[dict]:
    """Per-instance view: patch present? resolved? where is its report/trajectory?"""
    agent_out = run_dir / "run-agent"
    eval_dir = run_dir / "run-eval"

    preds = {}
    preds_path = agent_out / "preds.json"
    if preds_path.exists():
        preds = read_json(preds_path)

    reports = {}
    for r in eval_dir.glob("logs/run_evaluation/*/*/*/report.json"):
        data = read_json(r)
        for iid, rep in data.items():
            reports[iid] = (rep, r)

    instance_ids = sorted(set(preds) | set(reports))
    table = []
    for iid in instance_ids:
        pred = preds.get(iid, {})
        rep, report_path = reports.get(iid, ({}, None))
        traj = agent_out / iid / f"{iid}.traj.json"
        table.append(
            {
                "instance_id": iid,
                "has_patch": bool(pred.get("model_patch", "").strip()),
                "resolved": rep.get("resolved"),
                "trajectory": _rel(traj, run_dir),
                "report": _rel(report_path, run_dir) if report_path else None,
            }
        )
    return table


def build_manifest(
    run_config: dict,
    run_dir: Path,
    metrics: dict,
    artifact_uri: str | None = None,
) -> dict:
    """Assemble and write manifest.json; return the manifest dict."""
    agent_out = run_dir / "run-agent"
    eval_dir = run_dir / "run-eval"

    trajectories = sorted(agent_out.glob("*/*.traj.json"))
    summary = eval_dir / f"{run_config['model_slug']}.{run_config['run_id']}.json"

    manifest = {
        "run_id": run_config["run_id"],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "config": run_config,
        "metrics": metrics,
        "artifacts": {
            "config": _rel(run_dir / "config.json", run_dir),
            "metrics": _rel(run_dir / "metrics.json", run_dir),
            "predictions": _rel(agent_out / "preds.json", run_dir),
            "trajectories_dir": _rel(agent_out, run_dir),
            "num_trajectories": len(trajectories),
            "agent_log": _rel(agent_out / "minisweagent.log", run_dir),
            "eval_dir": _rel(eval_dir, run_dir),
            "eval_summary": _rel(summary, run_dir),
            "eval_logs_dir": _rel(eval_dir / "logs", run_dir),
        },
        "storage": {
            "local": str(run_dir),
            "remote": artifact_uri,  # e.g. s3://bucket/runs/<run-id>/ (None if not uploaded)
        },
        "instances": _instance_table(run_dir),
    }
    write_json(run_dir / "manifest.json", manifest)
    return manifest
