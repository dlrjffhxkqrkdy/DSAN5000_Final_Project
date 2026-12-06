"""Build the analysis dataset for the Masters regression study.

One row per (position, move). All quantities are from the mover's point of view.
  S          expected score of the move   = mover win share + 0.5 * draw share
  S_parent   expected score of the position before the move
  dS         S - S_parent                 (how much better the move scored than the position average)
  ev         engine eval after the move, mover POV, pawns
  ev_dev     ev minus the pick-weighted mean ev of the candidate moves (within-position deviation)
  rating     average rating of the players who chose the move (from the explorer cache)
  rating_dev rating minus the pick-weighted mean rating in the position
Usage: DATASET=masters|lichess python3 analysis/build_dataset.py
"""
import json
import sqlite3
import sys

import numpy as np
import pandas as pd

import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from config import CACHE, D, NAME, P  # noqa: E402

SRC = P["crawl"]
DBKEY = D["db"]
OUT = str(P["moves"])

df = pd.read_csv(SRC, keep_default_na=False)
num = ["pick_rate", "eval_before", "eval_after", "eval_baseline", "eval_delta", "white", "draws", "black",
       "mine", "draw", "theirs", "lift_mine", "lift_draw", "lift_theirs", "move_games", "parent_games", "ply"]
df[num] = df[num].apply(pd.to_numeric)

sign = np.where(df["side"] == "White", 1.0, -1.0)
df["ev"] = sign * df["eval_after"]
df["ev_dev"] = df["eval_delta"]
df["S"] = df["mine"] + 0.5 * df["draw"]
df["S_parent"] = (df["mine"] - df["lift_mine"]) + 0.5 * (df["draw"] - df["lift_draw"])
df["dS"] = df["S"] - df["S_parent"]
df["n"] = df["move_games"]
df["logit_p"] = np.log(df["pick_rate"] / (1 - df["pick_rate"]).clip(lower=1e-9))

# average rating per move, straight from the cached explorer responses
db = sqlite3.connect(f"file:{CACHE}?mode=ro", uri=True)
rating = {}
for fen, body in db.execute("SELECT fen, body FROM explorer WHERE db=?", (DBKEY,)):
    for m in json.loads(body).get("moves", []):
        if m.get("averageRating"):
            rating[(fen, m["uci"])] = m["averageRating"]
df["rating"] = [rating.get(k, np.nan) for k in zip(df["fen_before"], df["move_uci"])]
w = df["n"]
pos_mean_rating = (df["rating"] * w).groupby(df["fen_before"]).sum() / w.where(df["rating"].notna()).groupby(df["fen_before"]).sum()
df["rating_dev"] = df["rating"] - df["fen_before"].map(pos_mean_rating)

# position-level helpers
g = df.groupby("fen_before")
df["n_cand"] = g["move_uci"].transform("size")
df["rank"] = g["n"].rank(ascending=False, method="first").astype(int)
df["family"] = df["opening"].str.split(":").str[0]

keep = ["fen_before", "path_san", "move_san", "move_uci", "side", "ply", "family", "opening", "n", "parent_games",
        "pick_rate", "logit_p", "rank", "n_cand", "ev", "ev_dev", "eval_before", "S", "S_parent", "dS",
        "mine", "draw", "theirs", "rating", "rating_dev", "transposes_to", "tag", "tag_name"]
df = df[keep]
df.to_parquet(OUT) if OUT.endswith(".parquet") else df.to_csv(OUT, index=False)
print(f"{len(df):,} moves in {df['fen_before'].nunique():,} positions -> {OUT}")
print(f"rating found for {df['rating'].notna().mean():.1%} of moves")
print(df[["ev", "ev_dev", "S", "dS", "rating_dev", "pick_rate"]].describe().round(3).to_string())
