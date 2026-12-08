"""Step 2 analysis: engine-only sharpness (from engine_multipv.py) against practical sharpness (sharpness.py).

Per position, from Stockfish 19 depth 18 MultiPV 4 (side to move's view):
  gap    best move's eval minus the second best, pawns (clipped at 3): the cost of missing the top move
  near   how many of the top four are within 0.3 pawn of the best (1 = a single good move)
Then, on the positions both databases share:
  - does a bigger gap make players lose more eval (practical loss) and give more decisive games, per database?
  - "theory lines": engine-sharp (big gap) yet low practical loss  vs  "traps": small gap yet high loss
Usage: python3 analysis/engine_sharpness.py [--db path]  ->  out/engine_sharpness.parquet, out/engine_sharpness.json
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import tempfile

import numpy as np
import pandas as pd
import statsmodels.api as sm

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import OUT  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--db", default=str(OUT / "multipv.sqlite"))
ap.add_argument("--depth", type=int, default=18)
a = ap.parse_args()

NEAR, CAP = 30, 300                         # centipawns
tmp = os.path.join(tempfile.mkdtemp(), "mp.sqlite")
shutil.copy(a.db, tmp)                      # read a copy: never touch a file the engine may still be writing
pv = pd.read_sql("SELECT fen, rank, cp FROM pv WHERE depth=?", sqlite3.connect(tmp), params=(a.depth,))
w = pv.pivot(index="fen", columns="rank", values="cp").clip(-10000, 10000)
best = w[1]
eng = pd.DataFrame({"eval_best": best / 100,
                    "gap": ((best - w.get(2)).clip(0, CAP) / 100) if 2 in w else np.nan,
                    "near": w.ge(best - NEAR, axis=0).sum(axis=1).astype(int),
                    "n_pv": w.notna().sum(axis=1)})
eng.loc[eng["n_pv"] < 2, "gap"] = np.nan
eng.index.name = "fen_before"

PM = pd.read_parquet(OUT / "masters_positions.parquet").set_index("fen_before")
PL = pd.read_parquet(OUT / "lichess_nb_positions.parquet").set_index("fen_before")
J = eng.join(PM[["path_san", "ply", "games", "loss", "err", "decisive_x", "decisive", "rating"]], how="inner") \
       .join(PL[["games", "loss", "err", "decisive_x", "decisive", "rating"]], rsuffix="_l", how="inner")
J = J.rename(columns={c: c + "_m" for c in ["games", "loss", "err", "decisive_x", "decisive", "rating"]})
J = J[J["gap"].notna()].copy()
J["cl"] = J["path_san"].str.split().str[:4].str.join(" ")


def reg(y, x, wts):
    d = J[[y, x, wts, "cl"]].dropna()
    z = (d[x] - d[x].mean()) / d[x].std()
    m = sm.WLS(d[y], sm.add_constant(z), weights=d[wts]).fit(cov_type="cluster",
                                                              cov_kwds={"groups": d["cl"].astype("category").cat.codes})
    return {"per_sd": float(m.params.iloc[1]), "se": float(m.bse.iloc[1]), "n": int(len(d))}


S = {"positions": int(len(J)), "gap_median": float(J["gap"].median()), "only_move_share": float((J["near"] == 1).mean()),
     "near_dist": {int(k): float(v) for k, v in J["near"].value_counts(normalize=True).sort_index().items()}}
for s in ("m", "l"):
    S[f"loss_on_gap_{s}"] = reg(f"loss_{s}", "gap", f"games_{s}")
    S[f"loss_on_near_{s}"] = reg(f"loss_{s}", "near", f"games_{s}")
    S[f"dx_on_gap_{s}"] = reg(f"decisive_x_{s}", "gap", f"games_{s}")
# within each gap bin, how much more 2000+ loses than masters
J["gb"] = pd.cut(J["gap"], [-0.01, 0.1, 0.3, 0.6, 1.0, 3.01], labels=["≤0.1", "0.1–0.3", "0.3–0.6", "0.6–1", ">1"])
S["by_gap"] = (J.groupby("gb", observed=True).agg(n=("gap", "size"), loss_m=("loss_m", "median"), loss_l=("loss_l", "median"),
                                                 err_m=("err_m", "mean"), err_l=("err_l", "mean"))
               .round(4).reset_index().astype({"gb": str}).to_dict("records"))
J.drop(columns=["cl"]).reset_index().to_parquet(OUT / "engine_sharpness.parquet")
json.dump(S, open(OUT / "engine_sharpness.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(S, indent=1, ensure_ascii=False))
