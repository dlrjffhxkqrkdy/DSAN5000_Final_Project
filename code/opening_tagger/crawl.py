"""Position-tree crawl + per-move tagging.

Rules
- A position's next moves are analysed only if the position itself has at least `min_games` games (default 100).
- If an analysed move has at least `min_games` games, its resulting position is queued (BFS, up to `max_ply`).
- Transpositions (same position via a different move order) are analysed once; later paths get a
  `transposes_to` pointer to the first path that reached the position.

Defaults
- eval_baseline="weighted": the eval change is measured against the pick-rate-weighted average eval
  of all candidate moves actually played (mover POV). "parent" compares against the eval before the move,
  which by construction is almost never exceeded.
- wdl_mode="relative": the result axis is the outcome whose share rose the most relative to the parent
  position (mover POV). "absolute" takes the outcome with the largest raw share, which is dominated by
  White's first-move advantage and by the overall draw rate of each database.
"""
from __future__ import annotations

import csv
import json
import os
from collections import deque
from dataclasses import asdict, dataclass

import chess

from .sources import DbSpec, Engine, Explorer, fen_key
from .tags import EVAL_BAND, PICK_LOW, TAGS, eval_bucket, pick_bucket, result_bucket


@dataclass
class Settings:
    min_games: int = 100           # minimum games in the position before the move
    min_move_games: int = 10       # minimum games for an individual move (0 = keep all)
    max_ply: int = 10              # how many half-moves deep to go
    max_positions: int = 5000      # safety cap
    eval_baseline: str = "weighted"  # "weighted" | "parent"
    wdl_mode: str = "relative"       # "relative" | "absolute"
    band: float = EVAL_BAND
    pick_low: float = PICK_LOW


@dataclass
class Row:
    db: str
    db_label: str
    ply: int
    path_san: str
    move_san: str
    move_uci: str
    side: str                 # "White" | "Black"
    opening: str
    fen_before: str
    parent_games: int
    move_games: int
    pick_rate: float
    eval_before: float        # White POV, pawns
    eval_after: float         # White POV, pawns
    eval_baseline: float      # mover POV reference value
    eval_delta: float         # mover POV change vs. the reference
    white: int
    draws: int
    black: int
    mine: float               # mover win share
    draw: float
    theirs: float             # opponent win share
    lift_mine: float          # share change vs. parent position
    lift_draw: float
    lift_theirs: float
    pick_b: str
    eval_b: str
    result_b: str
    tag: str
    tag_name: str
    transposes_to: str = ""
    engine: str = ""


def _shares(w: int, d: int, b: int, white_to_move: bool):
    n = max(w + d + b, 1)
    mine, theirs = (w / n, b / n) if white_to_move else (b / n, w / n)
    return mine, d / n, theirs


