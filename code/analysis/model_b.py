"""Model B: what drives the players' choice of move?

Conditional (multinomial) logit within each position:
    P(move m | position i) = exp(x_m . beta) / sum_j exp(x_j . beta)
over the candidate moves stored for the position (moves with >= 10 games).
x = eval deviation (pawns), rating deviation (per 100 Elo), score deviation (expected score, 0-1).
Two weightings: by games (big positions dominate) and one-vote-per-position (each position weight 1).
"""
import json

import numpy as np
import pandas as pd

import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from config import CACHE, D, NAME, P  # noqa: E402
from scipy.optimize import minimize

df = pd.read_parquet(P["moves"])
df = df[df["n_cand"] >= 2]
# route-merged pick rates (transpositions within the next 8 plies merged), normalised to sum to 1 per position
adj = pd.read_csv(P["route_merged"], usecols=["fen_before", "move_uci", "adj_pick_rate", "global_pick_rate"])
df = df.merge(adj, on=["fen_before", "move_uci"], how="left")
df["adj_pick_rate"] = df["adj_pick_rate"].fillna(df["pick_rate"])
df["global_pick_rate"] = df["global_pick_rate"].fillna(df["pick_rate"])
df = df.sort_values("fen_before").reset_index(drop=True)
df["evc"] = df["ev"].clip(-2, 2)
df["r100"] = df["rating"] / 100
for c in ("evc", "r100", "S"):                           # centre within position (does not change the logit)
    df[c + "_c"] = df[c] - df.groupby("fen_before")[c].transform("mean")
starts = np.flatnonzero(np.r_[True, df["fen_before"].values[1:] != df["fen_before"].values[:-1]])
pos_id = np.repeat(np.arange(len(starts)), np.diff(np.r_[starts, len(df)]))
n = df["n"].to_numpy(float)
share = n / np.add.reduceat(n, starts)[pos_id]
adj = df["adj_pick_rate"].to_numpy(float)
adj_share = adj / np.add.reduceat(adj, starts)[pos_id]
n_adj = adj_share * np.add.reduceat(n, starts)[pos_id]
gl = df["global_pick_rate"].to_numpy(float)
gl_share = gl / np.add.reduceat(gl, starts)[pos_id]
n_gl = gl_share * np.add.reduceat(n, starts)[pos_id]


def fit(cols, weight, merged=False):
    X = df[cols].to_numpy(float)
    if merged == "global":                                # outcome = DB-wide destination shares
        wm = n_gl if weight == "games" else gl_share
    elif merged:                                          # outcome = route-merged shares
        wm = n_adj if weight == "games" else adj_share
    else:
        wm = n if weight == "games" else share            # games-weighted, or each position counts once

    def nll(b):
        u = X @ b
        umax = np.maximum.reduceat(u, starts)[pos_id]
        e = np.exp(u - umax)
        denom = np.add.reduceat(e, starts)[pos_id]
        p = e / denom
        ll = (wm * (u - umax - np.log(denom))).sum()
        # gradient: sum_m w_m (x_m - E_p[x])
        W = np.add.reduceat(wm, starts)[pos_id]
        Ex = np.vstack([np.add.reduceat(p * X[:, k], starts)[pos_id] for k in range(X.shape[1])]).T
        grad = (wm[:, None] * (X - Ex)).sum(0)
        return -ll, -grad

    r = minimize(nll, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B")
    b = r.x
    # pseudo R2 vs. equal-probability baseline
    u0 = np.zeros(len(df)); ll0 = (wm * (-np.log(np.diff(np.r_[starts, len(df)])[pos_id]))).sum()
    return {"beta": dict(zip(cols, np.round(b, 4))), "mcfadden_r2": round(1 - r.fun / -ll0, 4),
            "odds_per_0.1_pawn": round(float(np.exp(b[0] * 0.1)), 3)}


res = {}
for w in ("games", "position"):
    res[f"B1_eval_{w}"] = fit(["evc_c"], w)
    res[f"B2_eval_rating_{w}"] = fit(["evc_c", "r100_c"], w)
    res[f"B3_eval_rating_score_{w}"] = fit(["evc_c", "r100_c", "S_c"], w)
    res[f"B2m_eval_rating_{w}_route_merged"] = fit(["evc_c", "r100_c"], w, merged=True)
    res[f"B2g_eval_rating_{w}_db_wide"] = fit(["evc_c", "r100_c"], w, merged="global")
json.dump(res, open(P["model_b"], "w"), indent=1, default=float)
print(json.dumps(res, indent=1, default=float))
