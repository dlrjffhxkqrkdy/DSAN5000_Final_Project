"""Continuous move metrics that replace the 27 tags.

practical_surplus  How much better the move scores than the engine eval (and the strength of the players
                   who choose it) predicts. Model A1 with rating control, within position, in score points
                   (0.01 = 1 percentage point). Empirical-Bayes shrunk toward 0 by its sampling noise.
popularity_surplus How much more (or less) often players choose the move than the engine eval and player
                   strength predict. Log-ratio of actual to predicted share from model B2 (one vote per position).
popularity_surplus_merged  Same, but with route-merged pick rates (move orders that transpose within 8 plies
                   are credited with the destination's popularity; see route_merged.py).
global_pick_rate   DB-wide destination share: like adj_pick_rate, but destinations are weighted by how many games
                   reach them in the whole database, from any earlier position (see route_merged.py).
dest_multiplier    Games reaching the move's destinations / games the move itself sends there (1 = no transposition).
popularity_surplus_global  Popularity surplus computed from global_pick_rate.
rejoin_8           Probability that the move's games merge into another move order's main stream within
                   8 plies (see transpositions.py).
eval_dev           Engine eval vs. the pick-weighted average of the alternatives (mover POV, pawns).
"""
import json

import numpy as np
import pandas as pd

import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from config import CACHE, D, NAME, P  # noqa: E402

A = json.load(open(P["model_a"]))["A1_with_rating"]["params"]
B = json.load(open(P["model_b"]))["B2_eval_rating_position"]["beta"]   # one vote per position: calibrated for the typical position

df = pd.read_parquet(P["moves"])
df = df[df["n_cand"] >= 2].copy()
df["evc"] = df["ev"].clip(-2, 2)
df["r100"] = df["rating"] / 100
g = df.groupby("fen_before")
for c in ("S", "evc", "r100"):
    df[c + "_w"] = df[c] - (df[c] * df["n"]).groupby(df["fen_before"]).transform("sum") / g["n"].transform("sum")

# practical surplus + shrinkage
raw = df["S_w"] - A["evc_w"] * df["evc_w"] - A["r100_w"] * df["r100_w"]
v = ((df["mine"] + 0.25 * df["draw"] - df["S"] ** 2).clip(lower=1e-4)) / df["n"]
w = df["n"]
tau2 = max(np.average(raw ** 2, weights=w) - np.average(v, weights=w), 1e-6)
tau2_u = max(raw.var() - v.mean(), 1e-6)            # unweighted: the typical move, not the typical game
df["practical_raw"] = raw
df["practical_surplus"] = raw * tau2_u / (tau2_u + v)
df["practical_se"] = np.sqrt(v)

# popularity surplus
u = B["evc_c"] * df["evc"] + B["r100_c"] * df["r100"]
u = u - u.groupby(df["fen_before"]).transform("max")
pred = np.exp(u) / np.exp(u).groupby(df["fen_before"]).transform("sum")
share = df["n"] / g["n"].transform("sum")
df["pred_share"] = pred
df["popularity_surplus"] = np.log(share / pred)
df["eval_dev"] = df["evc_w"]

# route-merged popularity
Bm = json.load(open(P["model_b"]))["B2m_eval_rating_position_route_merged"]["beta"]
adj = pd.read_csv(P["route_merged"],
                  usecols=["fen_before", "move_uci", "adj_pick_rate", "global_pick_rate", "dest_multiplier"])
tr = pd.read_csv(P["transpositions"], usecols=["fen_before", "move_uci", "rejoin_8"])
df = df.merge(adj, on=["fen_before", "move_uci"], how="left").merge(tr, on=["fen_before", "move_uci"], how="left")
df["adj_pick_rate"] = df["adj_pick_rate"].fillna(df["pick_rate"])
adj_share = df["adj_pick_rate"] / df.groupby("fen_before")["adj_pick_rate"].transform("sum")
um = Bm["evc_c"] * df["evc"] + Bm["r100_c"] * df["r100"]
um = um - um.groupby(df["fen_before"]).transform("max")
pred_m = np.exp(um) / np.exp(um).groupby(df["fen_before"]).transform("sum")
df["popularity_surplus_merged"] = np.log(adj_share / pred_m)

