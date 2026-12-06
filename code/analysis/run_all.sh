#!/bin/bash
# Full analysis pipeline for one dataset: ./run_all.sh masters   or   ./run_all.sh lichess
set -eo pipefail
cd "$(dirname "$0")"
export DATASET="${1:-masters}"
for s in build_dataset transpositions route_merged model_a model_b metrics sharpness figures build_report; do
  echo "== $DATASET: $s"
  python3 -W ignore "$s.py"
done
