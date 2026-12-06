"""Step 2 of the sharpness study: engine-only sharpness with Stockfish MultiPV.

For each position, Stockfish (depth 18, MultiPV 4) returns its four best moves. From them:
  gap        eval of the best move minus the second best (pawns): how much a single slip costs
  near       how many of the four best moves are within 0.3 pawn of the best (1 = only move, 4 = many good moves)
Results go to analysis/out/multipv.sqlite (its own file: the crawl's cache.sqlite is never touched).
The run resumes where it stopped; press Ctrl-C any time.

Run on the Mac, from the opening_tagger folder:
  caffeinate -i python3 analysis/engine_multipv.py                 # positions both databases share (~11k)
  caffeinate -i python3 analysis/engine_multipv.py --set masters   # every Masters position (~50k, much longer)
  python3 analysis/engine_multipv.py --dry-run                      # just count what is left
Needs only python-chess (already installed for the crawl).
"""
import argparse
import os
import sqlite3
import sys
import time

import chess
import chess.engine

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "out")

ap = argparse.ArgumentParser()
ap.add_argument("--set", default="matched", choices=["matched", "masters", "lichess_nb"])
ap.add_argument("--engine", default=os.path.join(ROOT, "stockfish", "stockfish-macos-universal"))
ap.add_argument("--depth", type=int, default=18)
ap.add_argument("--multipv", type=int, default=4)
ap.add_argument("--threads", type=int, default=max(1, (os.cpu_count() or 2) - 1))
ap.add_argument("--hash", type=int, default=512)
ap.add_argument("--dry-run", action="store_true")
ap.add_argument("--db", default=os.path.join(OUT, "multipv.sqlite"))
a = ap.parse_args()


# position lists (busiest first) are written by the analysis side, so this script needs only python-chess
todo_file = os.path.join(OUT, f"multipv_todo_{a.set}.txt")
if not os.path.exists(todo_file):
    sys.exit(f"missing {todo_file}")
todo = [l.strip() for l in open(todo_file) if l.strip()]

db = sqlite3.connect(a.db)
db.execute("CREATE TABLE IF NOT EXISTS pv (fen TEXT, depth INT, rank INT, move_uci TEXT, cp REAL, PRIMARY KEY (fen, depth, rank))")
done = {r[0] for r in db.execute("SELECT DISTINCT fen FROM pv WHERE depth=?", (a.depth,))}
left = [f for f in todo if f not in done]
print(f"{a.set}: {len(todo):,} positions, {len(todo) - len(left):,} done, {len(left):,} left "
      f"(depth {a.depth}, MultiPV {a.multipv}, {a.threads} threads)")
if a.dry_run or not left:
    sys.exit(0)
if not os.path.exists(a.engine):
    sys.exit(f"Stockfish not found at {a.engine}; pass --engine /path/to/stockfish")

eng = chess.engine.SimpleEngine.popen_uci(a.engine)
eng.configure({k: v for k, v in {"Threads": a.threads, "Hash": a.hash}.items() if k in eng.options})
print("engine:", eng.id.get("name", "?"))
t0 = time.time()
try:
    for i, fen in enumerate(left, 1):
        b = chess.Board(fen + " 0 1")
        k = min(a.multipv, b.legal_moves.count())
        if k == 0:
            continue
        infos = eng.analyse(b, chess.engine.Limit(depth=a.depth), multipv=k)
        rows = []
        for r, info in enumerate(infos, 1):
            sc = info["score"].pov(b.turn).score(mate_score=10000)          # side to move's view, centipawns
            rows.append((fen, a.depth, r, info["pv"][0].uci() if info.get("pv") else "", sc))
        db.executemany("INSERT OR REPLACE INTO pv VALUES (?,?,?,?,?)", rows)
        if i % 25 == 0 or i == len(left):
            db.commit()
            rate = i / (time.time() - t0)
            eta = (len(left) - i) / rate / 3600
            print(f"  {i:,}/{len(left):,}  {rate:.2f} pos/s  ~{eta:.1f} h left", flush=True)
except KeyboardInterrupt:
    print("\nstopped; run the same command again to resume")
finally:
    db.commit()
    eng.quit()
