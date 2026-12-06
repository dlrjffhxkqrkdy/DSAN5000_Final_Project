"""HTML report modelled on the ssgssg2.com opening-study screen.

- Variation tree: numbered chapters (1., 2.) with "└" sublines
- A short annotation (tag name) next to every move
- Source labels: Masters DB / Lichess DB / engine
- 27-cell tag distribution grid and a Masters-vs-Lichess tag difference table
"""
from __future__ import annotations

import html
import json
from collections import Counter, defaultdict

from .tags import EVAL_LABEL, PICK_LABEL, RESULT_LABEL, TAGS

CSS = """
:root{--bg:#f7f6f3;--card:#fff;--ink:#22211f;--mut:#77736b;--line:#e4e1da;--acc:#b5821c;
--w:#e9e6df;--d:#9b978e;--b:#3a3936;--up:#2f7d4f;--dn:#b23a32;--eq:#6b6760}
*{box-sizing:border-box}body{margin:0;font:14px/1.55 -apple-system,"Segoe UI",Inter,sans-serif;
background:var(--bg);color:var(--ink)}
header{padding:20px 28px;border-bottom:1px solid var(--line);background:var(--card)}
h1{font-size:20px;margin:0 0 4px}h2{font-size:16px;margin:28px 0 10px}
.sub{color:var(--mut);font-size:12.5px}main{max-width:1150px;margin:0 auto;padding:8px 28px 60px}
.src{display:inline-block;font-size:11px;padding:1px 7px;border-radius:9px;border:1px solid var(--line);
margin-right:4px;color:var(--mut);background:#faf9f6}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 18px;margin:10px 0}
.tree details{margin-left:18px}.tree>details{margin-left:0}
.tree summary{list-style:none;cursor:pointer;padding:3px 0;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.tree summary::-webkit-details-marker{display:none}
.leaf{margin-left:18px;padding:3px 0;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.br{color:var(--mut);font-family:ui-monospace,monospace}.fold{color:var(--acc)}
.mv{font-weight:650;font-family:ui-monospace,Menlo,monospace;min-width:74px}
.ann{font-size:12.5px;padding:1px 8px;border-radius:6px;background:#f4ecd9;color:#6d4c0c;white-space:nowrap}
.code{font:11px ui-monospace,monospace;color:var(--mut)}
.num{font:12px ui-monospace,monospace;color:var(--mut);white-space:nowrap}
.up{color:var(--up)}.dn{color:var(--dn)}.eq{color:var(--eq)}
.bar{display:inline-flex;width:120px;height:9px;border-radius:3px;overflow:hidden;border:1px solid var(--line)}
.bar i{display:block;height:100%}.tp{font-size:11.5px;color:var(--mut)}
table{border-collapse:collapse;width:100%;font-size:12.5px}th,td{border-bottom:1px solid var(--line);
padding:5px 6px;text-align:left;vertical-align:top}th{color:var(--mut);font-weight:600}
.grid td{text-align:center}.grid .n{font-weight:650}.grid small{display:block;color:var(--mut);font-size:10.5px}
.legend td:first-child{font-family:ui-monospace,monospace;color:var(--mut)}
.tabs{display:flex;gap:6px;margin:16px 0 0}.tabs a{padding:5px 12px;border:1px solid var(--line);border-radius:7px;
text-decoration:none;color:var(--ink);background:var(--card)}
"""

_LIFT = {"W": ("lift_mine", "mover win"), "R": ("lift_draw", "draw"), "L": ("lift_theirs", "opponent win")}


def _mvno(ply: int, san: str) -> str:
    n = ply // 2 + 1
    return f"{n}.{san}" if ply % 2 == 0 else f"{n}...{san}"


