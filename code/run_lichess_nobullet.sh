#!/bin/bash
# Lichess 2000+ without bullet (blitz, rapid, classical), thresholds scaled to Masters like the first run:
#   min_games = 100 x (Lichess games / Masters games), min_move_games = min_games / 10
# Usage (from this folder):  export LICHESS_TOKEN=lip_...;  ./run_lichess_nobullet.sh
set -eo pipefail
cd "$(dirname "$0")"
SPEEDS="blitz,rapid,classical"
ENGINE="stockfish/stockfish-macos-universal"
if [ -z "$LICHESS_TOKEN" ] || [[ "$LICHESS_TOKEN" == *xxxx* ]]; then
  echo "LICHESS_TOKEN is not set."; exit 1
fi

# 1) one explorer request: total games at the root, then the scaled thresholds (saved for the analysis scripts)
THR=$(python3 nobullet_thresholds.py "$SPEEDS")
MIN_GAMES=${THR% *}
MIN_MOVE=${THR#* }
if [ -z "$MIN_GAMES" ]; then echo "Could not read the root position from the explorer."; exit 1; fi

# 2) crawl
caffeinate -i python3 -u -m opening_tagger crawl --db lichess --speeds "$SPEEDS" \
  --min-games "$MIN_GAMES" --min-move-games "$MIN_MOVE" --max-ply 0 --max-positions 0 \
  --depth 18 --threads 6 --hash 1024 --engine "$ENGINE" 2>&1 | tee -a out/crawl_lichess_nobullet.log
