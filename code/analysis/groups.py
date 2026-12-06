"""Opening groups with a group order.

A group is the subtree under a *named* position of the Lichess opening book (lichess-org/chess-openings, the names
shown on Lichess: "Sicilian Defense", "Sicilian Defense: Najdorf Variation", "... Gambit", "... Attack").
Its order is the ply at which that named position arises: 1.e4 / 1.d4 / 1.Nf3 / 1.c4 are order 1, 1.e4 c5 is order 2,
and so on. Groups nest: a position belongs to every named position on its (first-reached) move path, so the
Najdorf is inside the Sicilian, which is inside the King's Pawn Game. Named positions are matched by position, so a
book position reached by another move order still counts.

For each group and dataset (Masters, Lichess 2000+ without bullet), over the candidate moves of the positions in the
group:
  slope         expected-score pts per pawn of eval vs. alternatives (within position, games-weighted)
  slope_pm      same, every move weighted equally
  slope_rc      same as slope, controlling for the average rating of the players who chose the move
  odds_busy / odds_pos   choice odds per +0.1 pawn (conditional logit; games-weighted / each position once)
Sharpness (from sharpness.py): loss / loss_wc / err = games-weighted means over the group's positions;
decisive / decisive_x = at the group's named position (all later games of the group pass through it).
Estimates need >= MIN_MOVES moves in >= MIN_POS positions. Standard errors are clustered by sub-line (the first
two moves played after the group's named position), because the same games pass through many positions of a line.
-> out/groups.csv
"""
import csv
import glob
import os
import sys
from collections import defaultdict

import chess
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.optimize import minimize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import OUT  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SETS = {"m": "masters", "l": os.environ.get("COMPARE", "lichess_nb")}
MIN_MOVES, MIN_POS = 200, 30


def key(b):
    return " ".join(b.fen().split()[:4])


# ---------- opening book: position -> (eco, name, line) ----------
book = {}
booktree = {key(chess.Board())}        # every position on any book line (named or not)
for f in sorted(glob.glob(os.path.join(HERE, "data", "openings", "*.tsv"))):
    for r in csv.DictReader(open(f), delimiter="\t"):
        b = chess.Board()
        sans = [t for t in r["pgn"].split() if not t.endswith(".")]
        for s in sans:
            b.push_san(s)
            booktree.add(key(b))
        k = key(b)
        if k not in book or len(sans) < book[k][3]:
            book[k] = (r["eco"], r["name"], " ".join(sans), len(sans))
print(f"book positions: {len(book):,}")

# ---------- named-ancestor chain for every position (by its first-reached path) ----------
# A move that leaves the book tree starts an off-book group, named after the nearest named ancestor plus that move
# ("Sicilian Defense: Najdorf Variation, 6.a4"); later moves stay in it. With no named ancestor: "Unclassified, 1.x".
chain_cache = {"": ()}
offbook = {}                            # key -> (eco, name, line, order, parent_line)


def info(k):
    if k in book:
        return book[k][0], book[k][1], book[k][2]
    o = offbook[k]
    return o[0], o[1], o[2]


def chain(path):
    if path in chain_cache:
        return chain_cache[path]
    toks = path.split()
    parent = chain(" ".join(toks[:-1]))
    b = chess.Board()
    for t in toks[:-1]:
        b.push_san(t)
    parent_in_tree = key(b) in booktree
    b.push_san(toks[-1])
    k = key(b)
    if k in book:
        res = parent + ((len(toks), k),)
    elif k not in booktree and parent_in_tree:
        if k not in offbook:
            i = len(toks) - 1
            mv = f"{i // 2 + 1}.{toks[-1]}" if i % 2 == 0 else f"{i // 2 + 1}...{toks[-1]}"
            if parent:
                eco, pname, pline = info(parent[-1][1])
            else:
                eco, pname, pline = "", "Unclassified", ""
            offbook[k] = (eco, f"{pname}, {mv}", path, len(toks), pline)
        res = parent + ((len(toks), k),)
    else:
        res = parent
    chain_cache[path] = res
    return res


def load(name):
    d = pd.read_parquet(OUT / f"{name}_moves.parquet")
    d = d[d["n_cand"] >= 2].copy()
    d["evc"] = d["ev"].clip(-2, 2)
    d["r100"] = d["rating"] / 100
    paths = d.groupby("fen_before")["path_san"].first()
    sys.setrecursionlimit(10000)
    ch = {fen: chain(p) for fen, p in paths.items()}
    d["chain"] = d["fen_before"].map(ch)
    return d


def within(d):
    d = d.copy()
    g = d.groupby("fen_before")
    for c in ("S", "evc", "r100"):
        d[c + "_w"] = d[c] - (d[c] * d["n"]).groupby(d["fen_before"]).transform("sum") / g["n"].transform("sum")
    return d


def wls(d, w, cols):
    try:
        m = sm.WLS(d["S_w"], d[[c + "_w" for c in cols]], weights=w).fit(
            cov_type="cluster", cov_kwds={"groups": d["cl"].astype("category").cat.codes})
        return m.params.iloc[0] * 100, m.bse.iloc[0] * 100
    except Exception:
        return np.nan, np.nan


