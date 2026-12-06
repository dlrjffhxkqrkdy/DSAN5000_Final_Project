"""Model A: does the engine eval explain practical results?

A1  Within-position (position fixed effects) weighted regression:
      S_im - S̄_i  =  b * (ev_im - ēv_i)  [+ c * (rating_im - r̄_i)]  + e
    weights = games; standard errors clustered by opening family.
A2  Non-linearity: binned within-position eval deviation vs. score deviation.
A3  Heterogeneity: slope by game phase (ply bucket).
A4  Absolute curve: expected score vs. eval after the move (fractional logit).
"""
import json

import numpy as np
import pandas as pd

import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from config import CACHE, D, NAME, P  # noqa: E402
import statsmodels.api as sm

df = pd.read_parquet(P["moves"])
df = df[df["n_cand"] >= 2].copy()
df["evc"] = df["ev"].clip(-2, 2)                         # winsorise blunders
df["r100"] = df["rating"] / 100


def within(d, cols, w="n", g="fen_before"):
    out = d.copy()
    for c in cols:
        m = (d[c] * d[w]).groupby(d[g]).transform("sum") / d[w].groupby(d[g]).transform("sum")
        out[c + "_w"] = d[c] - m
    return out


df = within(df, ["S", "evc", "r100"])
res = {}


def fit(d, xs, weights, label):
    X = d[[x + "_w" for x in xs]]
    m = sm.WLS(d["S_w"], X, weights=weights).fit(cov_type="cluster", cov_kwds={"groups": d["family"].astype("category").cat.codes})
    res[label] = {"n_moves": int(len(d)), "params": m.params.round(4).to_dict(), "se": m.bse.round(4).to_dict(),
                  "r2_within": round(float(m.rsquared), 4)}
    return m


fit(df, ["evc"], df["n"], "A1_games_weighted")
fit(df, ["evc", "r100"], df["n"], "A1_with_rating")
fit(df, ["evc"], np.sqrt(df["n"]), "A1_sqrt_weighted")
fit(df, ["evc"], np.ones(len(df)), "A1_unweighted")

# A2 bins of within-position eval deviation
bins = [-2, -0.5, -0.3, -0.2, -0.1, -0.05, 0.05, 0.1, 0.2, 0.3, 0.5, 2]
df["bin"] = pd.cut(df["evc_w"], bins)
b = df.groupby("bin", observed=True).apply(lambda x: pd.Series({
    "moves": len(x), "games": x["n"].sum(),
    "ev_dev": np.average(x["evc_w"], weights=x["n"]), "score_dev": np.average(x["S_w"], weights=x["n"])}))
b.to_csv(P["a2_bins"])
res["A2_bins"] = b.round(4).reset_index().astype({"bin": str}).to_dict("records")

# A3 by phase
df["phase"] = pd.cut(df["ply"], [-1, 9, 19, 29, 200], labels=["ply 0-9", "ply 10-19", "ply 20-29", "ply 30+"])
res["A3_phase"] = {}
for ph, d in df.groupby("phase", observed=True):
    m = sm.WLS(d["S_w"], d[["evc_w"]], weights=d["n"]).fit()
    res["A3_phase"][str(ph)] = {"slope": round(float(m.params.iloc[0]), 4), "se": round(float(m.bse.iloc[0]), 4), "moves": int(len(d))}

# A4 absolute: score vs eval after the move, fractional logit
d = pd.read_parquet(P["moves"])
d["evc"] = d["ev"].clip(-3, 3)
X = sm.add_constant(d[["evc"]])
glm = sm.GLM(d["S"], X, family=sm.families.Binomial(), var_weights=d["n"]).fit()
res["A4_logit"] = {"const": round(float(glm.params["const"]), 4), "slope": round(float(glm.params["evc"]), 4)}
grid = np.round(np.arange(-1.5, 1.51, 0.25), 2)
res["A4_curve"] = {str(x): round(float(1 / (1 + np.exp(-(glm.params["const"] + glm.params["evc"] * x)))), 4) for x in grid}
d["evbin"] = pd.cut(d["evc"], np.arange(-1.6, 1.61, 0.2))
emp = d.groupby("evbin", observed=True).apply(lambda x: pd.Series({"games": x["n"].sum(), "ev": np.average(x["evc"], weights=x["n"]),
      "S": np.average(x["S"], weights=x["n"]), "draw": np.average(x["draw"], weights=x["n"])}))
emp.to_csv(P["a4_emp"])

json.dump(res, open(P["model_a"], "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in res.items() if k != "A2_bins"}, indent=1, default=str))
print(b.round(4).to_string())
print(emp.round(3).to_string())
