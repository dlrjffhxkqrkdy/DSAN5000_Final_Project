"""Robustness: re-estimate models A1 and B on the positions present in BOTH trees (same positions, same engine),
so differences between Masters and Lichess cannot come from the two trees covering different positions.
COMPARE=lichess_nb (default) | lichess.   -> out/matched_<x>.json"""
import json
import os
import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.optimize import minimize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import DATASETS, OUT  # noqa: E402

OTHER = os.environ.get("COMPARE", "lichess_nb")
D = {n: pd.read_parquet(OUT / f"{n}_moves.parquet") for n in ("masters", OTHER)}
D = {n: d[d["n_cand"] >= 2] for n, d in D.items()}
shared = set(D["masters"]["fen_before"]) & set(D[OTHER]["fen_before"])


def within(d):
    d = d.copy()
    d["evc"] = d["ev"].clip(-2, 2); d["r100"] = d["rating"] / 100
    for c in ("S", "evc", "r100"):
        d[c + "_w"] = d[c] - (d[c] * d["n"]).groupby(d["fen_before"]).transform("sum") / d["n"].groupby(d["fen_before"]).transform("sum")
    return d


def model_a(d, w, cols=("evc",)):
    X = d[[c + "_w" for c in cols]]
    m = sm.WLS(d["S_w"], X, weights=w).fit(cov_type="cluster", cov_kwds={"groups": d["family"].astype("category").cat.codes})
    return {c: (round(m.params.iloc[i] * 100, 2), round(m.bse.iloc[i] * 100, 2)) for i, c in enumerate(cols)}


def clogit(d, per_position):
    d = d.sort_values("fen_before").reset_index(drop=True)
    starts = np.flatnonzero(np.r_[True, d["fen_before"].values[1:] != d["fen_before"].values[:-1]])
    pid = np.repeat(np.arange(len(starts)), np.diff(np.r_[starts, len(d)]))
    x = (d["evc"] - d.groupby("fen_before")["evc"].transform("mean")).to_numpy()
    n = d["n"].to_numpy(float)
    w = n / np.add.reduceat(n, starts)[pid] if per_position else n

    def nll(b):
        u = b[0] * x
        um = np.maximum.reduceat(u, starts)[pid]
        e = np.exp(u - um); den = np.add.reduceat(e, starts)[pid]; p = e / den
        Ex = np.add.reduceat(p * x, starts)[pid]
        return -(w * (u - um - np.log(den))).sum(), -np.array([(w * (x - Ex)).sum()])
    b = minimize(nll, [0.0], jac=True, method="L-BFGS-B").x[0]
    return round(float(np.exp(0.1 * b)), 3)


res = {"shared_positions": len(shared)}
for name, d in D.items():
    for scope, dd in (("all", d), ("shared", d[d["fen_before"].isin(shared)])):
        dd = within(dd)
        res[f"{name}_{scope}"] = {
            "moves": int(len(dd)),
            "A1_games": model_a(dd, dd["n"]), "A1_per_move": model_a(dd, np.ones(len(dd))),
            "A1_rating_ctrl": model_a(dd, dd["n"], ("evc", "r100")),
            "choice_odds_busy": clogit(dd, False), "choice_odds_per_position": clogit(dd, True)}
json.dump(res, open(OUT / f"matched_{OTHER}.json", "w"), indent=1)
print(json.dumps(res, indent=1))
