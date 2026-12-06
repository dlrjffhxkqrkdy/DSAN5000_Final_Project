"""Transposition-adjusted ("route-merged") pick rate.  Run from opening_tagger/.

Raw pick rate counts a move order, not where it leads: 1.e4 e6 2.Nc3 is played in 1% of games, but
2...d5 3.d4 lands in the French main line that most players reach via 2.d4 d5 3.Nc3.

For a position P and a horizon of k plies:
  f_M(D)  share of the games after move M that are at position D k plies later
  F_P(D)  share of all games from P that are at D k plies later, by any move order
The route-merged pick rate of M is the least-squares projection of F_P onto f_M:
      adj_M = sum_D f_M(D) * F_P(D) / sum_D f_M(D)^2        (capped at 1)
If no other move order reaches M's destinations, F_P(D) = p_M * f_M(D) and adj_M = p_M exactly.
If other move orders also lead there, adj_M grows toward the share of games that end up where M leads.

DB-wide version (global_pick_rate): same projection, but with N(D), the number of games in the whole database
that reach D by any route (including routes from other earlier positions, e.g. 1...d5 into the Slav):
      g_M = sum_D f_M(D) * N(D) / sum_D f_M(D)^2
then normalised so the candidate moves of P sum to 1. Without any transposition N(D) = n_M * f_M(D) and the
result equals the raw pick rate. dest_multiplier = g_M / n_M: how many times more games reach M's destinations
than M itself sends there (1 = no transposition).

The explorer stores positions, not game paths, so flows assume that the next move depends only on the
current position (Markov). Mass that leaves the explored graph (rare moves, positions < 100 games) stops
where it leaves, at a destination private to that position, so it never counts as a transposition.
"""
import json
import sqlite3
import sys
import time
from collections import defaultdict

import chess
import numpy as np
import pandas as pd

import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from config import CACHE, D, NAME, P  # noqa: E402

DB = D["db"]
K = int(sys.argv[1]) if len(sys.argv) > 1 else 8
OUT = P["route_merged"] if K == 8 else str(P["route_merged"]).replace("_k8", f"_k{K}")
MIN_EDGE = D["min_move_games"]
MIN_POS = D["min_games"]


def key(b):
    return " ".join(b.fen().split()[:4])


con = sqlite3.connect(f"file:{CACHE}?mode=ro", uri=True)
N, E = {}, {}
for fen, body in con.execute("SELECT fen, body FROM explorer WHERE db=?", (DB,)):
    d = json.loads(body)
    N[fen] = d["white"] + d["draws"] + d["black"]
    b = chess.Board(fen + " 0 1")
    out = []
    for m in d.get("moves", []):
        n = m["white"] + m["draws"] + m["black"]
        if n >= MIN_EDGE:
            c = b.copy(stack=False); c.push_uci(m["uci"])
            out.append((m["uci"], n, key(c)))
    E[fen] = out

memo = {}


def flow(pos, h):
    """Distribution over destinations h plies after `pos` (dict dest -> prob)."""
    if h == 0 or pos not in N or N[pos] < MIN_POS or not E.get(pos):
        return {pos: 1.0}
    k = (pos, h)
    if k in memo:
        return memo[k]
    tot = N[pos]
    res = defaultdict(float)
    used = 0
    for _, n, child in E[pos]:
        p = n / tot
        used += n
        for d, q in flow(child, h - 1).items():
            res[d] += p * q
    rest = max(tot - used, 0) / tot
    if rest > 0:
        res[("rare", pos)] += rest                      # games that leave via rare moves: private destination
    res = dict(res)
    if h <= 3:                                           # memoise the small, heavily reused sub-results
        memo[k] = res
    return res


t0 = time.time()
rows = []
for i, (P, out) in enumerate(E.items()):
    if N[P] < MIN_POS or len(out) < 2:
        continue
    tot = N[P]
    fM = {u: flow(c, K - 1) for u, n, c in out}
    F = defaultdict(float)
    for u, n, c in out:
        for d, q in fM[u].items():
            F[d] += n / tot * q
    batch = []
    for u, n, c in out:
        f = fM[u]
        num = sum(q * F[d] for d, q in f.items())
        den = sum(q * q for q in f.values())
        # DB-wide: games reaching each destination from anywhere; unknown or private destinations count as own flow
        g = sum(q * max(N.get(d, 0) if isinstance(d, str) else 0, n * q) for d, q in f.items()) / den
        batch.append({"fen_before": P, "move_uci": u, "n": n, "pick_rate": n / tot,
                      "adj_pick_rate": min(num / den, 1.0), "dest_concentration": den, "g": g})
    gs = sum(b["g"] for b in batch)
    for b in batch:
        b["global_pick_rate"] = b["g"] / gs
        b["dest_multiplier"] = b.pop("g") / b["n"]
    rows.extend(batch)
    if i % 10000 == 0:
        print(f"  {i:,} positions, {time.time()-t0:.0f}s", flush=True)
r = pd.DataFrame(rows)
r["adj_ratio"] = r["adj_pick_rate"] / r["pick_rate"]
r.to_csv(OUT, index=False)
print(f"done in {time.time()-t0:.0f}s -> {OUT}")
w = r["n"]
print(f"moves whose DB-wide rate is >= 2x the raw rate: {(r.global_pick_rate >= 2 * r.pick_rate).mean():.1%} of moves, "
      f"{(w * (r.global_pick_rate >= 2 * r.pick_rate)).sum() / w.sum():.1%} of games")
print(f"moves whose merged rate is >= 2x the raw rate: {(r.adj_ratio >= 2).mean():.1%} of moves, "
      f"{(w * (r.adj_ratio >= 2)).sum() / w.sum():.1%} of games")