def _bar(r) -> str:
    w, d, b = r["white"], r["draws"], r["black"]
    n = max(w + d + b, 1)
    key, name = _LIFT[r["result_b"]]
    lift = r.get(key)
    lift_txt = f' · {name} {lift*100:+.1f} pts vs parent' if lift is not None else ""
    return (f'<span class="bar" title="White {w/n:.0%} · Draw {d/n:.0%} · Black {b/n:.0%}">'
            f'<i style="width:{w/n*100:.1f}%;background:var(--w)"></i>'
            f'<i style="width:{d/n*100:.1f}%;background:var(--d)"></i>'
            f'<i style="width:{b/n*100:.1f}%;background:var(--b)"></i></span>'
            f'<span class="num">W {w/n:.0%} · D {d/n:.0%} · B {b/n:.0%}{lift_txt}</span>')


def _line(r) -> str:
    cls = {"U": "up", "S": "eq", "D": "dn"}[r["eval_b"]]
    tp = f'<span class="tp">↪ transposes to: {html.escape(r["transposes_to"])}</span>' if r["transposes_to"] else ""
    tag = TAGS[r["tag"]]
    return (f'<span class="mv">{html.escape(_mvno(r["ply"], r["move_san"]))}</span>'
            f'<span class="ann" title="{html.escape(tag.axes)} — {html.escape(tag.desc)}">{html.escape(tag.name)}</span>'
            f'<span class="code">{r["tag"]}</span>'
            f'<span class="num">pick {r["pick_rate"]:.0%} ({r["move_games"]:,} games)</span>'
            f'<span class="num {cls}">eval {r["eval_before"]:+.2f}→{r["eval_after"]:+.2f} '
            f'(Δ{r["eval_delta"]:+.2f} vs ref {r["eval_baseline"]:+.2f})</span>{_bar(r)}{tp}')


def _tree(rows) -> str:
    kids = defaultdict(list)
    for r in rows:
        kids[r["path_san"]].append(r)
    for v in kids.values():
        v.sort(key=lambda r: -r["move_games"])

    def rec(path: str, depth: int) -> str:
        out = []
        for i, r in enumerate(kids.get(path, []), 1):
            here = (path + " " + r["move_san"]).strip()
            prefix = f"{i}." if depth == 0 else "└"
            body = rec(here, depth + 1) if here in kids and not r["transposes_to"] else ""
            if body:
                out.append(f'<details{" open" if depth < 1 else ""}><summary><span class="br">{prefix}</span>'
                           f'<span class="fold">▸</span>{_line(r)}</summary>{body}</details>')
            else:
                out.append(f'<div class="leaf"><span class="br">{prefix}</span>{_line(r)}</div>')
        return "".join(out)

    roots = sorted({r["path_san"] for r in rows}, key=lambda p: len(p.split()))
    start = roots[0] if roots else ""
    depth = max((r["ply"] for r in rows), default=0) - min((r["ply"] for r in rows), default=0) + 1
    head = (f'<div class="sub">Starting line: {html.escape(start) or "initial position"} · '
            f'tree shows {depth} plies; the CSV has every move</div>')
    return head + f'<div class="tree">{rec(start, 0)}</div>'


def _shallow(rows, tree_ply):
    """Keep the tree readable: only moves within `tree_ply` plies of the starting line."""
    if not tree_ply or not rows:
        return rows
    start = min(r["ply"] for r in rows)
    return [r for r in rows if r["ply"] < start + tree_ply]


def _grid(rows) -> str:
    c = Counter(r["tag"] for r in rows)
    total = max(len(rows), 1)
    head = "".join(f"<th>{EVAL_LABEL[e]}<br><small>{RESULT_LABEL[x]}</small></th>"
                   for e in "USD" for x in "WRL")
    body = ""
    for p in "HML":
        cells = ""
        for e in "USD":
            for x in "WRL":
                code = p + e + x
                n = c.get(code, 0)
                alpha = min(n / total * 4, 1)
                cells += (f'<td style="background:rgba(181,130,28,{alpha*.55:.3f})" '
                          f'title="{html.escape(TAGS[code].desc)}">'
                          f'<span class="n">{n}</span><small>{TAGS[code].name}</small></td>')
        body += f"<tr><th>{PICK_LABEL[p]}</th>{cells}</tr>"
    return f'<table class="grid"><tr><th></th>{head}</tr>{body}</table>'


