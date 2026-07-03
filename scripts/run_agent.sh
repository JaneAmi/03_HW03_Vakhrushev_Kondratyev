#!/usr/bin/env bash
# Parametrized mini-swe-agent batch runner.
# Every value comes from env vars so the DAG (or a human, or DockerOperator) can
# drive it without editing the script. Mirrors pipeline/agent.py.
#
#   SUBSET=verified SPLIT=test WORKERS=4 TASK_SLICE=0:3 OUT_DIR=runs/foo/run-agent \
#     bash scripts/run_agent.sh
set -euo pipefail

SUBSET="${SUBSET:-verified}"
SPLIT="${SPLIT:-test}"
MODEL="${MODEL:-nebius/moonshotai/Kimi-K2.6}"
WORKERS="${WORKERS:-4}"
TASK_SLICE="${TASK_SLICE:-}"
COST_LIMIT="${COST_LIMIT:-0}"
AGENT_CONFIG="${AGENT_CONFIG:-swebench.yaml}"
OUT_DIR="${OUT_DIR:-trajectories}"

args=(--subset "$SUBSET" --split "$SPLIT" --model "$MODEL" --workers "$WORKERS" -o "$OUT_DIR")
[ -n "$TASK_SLICE" ] && args+=(--slice "$TASK_SLICE")
args+=(-c "$AGENT_CONFIG" -c "agent.cost_limit=${COST_LIMIT}")

MSWEA_COST_TRACKING='ignore_errors' uv run mini-extra swebench "${args[@]}"
