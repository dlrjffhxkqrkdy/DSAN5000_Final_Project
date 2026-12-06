"""Where do transposing games go? For the move that enters each opening group (groups.csv), the distribution of
merge points: positions reached by a minority route within 8 plies (same Markov walk as transpositions.py), each
labelled with the opening group the position belongs to.
-> out/merge_dest.json  {dataset: {"<fen_before> <uci>": [[group name, line, share of games], ...]}}
"""
import json
import os
import sqlite3
import sys
from collections import defaultdict
from functools import lru_cache

import chess
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import CACHE, DATASETS, OUT  # noqa: E402

K = 8
SETS = {"m": "masters", "l": os.environ.get("COMPARE", "lichess_nb")}
sys.setrecursionlimit(10000)


def key(b):
    return " ".join(b.fen().split()[:4])


G = pd.read_csv(OUT / "groups.csv", usecols=["name", "line", "order"])
pos_group = {}                                   # position -> (name, line) of the group named at that position
starts = []
for name, line in zip(G["name"], G["line"]):
    b = chess.Board()
    toks = line.split()
    for t in toks[:-1]:
        b.push_san(t)
    before = key(b)
    mv = b.parse_san(toks[-1])
    b.push(mv)
    pos_group[key(b)] = (name, line)
    starts.append((before, mv.uci()))


def group_of(path):
    """Deepest group position along a path (the group a position belongs to)."""
    b = chess.Board()
    best = ("", "")
    for t in path.split():
        b.push_san(t)
        best = pos_group.get(key(b), best)
    return best


out = {}
con = sqlite3.connect(f"file:{CACHE}?mode=ro", uri=True)
for s, name in SETS.items():
    D = DATASETS[name]
    N, edges = {}, {}
    for fen, body in con.execute("SELECT fen, body FROM explorer WHERE db=?", (D["db"],)):
        d = json.loads(body)
        N[fen] = d["white"] + d["draws"] + d["black"]
        b = chess.Board(fen + " 0 1")
        e = []
        for m in d.get("moves", []):
            n = m["white"] + m["draws"] + m["black"]
            if n < D["min_move_games"]:
                continue
            c = b.copy(stack=False); c.push_uci(m["uci"])
            e.append((m["uci"], n, key(c)))
        edges[fen] = e
    inflow = lambda n, child: min(n / N[child], 1.0) if child in N else 1.0

    @lru_cache(maxsize=None)
    def dest(pos, k):
        """{merge position: probability} for a game now at `pos`, within k plies."""
        if k == 0 or pos not in N:
            return {}
        res = defaultdict(float)
        for _, n, child in edges.get(pos, []):
            w = n / N[pos]
            if inflow(n, child) < 0.5:
                res[child] += w
            else:
                for q, p in dest(child, k - 1).items():
                    res[q] += w * p
        return dict(res)

    paths = pd.read_csv(OUT.parent.parent / "out" / f"{D['db']}.csv", usecols=["fen_before", "path_san"],
                        keep_default_na=False).drop_duplicates("fen_before").set_index("fen_before")["path_san"]
    res = {}
    for before, uci in starts:
        if before not in edges:
            continue
        hit = [(n, child) for u, n, child in edges[before] if u == uci]
        if not hit:
            continue
        n, child = hit[0]
        dd = dest(child, K)
        if sum(dd.values()) < 0.05:
            continue
        agg = defaultdict(float)
        for q, p in dd.items():
            if q in paths.index:
                agg[group_of(paths[q])] += p
            else:                                 # merge point is a leaf we never expanded: label by its parent
                agg[("", "")] += p
        top = sorted(agg.items(), key=lambda x: -x[1])[:3]
        res[f"{before} {uci}"] = [[g[0], g[1], round(p, 4)] for g, p in top if p >= 0.01]
    out[s] = res
    print(name, len(res), "entering moves with merges")
    dest.cache_clear()
json.dump(out, open(OUT / "merge_dest.json", "w"), ensure_ascii=False)
