#!/bin/bash
# Full crawl: every position with >= 100 games, no depth or position limit.
# Masters first, then Lichess. Interrupt any time with Ctrl+C; rerunning resumes from cache.sqlite.
# Partial results are written to out/*_partial.json/.csv every 500 analysed positions.
#
# Usage (from this folder):
#   export LICHESS_TOKEN=lip_xxxxxxxx
#   ./run_full.sh            # Masters, then Lichess
#   ./run_full.sh masters    # Masters only (the database used in this project; Stockfish depth 18 by default)
#   ./run_full.sh lichess    # Lichess only
#   tail -f out/crawl.log    # in another Terminal tab, to watch progress
set -eo pipefail
cd "$(dirname "$0")"

if [ -z "$LICHESS_TOKEN" ] || [[ "$LICHESS_TOKEN" == *xxxx* ]]; then
  echo "LICHESS_TOKEN is not set. Create one at https://lichess.org/account/oauth/token/create"
  exit 1
fi

ENGINE="stockfish/stockfish-macos-universal"
xattr -d com.apple.quarantine "$ENGINE" 2>/dev/null || true   # allow the downloaded binary to run
chmod +x "$ENGINE"

python3 -c "import chess, certifi" 2>/dev/null || python3 -m pip install --user chess certifi

mkdir -p out
# caffeinate -i keeps the Mac from sleeping while the crawl runs
DBS="${*:-masters lichess}"
for DB in $DBS; do
  caffeinate -i python3 -u -m opening_tagger crawl --db "$DB" \
    --engine "$ENGINE" --max-ply 0 --max-positions 0 \
    --threads "${THREADS:-6}" --hash 1024 --depth "${DEPTH:-18}" 2>&1 | tee -a out/crawl.log
done

REPORT_IN=()
for DB in $DBS; do REPORT_IN+=("out/${DB}_*.json"); done
python3 -m opening_tagger report "${REPORT_IN[@]}" -o out/report.html
echo "Done: out/report.html"
