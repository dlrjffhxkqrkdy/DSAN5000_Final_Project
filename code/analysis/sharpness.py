"""Sharpness, measured from data we already have (no new engine runs).

Per position (all from the mover's point of view):
  decisive        1 - draw share of the games in the position
  decisive_x      decisiveness above what player strength and the eval predict, in percentage points:
                  predicted draw share - actual draw share. The prediction is a games-weighted regression of the
                  draw share on average rating (cubic), |eval| (quadratic) and ply (quadratic, capped at 30), fitted per
                  database, so positions are compared with others of the same depth.
  loss            practical mean eval loss, pawns: sum over the moves actually played of
                  pick share x (best eval - eval after the move), best eval = the best move played. Comparing child
                  evals only keeps the comparison consistent (the parent's own eval can disagree with every child
                  by search noise). Evals clipped to +-2 pawns, as in the regressions.
  loss_wc         the same loss on the win-chance scale Lichess uses for accuracy (percentage points), so a
                  pawn lost in an already-won position counts for little
  err             share of games in which the move played loses >= 0.5 pawn
  coverage        share of the position's games whose move is in the data (moves below the crawl's game
                  threshold have no eval; their losses are missing, so loss is computed over covered games)
The eval sensitivity (pts of expected score per pawn) comes from the regressions (groups.py / model A);
practical sharpness = loss x sensitivity is formed where both exist.
Usage: DATASET=masters|lichess_nb python3 analysis/sharpness.py  ->  out/<name>_positions.parquet, out/<name>_sharpness.json
"""
import json
import os
import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import NAME, OUT, P  # noqa: E402

CLIP, ERR = 2.0, 0.5


def wc(ev):                      # Lichess win chance (0..100) from an eval in pawns
    return 50 + 50 * (2 / (1 + np.exp(-0.368208 * ev)) - 1)


d = pd.read_parquet(P["moves"])
sign = np.where(d["side"] == "White", 1.0, -1.0)
d["evb"] = sign * d["eval_before"]
g = d.groupby("fen_before")
best = g["ev"].transform("max").clip(-CLIP, CLIP)      # best played move: every eval compared is a child eval
evc = d["ev"].clip(-CLIP, CLIP)
d["l"] = (best - evc).clip(lower=0)
d["lwc"] = (wc(best) - wc(evc)).clip(lower=0)
d["e"] = (d["l"] >= ERR).astype(float)
w = d["n"]
pos = pd.DataFrame({
    "path_san": g["path_san"].first(), "ply": g["ply"].first(), "side": g["side"].first(),
    "games": g["parent_games"].first(), "covered": g["n"].sum(), "n_cand": g["n"].size(),
    "evb": g["evb"].first(),
    "loss": (d["l"] * w).groupby(d["fen_before"]).sum() / g["n"].sum(),
    "loss_wc": (d["lwc"] * w).groupby(d["fen_before"]).sum() / g["n"].sum(),
    "err": (d["e"] * w).groupby(d["fen_before"]).sum() / g["n"].sum(),
    "rating": (d["rating"] * w).groupby(d["fen_before"]).sum() / w.where(d["rating"].notna()).groupby(d["fen_before"]).sum(),
})
pos["coverage"] = pos["covered"] / pos["games"]

# draw share of the whole position (all its games, not only covered moves): draw - lift_draw of any move row
raw = pd.read_csv(P["crawl"], usecols=["fen_before", "draw", "lift_draw"]).drop_duplicates("fen_before").set_index("fen_before")
pos["draw"] = (raw["draw"] - raw["lift_draw"]).reindex(pos.index).clip(0, 1)
pos["decisive"] = 1 - pos["draw"]

# expected draw share from strength and |eval|
m = pos.dropna(subset=["draw", "rating"]).copy()
r = (m["rating"] - 2400) / 100
a = m["evb"].abs().clip(upper=3)
y = m["ply"].clip(upper=30) / 10
X = sm.add_constant(pd.DataFrame({"r": r, "r2": r ** 2, "r3": r ** 3, "a": a, "a2": a ** 2, "y": y, "y2": y ** 2}))
fit = sm.WLS(m["draw"], X, weights=m["games"]).fit()
pos["draw_pred"] = np.nan
pos.loc[m.index, "draw_pred"] = fit.predict(X).clip(0, 1)
pos["decisive_x"] = (pos["draw_pred"] - pos["draw"]) * 100

pos.reset_index().to_parquet(OUT / f"{NAME}_positions.parquet")

# ---------------- summary + validation: does the loss predict extra decisiveness? ----------------
v = pos.dropna(subset=["decisive_x", "loss"]).copy()
v = v[v["n_cand"] >= 2]
wt = v["games"]
summ = {"positions": int(len(pos)), "positions_used": int(len(v)),
        "coverage_median": float(pos["coverage"].median()),
        "draw_model_r2": float(fit.rsquared),
        "draw_model": {k: float(x) for k, x in fit.params.items()}}
for c in ("loss", "loss_wc", "err", "decisive", "decisive_x"):
    summ[f"{c}_wmean"] = float(np.average(v[c], weights=wt))
    summ[f"{c}_median"] = float(v[c].median())
# position-level validation, games-weighted, errors clustered by the first 4 plies (shared games)
v["cl"] = v["path_san"].str.split().str[:4].str.join(" ")
for c in ("loss", "loss_wc", "err"):
    z = (v[c] - np.average(v[c], weights=wt)) / np.sqrt(np.cov(v[c], aweights=wt))
    mm = sm.WLS(v["decisive_x"], sm.add_constant(z), weights=wt).fit(
        cov_type="cluster", cov_kwds={"groups": v["cl"].astype("category").cat.codes})
    summ[f"valid_{c}"] = {"coef_per_sd": float(mm.params.iloc[1]), "se": float(mm.bse.iloc[1]), "r2": float(mm.rsquared)}
json.dump(summ, open(OUT / f"{NAME}_sharpness.json", "w"), indent=1)
print(json.dumps(summ, indent=1))
