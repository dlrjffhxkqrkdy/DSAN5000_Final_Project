"""Usage

  export LICHESS_TOKEN=lip_xxx
  python -m opening_tagger crawl --db both --engine ./stockfish --max-ply 8
  python -m opening_tagger crawl --db lichess --start "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6" --max-ply 16
  python -m opening_tagger report "out/masters_*.json" "out/lichess_*.json" -o out/report.html
  python -m opening_tagger retag "out/masters_*.json" --pick-low 0.15   # re-tag saved results
  python -m opening_tagger tags            # print the 27 tags
"""
from __future__ import annotations

import argparse
import glob
import os
import sys

import chess

from . import report
from .crawl import Settings, crawl, retag, save
from .sources import Cache, Engine, Explorer, lichess_spec, masters_spec
from .tags import TAGS


def _start_board(moves: str) -> chess.Board:
    b = chess.Board()
    for tok in moves.split():
        tok = tok.split(".")[-1] if "." in tok else tok
        if tok:
            b.push_san(tok)
    return b


def cmd_crawl(a):
    os.makedirs(a.out, exist_ok=True)
    cache = Cache(a.cache)
    explorer = Explorer(cache)
    engine = Engine(cache, a.engine, depth=a.depth, threads=a.threads, hash_mb=a.hash)
    st = Settings(min_games=a.min_games, min_move_games=a.min_move_games, max_ply=a.max_ply or 10**6,
                  max_positions=a.max_positions or 10**9, eval_baseline=a.eval_baseline, wdl_mode=a.wdl_mode,
                  band=a.band, pick_low=a.pick_low)
    start = _start_board(a.start) if a.start else None
    specs = []
    if a.db in ("masters", "both"):
        specs.append((masters_spec(a.masters_since, a.masters_until), f"{a.masters_since}–{a.masters_until}"))
    if a.db in ("lichess", "both"):
        specs.append((lichess_spec(a.ratings, a.since, a.until, a.speeds),
                      f"{a.since} – {a.until} · ratings {a.ratings}" + (f" · {a.speeds}" if a.speeds else "")))
    settings_txt = (f"parent position ≥{st.min_games} games · move ≥{st.min_move_games} games · "
                    f"max {st.max_ply} plies · eval baseline={st.eval_baseline} · result mode={st.wdl_mode} · "
                    f"stable band ±{st.band} · depth {a.depth} · pick low <{st.pick_low * 100:g}%")
    try:
        for spec, rng in specs:
            print(f"> {spec.label} ({rng}): crawling")
            name = spec.key if not a.start else f"{spec.key}__{'_'.join(a.start.split())}"
            meta = {"label": spec.label, "range": rng, "engine": engine.name,
                    "settings": settings_txt, "start": a.start or ""}
            # partial results are written every 500 analysed positions, so a long run is never all-or-nothing
            rows = crawl(spec, explorer, engine, st, start,
                         checkpoint=lambda rs: save(rs, a.out, name + "_partial", meta))
            save(rows, a.out, name, meta)
            print(f"  done: {len(rows)} moves -> {os.path.join(a.out, name)}.json/.csv")
    finally:
        engine.close()


def cmd_report(a):
    paths = [p for g in a.inputs for p in sorted(glob.glob(g))]
    finals = [p for p in paths if not p.endswith("_partial.json")]
    paths = finals or paths      # use checkpoint files only when no finished result exists
    if not paths:
        sys.exit("No input JSON files found.")
    print(report.build(paths, a.output, a.title, tree_ply=a.tree_ply or None))


def cmd_retag(a):
    paths = [p for g in a.inputs for p in sorted(glob.glob(g))]
    if not paths:
        sys.exit("No input JSON files found.")
    for p in paths:
        res = retag(p, a.pick_low, a.band)
        print(f"{p}: {res['changed']:,} of {res['rows']:,} tags changed")


def cmd_tags(_):
    for t in TAGS.values():
        print(f"{t.code}  {t.name:<32}  {t.axes}  — {t.desc}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="opening_tagger", description="Automatic 27-tag evaluation of chess opening moves")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("crawl", help="Crawl the opening tree with the explorer + Stockfish and tag every move")
    c.add_argument("--db", choices=["masters", "lichess", "both"], default="both")
    c.add_argument("--engine", default=os.environ.get("STOCKFISH", "stockfish"), help="path to the Stockfish 19 binary")
    c.add_argument("--depth", type=int, default=22)
    c.add_argument("--threads", type=int, default=4)
    c.add_argument("--hash", type=int, default=512)
    c.add_argument("--start", default="", help='starting line in SAN, e.g. "e4 c5 Nf3"')
    c.add_argument("--max-ply", type=int, default=10, help="half-moves (plies) to explore; 0 = unlimited")
    c.add_argument("--max-positions", type=int, default=5000, help="0 = unlimited")
    c.add_argument("--min-games", type=int, default=100)
    c.add_argument("--min-move-games", type=int, default=10)
    c.add_argument("--eval-baseline", choices=["weighted", "parent"], default="weighted",
                   help="weighted: vs. pick-rate-weighted average of played moves (default); parent: vs. eval before the move")
    c.add_argument("--wdl-mode", choices=["relative", "absolute"], default="relative",
                   help="relative: outcome that rose most vs. the parent (default); absolute: largest share")
    c.add_argument("--band", type=float, default=0.10)
    c.add_argument("--pick-low", type=float, default=0.15, help="pick rate below this is 'low' (default 0.15)")
    c.add_argument("--masters-since", type=int, default=1952)
    c.add_argument("--masters-until", type=int, default=2026)
    c.add_argument("--ratings", default="2000,2200,2500")
    c.add_argument("--since", default="2013-01")
    c.add_argument("--until", default="2026-12")
    c.add_argument("--speeds", default=None, help="e.g. blitz,rapid,classical (default: all)")
    c.add_argument("--out", default="out")
    c.add_argument("--cache", default="cache.sqlite")
    c.set_defaults(fn=cmd_crawl)

    r = sub.add_parser("report", help="Build the HTML report from JSON results (first two files feed the comparison table)")
    r.add_argument("inputs", nargs="+")
    r.add_argument("-o", "--output", default="out/report.html")
    r.add_argument("--title", default="Opening Tag Study")
    r.add_argument("--tree-ply", type=int, default=10,
                   help="show the variation tree this many plies deep (0 = all). Grid and comparison always use all moves.")
    r.set_defaults(fn=cmd_report)

    rt = sub.add_parser("retag", help="Recompute tags of saved results in place (no explorer or engine calls)")
    rt.add_argument("inputs", nargs="+", help="result JSON files (CSV next to each is rewritten too)")
    rt.add_argument("--pick-low", type=float, default=0.15)
    rt.add_argument("--band", type=float, default=0.10)
    rt.set_defaults(fn=cmd_retag)

    t = sub.add_parser("tags", help="List the 27 tags")
    t.set_defaults(fn=cmd_tags)

    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