Bg = json.load(open(P["model_b"]))["B2g_eval_rating_position_db_wide"]["beta"]
df["global_pick_rate"] = df["global_pick_rate"].fillna(df["pick_rate"])
df["dest_multiplier"] = df["dest_multiplier"].fillna(1.0)
gl_share = df["global_pick_rate"] / df.groupby("fen_before")["global_pick_rate"].transform("sum")
ug = Bg["evc_c"] * df["evc"] + Bg["r100_c"] * df["r100"]
ug = ug - ug.groupby(df["fen_before"]).transform("max")
pred_g = np.exp(ug) / np.exp(ug).groupby(df["fen_before"]).transform("sum")
df["popularity_surplus_global"] = np.log(gl_share / pred_g)

noise_share = np.average(v, weights=w) / np.average(df["S_w"] ** 2, weights=w)
noise_share_u = v.mean() / (df["S_w"] ** 2).mean()
print(f"sampling noise share of within-position score variance: games-weighted {noise_share:.1%}, per move {noise_share_u:.1%}")
print(f"tau (true spread of practical surplus, per move): {np.sqrt(tau2_u)*100:.2f} score points")

cols = ["path_san", "move_san", "side", "ply", "family", "n", "pick_rate", "adj_pick_rate", "rejoin_8", "pred_share",
        "eval_dev", "ev", "S", "S_parent", "rating", "practical_surplus", "practical_se", "popularity_surplus",
        "popularity_surplus_merged", "global_pick_rate", "dest_multiplier", "popularity_surplus_global",
        "tag", "tag_name", "fen_before", "move_uci"]
df[cols].sort_values("n", ascending=False).to_csv(P["metrics"], index=False)


def show(d, title, k=12):
    print(f"\n== {title} ==")
    for _, r in d.head(k).iterrows():
        print(f"  {(r.path_san + ' ' + r.move_san).strip()[:58]:58s} n={r.n:>6,} pick={r.pick_rate:.0%} pred={r.pred_share:.0%} "
              f"evdev={r.eval_dev:+.2f} PS={r.practical_surplus*100:+.1f} pop={r.popularity_surplus:+.2f}")


big = df[df["n"] >= 10 * D["min_games"]]
show(big.sort_values("practical_surplus", ascending=False), "Practical weapons: score more than eval predicts (n >= 10x min games)")
show(big.sort_values("practical_surplus"), "Practical traps for the mover: score less than eval predicts (n >= 10x min games)")
show(big[(big.eval_dev >= 0)].sort_values("popularity_surplus"), "Under-played vs engine (eval >= alternatives, n>=1000)")
print("  -- same list, route-merged --")
for _, r in big[(big.eval_dev >= 0)].sort_values("popularity_surplus_merged").head(12).iterrows():
    print(f"  {(r.path_san + ' ' + r.move_san).strip()[:58]:58s} pick={r.pick_rate:.0%} merged={r.adj_pick_rate:.0%} "
          f"rejoin8={r.rejoin_8:.0%} pop={r.popularity_surplus:+.2f} pop_merged={r.popularity_surplus_merged:+.2f}")
show(big[(big.eval_dev < -0.1)].sort_values("popularity_surplus", ascending=False), "Over-played vs engine (eval < alternatives by >0.1, n>=1000)")
print("  -- same list, DB-wide --")
for _, r in big[(big.eval_dev >= 0)].sort_values("popularity_surplus_global").head(10).iterrows():
    print(f"  {(r.path_san + ' ' + r.move_san).strip()[:58]:58s} pick={r.pick_rate:.0%} global={r.global_pick_rate:.0%} "
          f"mult={r.dest_multiplier:.1f} pop_global={r.popularity_surplus_global:+.2f}")
print("\ncorrelations (per move, n>=100):")
print(df[df.n >= D["min_games"]][["eval_dev", "practical_surplus", "popularity_surplus", "popularity_surplus_merged", "popularity_surplus_global", "rejoin_8", "pick_rate"]].corr().round(3).to_string())
