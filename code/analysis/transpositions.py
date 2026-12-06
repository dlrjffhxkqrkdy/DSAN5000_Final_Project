"""Transposition analysis on the explorer graph (run from opening_tagger/).

Two measures per move M (edge parent -> child C), both from cached explorer counts:
  inflow_share     n(M) / N(C): share of all games in C that arrived via this move order.
                   < 0.5 means M mostly feeds into a position that is usually reached by another move order.
  rejoin_k         Probability that a game, after M, merges within k further plies into a position it
                   reaches by a minority route (inflow share < 0.5), i.e. transposes into another line.
                   The explorer stores positions, not individual games, so this assumes move choice depends
                   only on the position (Markov). Unexplored continuations count as "no transposition",
                   so it is a lower bound.
"""
import json
import sqlite3
import sys
from functools import lru_cache

import chess
import pandas as pd

import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from config import CACHE, D, NAME, P  # noqa: E402

DB = D["db"]
OUT = P["transpositions"]
MIN_EDGE = D["min_move_games"]
MIN_POS = D["min_games"]
sys.setrecursionlimit(10000)


def key(b):
    return " ".join(b.fen().split()[:4])


con = sqlite3.connect(f"file:{CACHE}?mode=ro", uri=True)
N, edges = {}, {}
for fen, body in con.execute("SELECT fen, body FROM explorer WHERE db=?", (DB,)):
    d = json.loads(body)
    N[fen] = d["white"] + d["draws"] + d["black"]
    b = chess.Board(fen + " 0 1")
    out = []
    for m in d.get("moves", []):
        n = m["white"] + m["draws"] + m["black"]
        if n < MIN_EDGE:
            continue
        c = b.copy(stack=False); c.push_uci(m["uci"])
        out.append((m["uci"], m["san"], n, key(c)))
    edges[fen] = out


def inflow(n, child):
    # child never fetched (<100 games): treat as its own route. Edge and position counts can disagree slightly
    # in the explorer, so the share is capped at 1.
    return min(n / N[child], 1.0) if child in N else 1.0


@lru_cache(maxsize=None)
def rejoin(pos, k):
    """P(game at `pos` transposes within k plies)."""
    if k == 0 or pos not in N:
        return 0.0
    tot = N[pos]
    p = 0.0
    for _, _, n, child in edges.get(pos, []):
        p += (n / tot) * (1.0 if inflow(n, child) < 0.5 else rejoin(child, k - 1))
    return p


rows = []
for pos, out in edges.items():
    if N[pos] < MIN_POS:
        continue
    for uci, san, n, child in out:
        rows.append({"fen_before": pos, "move_uci": uci, "move_san": san, "n": n,
                     "child_games": N.get(child), "inflow_share": inflow(n, child),
                     "rejoin_4": rejoin(child, 4), "rejoin_8": rejoin(child, 8)})
t = pd.DataFrame(rows)
meta = pd.read_csv(P["crawl"], usecols=["fen_before", "move_uci", "path_san", "pick_rate"])
if meta is not None:
    t = t.merge(meta, on=["fen_before", "move_uci"], how="left")
t.to_csv(OUT, index=False)

known = t[t["child_games"].notna()]
w = known["n"]
print(f"moves {len(t):,}; with child counts {len(known):,}")
print(f"moves whose child is mostly reached another way (inflow<0.5): {(known.inflow_share < .5).mean():.1%} of moves, "
      f"{(w * (known.inflow_share < .5)).sum() / w.sum():.1%} of games")
print(f"mean rejoin within 4 / 8 plies (per move): {t.rejoin_4.mean():.1%} / {t.rejoin_8.mean():.1%};"
      f" games-weighted: {(t.rejoin_4*t.n).sum()/t.n.sum():.1%} / {(t.rejoin_8*t.n).sum()/t.n.sum():.1%}")
print(known.inflow_share.describe(percentiles=[.05, .1, .25, .5]).round(3).to_string())
look = [("e4 e6", "Nc3"), ("d4 Nf6", "c4"), ("d4 Nf6 c4", "c6"), ("Nf3", "e6"), ("e4 c5 Nf3 d6 d4", "Nf6"),
        ("Nf3", "Nf6"), ("Nf3", "d5"), ("c4", "Nf6"), ("c4", "e5"), ("e4 c5", "Nc3"), ("d4 Nf6 Nf3", "e6"), ("e4 e5", "Nc3")]
print()
for p, m in look:
    r = t[(t.path_san.fillna("") == p) & (t.move_san == m)]
    if len(r):
        r = r.iloc[0]
        print(f"  {p+' '+m:22s} n={r.n:>7,} child={r.child_games:>9,.0f} inflow={r.inflow_share:5.1%} rejoin4={r.rejoin_4:5.1%} rejoin8={r.rejoin_8:5.1%}")
print("\nbiggest-traffic moves by rejoin_8 (n>=5000):")
for _, r in t[t.n >= 5000].sort_values("rejoin_8", ascending=False).head(12).iterrows():
    print(f"  {(str(r.path_san) if pd.notna(r.path_san) else '')+' '+r.move_san:34s} n={r.n:>7,} inflow={r.inflow_share:5.1%} rejoin8={r.rejoin_8:5.1%}")