def _compare(a_rows, b_rows, a_label, b_label) -> str:
    bi = {(r["fen_before"], r["move_uci"]): r for r in b_rows}
    diffs = []
    for r in a_rows:
        o = bi.get((r["fen_before"], r["move_uci"]))
        if o and o["tag"] != r["tag"]:
            diffs.append((r, o))
    diffs.sort(key=lambda t: -(t[0]["move_games"] + t[1]["move_games"]))

    def cell(x):
        return (f'{TAGS[x["tag"]].name} <span class="code">{x["tag"]}</span><br>'
                f'<span class="num">pick {x["pick_rate"]:.0%} · Δ{x["eval_delta"]:+.2f} · draw {x["draw"]:.0%}</span>')

    trs = "".join(f'<tr><td>{html.escape(r["path_san"])} <b>{html.escape(_mvno(r["ply"], r["move_san"]))}</b></td>'
                  f'<td>{cell(r)}</td><td>{cell(o)}</td></tr>' for r, o in diffs[:300])
    same = sum(1 for r in a_rows if (r["fen_before"], r["move_uci"]) in bi)
    return (f'<p class="sub">{len(diffs):,} of {same:,} shared moves are tagged differently '
            f'(sorted by game count, top 300 shown)</p>'
            f'<table><tr><th>Line</th><th>{html.escape(a_label)}</th><th>{html.escape(b_label)}</th></tr>{trs}</table>')


def _legend() -> str:
    trs = "".join(f"<tr><td>{t.code}</td><td><b>{t.name}</b></td><td>{t.axes}</td><td>{t.desc}</td></tr>"
                  for t in TAGS.values())
    return f'<table class="legend"><tr><th>Code</th><th>Annotation</th><th>Axes</th><th>Meaning</th></tr>{trs}</table>'


def build(json_paths: list[str], out_path: str, title: str = "Opening Tag Study", tree_ply: int | None = 10):
    sets = []
    for p in json_paths:
        with open(p, encoding="utf-8") as f:
            sets.append(json.load(f))
    tabs = "".join(f'<a href="#db{i}">{html.escape(s["meta"]["label"])}</a>' for i, s in enumerate(sets))
    if len(sets) >= 2:
        tabs += '<a href="#cmp">Masters vs Lichess</a>'
    tabs += '<a href="#legend">27 tags</a>'

    sections = ""
    for i, s in enumerate(sets):
        m = s["meta"]
        srcs = f'<span class="src">{html.escape(m["label"])}</span><span class="src">{html.escape(m["engine"])}</span>'
        sections += (f'<section id="db{i}"><h2>{html.escape(m["label"])} · {html.escape(m["range"])}</h2>{srcs}'
                     f'<div class="sub">{html.escape(m["settings"])}</div>'
                     f'<div class="card"><b>Tag distribution</b> ({len(s["rows"]):,} moves){_grid(s["rows"])}</div>'
                     f'<div class="card">{_tree(_shallow(s["rows"], tree_ply))}</div></section>')
    if len(sets) >= 2:
        a, b = sets[0], sets[1]
        sections += (f'<section id="cmp"><h2>Masters vs Lichess: same move, different verdict</h2>'
                     f'<div class="card">{_compare(a["rows"], b["rows"], a["meta"]["label"], b["meta"]["label"])}'
                     f'</div></section>')
    sections += f'<section id="legend"><h2>The 27 tags</h2><div class="card">{_legend()}</div></section>'

    doc = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
           f'content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title><style>{CSS}</style>'
           f'</head><body><header><h1>{html.escape(title)}</h1><div class="sub">27 tags combining pick rate, '
           f'engine eval change and practical results, all from the mover\'s point of view. '
           f'Hover over an annotation to see its meaning.</div>'
           f'<div class="tabs">{tabs}</div></header><main>{sections}</main></body></html>')
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(doc)
    return out_path
