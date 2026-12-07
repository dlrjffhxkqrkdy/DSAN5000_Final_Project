#!/bin/bash
# Every analysis step after the two crawls, in order (run from anywhere):  code/analysis/run_pipeline.sh
# Needs: ../out/masters_1952_2026.csv, ../out/lichess_..._blitz-rapid-classical.csv, ../out/lichess_nobullet_thresholds.json,
#        ../cache.sqlite (written by ../run_full.sh masters and ../run_lichess_nobullet.sh).
# The second Stockfish pass (engine_multipv.py, about 3 hours) is optional and run separately; when its results exist,
# this script adds the engine-gap measures. Rerunning the script is safe.
set -eo pipefail
cd "$(dirname "$0")"
./run_all.sh masters
./run_all.sh lichess_nb
export COMPARE=lichess_nb
python3 -W ignore matched.py
python3 -W ignore compare.py
python3 -W ignore multipv_todo.py
if [ -f out/multipv.sqlite ]; then
  python3 -W ignore engine_sharpness.py
else
  echo "No out/multipv.sqlite yet: run  caffeinate -i python3 engine_multipv.py  for the engine-gap measures, then rerun this script."
fi
python3 -W ignore groups.py
python3 -W ignore merge_dest.py
python3 -W ignore groups_report.py
python3 -W ignore build_combined.py
echo "Done. Next, from the project root:  python3 code/export_data.py"
