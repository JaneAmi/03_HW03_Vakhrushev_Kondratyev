"""Run the mini-swe-agent SWE-bench batch and land outputs under run-agent/.

Mirrors ``scripts/mini-swe-bench-batch.sh`` but every experiment value comes
from the run config instead of being hard-coded. The batch runner writes:

    run-agent/
      <instance_id>/<instance_id>.traj.json   (per-instance trajectory)
      preds.json                              (SWE-bench predictions)
      minisweagent.log, exit_statuses_*.yaml
"""
from __future__ import annotations

from pathlib import Path

from .common import PROJECT_ROOT, run_cmd


def build_agent_cmd(run_config: dict, agent_out: Path) -> list[str]:
    cmd = [
        "uv", "run", "mini-extra", "swebench",
        "--subset", run_config["subset"],
        "--split", run_config["split"],
        "--model", run_config["model"],
        "--workers", str(run_config["workers"]),
        "-o", str(agent_out),
    ]
    if run_config.get("task_slice"):
        cmd += ["--slice", run_config["task_slice"]]

    # cost_limit is config-driven for the batch runner (no --cost-limit flag).
    # Re-declare the base config, then override agent.cost_limit only when a
    # positive budget is given. cost_limit <= 0 means "use the mini-swe-agent
    # config default" (~$3): setting agent.cost_limit=0 gives the agent a $0
    # budget, so it stops before doing any work and emits an empty patch.
    base_config = run_config.get("agent_config") or "swebench.yaml"
    cmd += ["-c", base_config]
    cost_limit = run_config.get("cost_limit") or 0
    if float(cost_limit) > 0:
        cmd += ["-c", f"agent.cost_limit={cost_limit}"]
    return cmd


def run_agent_batch(run_config: dict, run_dir: Path) -> Path:
    """Execute the agent batch; return the path to ``preds.json``."""
    agent_out = run_dir / "run-agent"
    agent_out.mkdir(parents=True, exist_ok=True)

    cmd = build_agent_cmd(run_config, agent_out)
    run_cmd(
        cmd,
        cwd=PROJECT_ROOT,
        extra_env={"MSWEA_COST_TRACKING": "ignore_errors"},
        log_path=agent_out / "batch.stdout.log",
    )

    preds = agent_out / "preds.json"
    if not preds.exists():
        raise FileNotFoundError(
            f"Agent batch finished but {preds} is missing -- check {agent_out}/batch.stdout.log"
        )
    return preds