def crawl(spec: DbSpec, explorer: Explorer, engine: Engine, settings: Settings,
          start: chess.Board | None = None, log=print, checkpoint=None, every: int = 500) -> list[Row]:
    root = start.copy() if start else chess.Board()
    rows: list[Row] = []
    seen: dict[str, str] = {}             # fen_key -> first path that reached it
    q = deque([(root, [])])
    analysed = 0

    while q and analysed < settings.max_positions:
        board, path = q.popleft()
        key = fen_key(board)
        if key in seen:
            continue
        seen[key] = " ".join(path)
        ply = len(board.move_stack)

        data = explorer.fetch(spec, board)
        total = data.get("white", 0) + data.get("draws", 0) + data.get("black", 0)
        if total < settings.min_games:
            continue
        analysed += 1
        wtm = board.turn == chess.WHITE
        side = "White" if wtm else "Black"
        opening = (data.get("opening") or {}).get("name", "")
        pm, pd, pt = _shares(data["white"], data["draws"], data["black"], wtm)

        before = engine.eval_white(board)
        cands = []
        for mv in data.get("moves", []):
            n = mv["white"] + mv["draws"] + mv["black"]
            if n < max(settings.min_move_games, 1):
                continue
            child = board.copy(stack=True)
            child.push_uci(mv["uci"])
            cands.append((mv, n, child, engine.eval_white(child)))

        sign = 1 if wtm else -1
        if settings.eval_baseline == "weighted" and cands:
            tot = sum(n for _, n, _, _ in cands)
            baseline = sum(sign * a * n for _, n, _, a in cands) / tot
        else:
            baseline = sign * before

        for mv, n, child, after in cands:
            rate = n / total
            delta = sign * after - baseline
            m, d, t = _shares(mv["white"], mv["draws"], mv["black"], wtm)
            lm, ld, lt = m - pm, d - pd, t - pt
            rb = result_bucket(lm, ld, lt) if settings.wdl_mode == "relative" else result_bucket(m, d, t)
            tag = TAGS[pick_bucket(rate, low=settings.pick_low) + eval_bucket(delta, settings.band) + rb]
            rows.append(Row(
                db=spec.key, db_label=spec.label, ply=ply, path_san=" ".join(path),
                move_san=mv["san"], move_uci=mv["uci"], side=side,
                opening=(mv.get("opening") or {}).get("name", "") or opening,
                fen_before=key, parent_games=total, move_games=n, pick_rate=round(rate, 6),
                eval_before=round(before, 2), eval_after=round(after, 2),
                eval_baseline=round(baseline, 2), eval_delta=round(delta, 2),
                white=mv["white"], draws=mv["draws"], black=mv["black"],
                mine=round(m, 4), draw=round(d, 4), theirs=round(t, 4),
                lift_mine=round(lm, 4), lift_draw=round(ld, 4), lift_theirs=round(lt, 4),
                pick_b=tag.code[0], eval_b=tag.code[1], result_b=tag.code[2],
                tag=tag.code, tag_name=tag.name, engine=engine.name,
            ))
            if n >= settings.min_games and len(child.move_stack) < settings.max_ply + len(root.move_stack) \
                    and fen_key(child) not in seen:
                q.append((child, path + [mv["san"]]))

        if checkpoint and analysed % every == 0:
            checkpoint(rows)
        if analysed % 25 == 0:
            log(f"  [{spec.label}] positions {analysed}, moves {len(rows)}, queued {len(q)}, "
                f"API requests {explorer.requests}, 429s {getattr(explorer, 'rate_limited', 0)}, "
                f"interval {getattr(explorer, 'min_interval', 0):.1f}s")

    # Mark transpositions (only fully known once the BFS is done)
    for r in rows:
        b = chess.Board(r.fen_before + " 0 1")
        b.push_uci(r.move_uci)
        canon = seen.get(fen_key(b))
        here = (r.path_san + " " + r.move_san).strip()
        r.transposes_to = canon if canon is not None and canon != here else ""
    return rows


def save(rows: list[Row], out_dir: str, name: str, meta: dict):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, f"{name}.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "rows": [asdict(r) for r in rows]}, f, ensure_ascii=False, indent=1)
    if rows:
        with open(os.path.join(out_dir, f"{name}.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(asdict(rows[0]).keys()))
            w.writeheader()
            for r in rows:
                w.writerow(asdict(r))


def retag(path: str, pick_low: float = PICK_LOW, band: float = EVAL_BAND) -> dict:
    """Recompute tags of a saved result file in place, without touching the explorer or the engine.
    Pick and eval buckets are recomputed from the stored numbers; the result bucket is kept as stored."""
    import re
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    changed = 0
    for r in data["rows"]:
        code = pick_bucket(r["pick_rate"], low=pick_low) + eval_bucket(r["eval_delta"], band) + r["result_b"]
        if code != r["tag"]:
            changed += 1
        r["pick_b"], r["eval_b"], r["tag"], r["tag_name"] = code[0], code[1], code, TAGS[code].name
    s = data["meta"].get("settings", "")
    s = re.sub(r" · pick low <[0-9.]+%", "", s)
    s = re.sub(r"stable band ±[0-9.]+", f"stable band ±{band}", s)
    data["meta"]["settings"] = s + f" · pick low <{pick_low * 100:g}%"
    rows = [Row(**r) for r in data["rows"]]
    out_dir, name = os.path.dirname(path) or ".", os.path.basename(path)[:-5]
    save(rows, out_dir, name, data["meta"])
    return {"rows": len(rows), "changed": changed}
