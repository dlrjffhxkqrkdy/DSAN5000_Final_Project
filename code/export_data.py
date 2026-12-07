"""Copy the collection and pipeline outputs into the project's data folders, under the names the notebooks use.
Run from the project root after code/analysis/run_pipeline.sh:  python3 code/export_data.py"""
import csv
import json
import os
import shutil
import sqlite3
import tempfile

CODE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(CODE)
RAW, PIPE = os.path.join(ROOT, "data", "raw-data"), os.path.join(ROOT, "data", "processed-data", "pipeline")
OUT, AOUT = os.path.join(CODE, "out"), os.path.join(CODE, "analysis", "out")
DBS = {"masters": ("masters_1952_2026", "masters"),
       "lichess2000": ("lichess_2000-2200-2500_2013-01_2026-12_blitz-rapid-classical", "lichess_nb")}
for d in (RAW, PIPE, os.path.join(RAW, "opening-book"), os.path.join(ROOT, "assets", "interactive")):
    os.makedirs(d, exist_ok=True)


def cp(src, dst):
    if os.path.exists(src):
        shutil.copy(src, dst)
        print("  ", os.path.relpath(dst, ROOT))
    else:
        print("   missing (skipped):", os.path.relpath(src, ROOT))


print("raw data")
for short, (db, _) in DBS.items():
    cp(os.path.join(OUT, f"{db}.csv"), os.path.join(RAW, f"crawl_{short}.csv"))
cp(os.path.join(OUT, "lichess_nobullet_thresholds.json"), os.path.join(RAW, "lichess2000_thresholds.json"))
for f in sorted(os.listdir(os.path.join(CODE, "analysis", "data", "openings"))):
    cp(os.path.join(CODE, "analysis", "data", "openings", f), os.path.join(RAW, "opening-book", f))

# explorer responses, flattened: one row per (position, move), exactly as returned by the API
con = sqlite3.connect(f"file:{os.path.join(CODE, 'cache.sqlite')}?mode=ro", uri=True)
for short, (db, _) in DBS.items():
    with open(os.path.join(RAW, f"explorer_{short}.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fen", "pos_white", "pos_draws", "pos_black", "move_uci", "move_san", "white", "draws", "black", "average_rating"])
        for fen, body in con.execute("SELECT fen, body FROM explorer WHERE db=?", (db,)):
            d = json.loads(body)
            for m in d.get("moves", []):
                w.writerow([fen, d["white"], d["draws"], d["black"], m["uci"], m["san"], m["white"], m["draws"], m["black"],
                            m.get("averageRating", "")])
    print("  ", f"data/raw-data/explorer_{short}.csv")

mp = os.path.join(AOUT, "multipv.sqlite")
if os.path.exists(mp):
    tmp = os.path.join(tempfile.mkdtemp(), "mp.sqlite")
    shutil.copy(mp, tmp)
    with open(os.path.join(RAW, "stockfish_multipv.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fen", "depth", "rank", "move_uci", "cp_side_to_move"])
        w.writerows(sqlite3.connect(tmp).execute("SELECT fen, depth, rank, move_uci, cp FROM pv ORDER BY fen, rank"))
    print("   data/raw-data/stockfish_multipv.csv")

print("pipeline outputs")
for short, (_, name) in DBS.items():
    for suffix in ("move_metrics.csv", "model_a.json", "model_b.json", "sharpness.json", "positions.parquet", "transpositions.csv"):
        cp(os.path.join(AOUT, f"{name}_{suffix}"), os.path.join(PIPE, f"{short}_{suffix}"))
for f in ("groups.csv", "engine_sharpness.parquet", "engine_sharpness.json", "merge_dest.json"):
    cp(os.path.join(AOUT, f), os.path.join(PIPE, f))
cp(os.path.join(AOUT, "matched_lichess_nb.json"), os.path.join(PIPE, "matched.json"))
cp(os.path.join(OUT, "opening_study.html"), os.path.join(ROOT, "assets", "interactive", "opening_study.html"))
print("done; next: execute the notebooks (see README)")