def clogit(d, per_position):
    d = d.sort_values("fen_before")
    f = d["fen_before"].to_numpy()
    starts = np.flatnonzero(np.r_[True, f[1:] != f[:-1]])
    pid = np.repeat(np.arange(len(starts)), np.diff(np.r_[starts, len(d)]))
    x = (d["evc"] - d.groupby("fen_before")["evc"].transform("mean")).to_numpy()
    n = d["n"].to_numpy(float)
    w = n / np.add.reduceat(n, starts)[pid] if per_position else n
    w = w / w.sum()

    def nll(b):
        u = b[0] * x
        um = np.maximum.reduceat(u, starts)[pid]
        e = np.exp(u - um); den = np.add.reduceat(e, starts)[pid]
        Ex = np.add.reduceat(e / den * x, starts)[pid]
        return -(w * (u - um - np.log(den))).sum(), -np.array([(w * (x - Ex)).sum()])
    b = minimize(nll, [0.0], jac=True, method="L-BFGS-B").x[0]
    return float(np.exp(0.1 * b))


def estimate(d, order):
    out = {"positions": d["fen_before"].nunique(), "moves": len(d)}
    if out["moves"] < MIN_MOVES or out["positions"] < MIN_POS:
        return out
    d = within(d)
    d["cl"] = d["path_san"].str.split().str[:order + 2].str.join(" ")
    out["slope"], out["slope_se"] = wls(d, d["n"], ["evc"])
    out["slope_pm"], out["slope_pm_se"] = wls(d, np.ones(len(d)), ["evc"])
    out["slope_rc"], out["slope_rc_se"] = wls(d, d["n"], ["evc", "r100"])
    out["odds_busy"] = clogit(d, False)
    out["odds_pos"] = clogit(d, True)
    return out


data = {s: load(n) for s, n in SETS.items()}
shared = set(data["m"]["fen_before"]) & set(data["l"]["fen_before"])
members = {s: defaultdict(list) for s in data}
for s, d in data.items():
    for i, ch in zip(d.index, d["chain"]):
        for _, k in ch:
            members[s][k].append(i)
games_at = {}
for s, n in SETS.items():
    raw = pd.read_parquet(OUT / f"{n}_moves.parquet")
    games_at[s] = raw.groupby("fen_before")["parent_games"].first().to_dict()
root_games = {s: max(games_at[s].values()) for s in SETS}

POS = {s: pd.read_parquet(OUT / f"{n}_positions.parquet").set_index("fen_before") for s, n in SETS.items()}


_ep = OUT / "engine_sharpness.parquet"
ENG = pd.read_parquet(_ep).set_index("fen_before")[["gap", "near"]] if _ep.exists() else None


def sharp(sub, s, k, out):
    """Group sharpness: games-weighted mean loss over the group's positions; extra decisiveness at its entry position."""
    ps = POS[s].reindex(sub["fen_before"].unique()).dropna(subset=["loss"])
    if len(ps):
        w = ps["games"]
        for c in ("loss", "loss_wc", "err"):
            out[f"{c}_{s}"] = float(np.average(ps[c], weights=w))
    if ENG is not None and s == "m":                  # engine-only sharpness, on positions both databases share
        eg = ENG.reindex(sub["fen_before"].unique()).dropna()
        out["eng_pos"] = len(eg)
        if len(eg) >= 20:
            out["onlymove"], out["gap_mean"] = float((eg["near"] == 1).mean()), float(eg["gap"].mean())
    e = POS[s].loc[k] if k in POS[s].index else None
    out[f"decisive_{s}"] = e["decisive"] if e is not None else np.nan
    out[f"decisive_x_{s}"] = e["decisive_x"] if e is not None else np.nan


rows = []
keys = set(members["m"]) | set(members["l"])
for k in keys:
    if k in book:
        eco, name, line, order = book[k]
        toks = line.split()
        b = chess.Board()
        anc = []
        for t in toks[:-1]:
            b.push_san(t)
            if key(b) in book:
                anc.append(key(b))
        parent, kind = (book[anc[-1]][2] if anc else ""), "book"
    else:
        eco, name, line, order, parent = offbook[k]
        kind = "offbook"
    r = {"order": order, "eco": eco, "name": name, "line": line, "parent_line": parent, "kind": kind}
    for s, d in data.items():
        sub = d.loc[members[s].get(k, [])]
        r[f"games_{s}"] = games_at[s].get(k, np.nan)
        r[f"share_{s}"] = r[f"games_{s}"] / root_games[s] if pd.notna(r[f"games_{s}"]) else np.nan
        for kk, v in estimate(sub, order).items():
            r[f"{kk}_{s}"] = v
        sh = sub[sub["fen_before"].isin(shared)]
        e = estimate(sh, order)
        r[f"shared_moves_{s}"] = e["moves"]
        r[f"shared_slope_{s}"] = e.get("slope", np.nan)
        r[f"shared_slope_rc_{s}"] = e.get("slope_rc", np.nan)
        r[f"shared_slope_rc_se_{s}"] = e.get("slope_rc_se", np.nan)
        sharp(sub, s, k, r)
    rows.append(r)
G = pd.DataFrame(rows).sort_values(["order", "games_m"], ascending=[True, False])
G.to_csv(OUT / "groups.csv", index=False)
est = G["slope_m"].notna() & G["slope_l"].notna()
print(f"groups: {len(G):,}; with estimates in both datasets: {est.sum():,}")
print(G.groupby("order").agg(groups=("name", "size"), estimable=("slope_m", lambda s: s.notna().sum())).head(12).T.to_string())
