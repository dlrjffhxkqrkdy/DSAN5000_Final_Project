"""Figures for report/report.qmd (run from the project root: python3 code/report_figures.py)."""
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import statsmodels.api as sm

OUT, FIG = "data/processed-data/", "report/figures/"
moves = pd.read_parquet(OUT + "moves.parquet")
pos = pd.read_parquet(OUT + "positions.parquet")
DB = {"masters": "Masters", "lichess2000": "Lichess 2000+"}
COL = {"masters": "#1f5fbf", "lichess2000": "#e07b39"}
plt.rcParams.update({"figure.dpi": 150, "axes.spines.top": False, "axes.spines.right": False, "font.size": 11})


def slope(d, rating):
    d = d[d.n_cand >= 2].dropna(subset=["rating"]).copy()
    g = d.groupby("fen_before")
    for c in ["S", "ev_dev", "rating"]:
        d[c + "_w"] = d[c] - (d[c] * d.move_games).groupby(d.fen_before).transform("sum") / g.move_games.transform("sum")
    X = d[["ev_dev_w", "rating_w"]].assign(rating_w=d.rating_w / 100) if rating else d[["ev_dev_w"]]
    cl = d.path_san.str.split().str[:4].str.join(" ").astype("category").cat.codes
    m = sm.WLS(d.S_w, X, weights=d.move_games).fit(cov_type="cluster", cov_kwds={"groups": cl})
    return m.params.iloc[0] * 100, m.bse.iloc[0] * 100


# 1. value of a pawn
labels = ["All positions", "Players of equal rating", "Same positions,\nequal rating"]
vals = {k: [slope(d, False), slope(d, True), slope(d[d.shared_position], True)] for k, d in moves.groupby("db")}
fig, ax = plt.subplots(figsize=(8, 4))
x = np.arange(3)
for i, k in enumerate(["masters", "lichess2000"]):
    b = [v[0] for v in vals[k]]; e = [v[1] * 1.96 for v in vals[k]]
    ax.bar(x + (i - .5) * .38, b, .38, yerr=e, capsize=4, color=COL[k], label=DB[k])
    for xi, bi, ei in zip(x, b, e):
        ax.text(xi + (i - .5) * .38, bi + ei + .3, f"{bi:.1f}", ha="center", fontsize=10)
ax.set_xticks(x, labels); ax.set_ylabel("expected-score points per pawn")
ax.set_title("What one pawn of engine advantage is worth in real games"); ax.legend(frameon=False)
fig.tight_layout(); fig.savefig(FIG + "pawn_value.png"); plt.close(fig)

# 2. engine-following
def follow(o, gap=.3):
    r = o ** (gap / .1); return r / (1 + r)
fig, ax = plt.subplots(figsize=(7, 4.2))
for i, k in enumerate(["masters", "lichess2000"]):
    B = json.load(open(OUT + f"pipeline/{k}_model_b.json"))
    v = [follow(B["B2m_eval_rating_games_route_merged"]["odds_per_0.1_pawn"]), follow(B["B2m_eval_rating_position_route_merged"]["odds_per_0.1_pawn"])]
    ax.barh(np.arange(2) + (i - .5) * .38, [x_ * 100 for x_ in v], .38, color=COL[k], label=DB[k])
    for j, x_ in enumerate(v):
        ax.text(x_ * 100 + 1, j + (i - .5) * .38, f"{x_:.0%}", va="center")
ax.axvline(50, color="grey", ls="--", lw=1); ax.text(51, -.45, "50% = eval ignored", color="grey", fontsize=9)
ax.set_yticks([0, 1], ["Busy positions\n(weighted by games)", "Every position\ncounted once"]); ax.set_xlim(0, 100)
ax.set_xlabel("% choosing the better of two moves 0.3 pawn apart"); ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(.5, -.22), ncol=2)
ax.set_title("How closely players follow the engine"); fig.tight_layout(); fig.savefig(FIG + "engine_following.png"); plt.close(fig)

# 3. only-move positions
fig, ax = plt.subplots(figsize=(7.5, 3.8))
eg = pos[(pos.n_cand >= 2)].dropna(subset=["best_gap"])
for k, d in eg.groupby("db"):
    g = d.groupby(pd.cut(d.best_gap, [-.01, .1, .3, .6, 1, 3.01]), observed=True).loss_cp.median()
    ax.plot(range(len(g)), g.values, color=COL[k], lw=2.5, marker="o", label=DB[k])
ax.set_xticks(range(5), ["< 0.1", "0.1–0.3", "0.3–0.6", "0.6–1", "≥ 1"])
ax.set(xlabel="how much better the engine's top move is than its second choice (pawns)", ylabel="eval lost per move (centipawns)")
ax.set_title("When only one move works, club players go wrong far more often"); ax.legend(frameon=False)
fig.tight_layout(); fig.savefig(FIG + "only_move.png"); plt.close(fig)
print("figures written; pawn values:", {k: [round(v[0], 1) for v in vv] for k, vv in vals.items()})
