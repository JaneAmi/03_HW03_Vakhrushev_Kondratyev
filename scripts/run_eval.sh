#!/usr/bin/env bash
# Parametrized SWE-bench evaluation runner. Mirrors pipeline/eval.py.
# Writes logs + summary relative to the current working directory, so call it
# from inside runs/<run-id>/run-eval/ (the DAG sets cwd for you).
#
#   DATASET_NAME=princeton-nlp/SWE-bench_Verified SPLIT=test WORKERS=4 \
#     PREDICTIONS_PATH=../run-agent/preds.json RUN_ID=my-run \
#     bash scripts/run_eval.sh
set -euo pipefail

DATASET_NAME="${DATASET_NAME:-princeton-nlp/SWE-bench_Verified}"
SPLIT="${SPLIT:-test}"
WORKERS="${WORKERS:-4}"
PREDICTIONS_PATH="${PREDICTIONS_PATH:-preds.json}"
RUN_ID="${RUN_ID:-test}"

uv run python -m swebench.harness.run_evaluation \
    --dataset_name "$DATASET_NAME" \
    --split "$SPLIT" \
    --predictions_path "$PREDICTIONS_PATH" \
    --max_workers "$WORKERS" \
    --run_id "$RUN_ID"
