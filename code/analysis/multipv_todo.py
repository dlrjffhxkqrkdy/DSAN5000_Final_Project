"""Write the position lists engine_multipv.py works through (busiest positions first):
out/multipv_todo_matched.txt (positions with >= 2 candidate moves in both databases), and one list per database.
Run after sharpness.py for both datasets (run_pipeline.sh does this)."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import OUT  # noqa: E402


def load(name):
    p = pd.read_parquet(OUT / f"{name}_positions.parquet")
    return p.loc[p["n_cand"] >= 2, ["fen_before", "games"]]


m, l = load("masters"), load("lichess_nb")
j = m.merge(l, on="fen_before", suffixes=("_m", "_l")).sort_values("games_m", ascending=False)
open(OUT / "multipv_todo_matched.txt", "w").write("\n".join(j["fen_before"]) + "\n")
for name, d in (("masters", m), ("lichess_nb", l)):
    open(OUT / f"multipv_todo_{name}.txt", "w").write("\n".join(d.sort_values("games", ascending=False)["fen_before"]) + "\n")
print(f"matched {len(j):,}, masters {len(m):,}, lichess_nb {len(l):,}")
