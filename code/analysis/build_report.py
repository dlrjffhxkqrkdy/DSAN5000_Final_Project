"""Build the HTML report from the regression metrics (replaces the 27-tag report).

python3 analysis/build_report.py                       # Masters defaults
python3 analysis/build_report.py --crawl out/X.csv --metrics analysis/out/X_move_metrics.csv \
    --models analysis/out --fig analysis/out/fig_X.png --meta out/X.json --out out/report_X.html --tree-ply 16

Flags shown on moves (evidence-based, no fixed buckets):
  Outscores engine / Underscores engine   |practical surplus| >= 2 pts and >= 2 standard errors
  Played beyond engine / Neglected        route-merged popularity surplus >= +1 / <= -1 (about 2.7x), n >= 100
  Transposes                              rejoin_8 >= 50%
"""
import argparse
import base64
import html
import json
import math

import pandas as pd

import sys as _sys, os as _os
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from config import CACHE, D, NAME, P  # noqa: E402
from i18n import CSS as I18N_CSS, JS as I18N_JS, SWITCH, T, TB, UNITS_CSS, elo, html_attrs, img_pair, units_block  # noqa: E402
from theme import CSS as THEME_CSS, SORT_JS, follow_txt, arrow_flag, flag_js, flag_legend, flags_html  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--crawl", default=str(P["crawl"]))
ap.add_argument("--meta", default=str(P["crawl_json"]))
ap.add_argument("--metrics", default=str(P["metrics"]))
ap.add_argument("--models", default="")
ap.add_argument("--fig", default=str(P["fig"]))
ap.add_argument("--out", default=str(P["report"]))
ap.add_argument("--title", default=D["title"])
ap.add_argument("--tree-ply", type=int, default=16)
a = ap.parse_args()

PS_MIN, Z_MIN, POP_MIN, REJOIN = 0.02, 2.0, 1.0, 0.5
POP_N = D["min_games"]                  # flag popularity only for moves with at least this many games
BIG = 10 * D["min_games"]               # "notable moves" tables: 1,000 games for Masters

crawl = pd.read_csv(a.crawl, keep_default_na=False,
                    usecols=["fen_before", "move_uci", "path_san", "move_san", "ply", "move_games", "pick_rate",
                             "white", "draws", "black", "transposes_to", "opening"])
met = pd.read_csv(a.metrics)
keep = ["fen_before", "move_uci", "adj_pick_rate", "eval_dev", "practical_surplus", "practical_se",
        "popularity_surplus_merged", "rejoin_8", "dest_multiplier", "global_pick_rate"]
df = crawl.merge(met[keep], on=["fen_before", "move_uci"], how="left")
meta = json.load(open(a.meta, encoding="utf-8"))["meta"]
A = json.load(open(P["model_a"]))
B = json.load(open(P["model_b"]))
root_games = int(df.loc[df["ply"] == df["ply"].min(), "move_games"].sum())


def flags(r):
    f = []
    ps, se = r.practical_surplus, r.practical_se
    af = arrow_flag(ps if pd.notna(ps) else None, se if pd.notna(se) else None, Z_MIN)
    if af:
        f.append(af)
    pm = r.popularity_surplus_merged
    if pd.notna(pm) and r.move_games >= POP_N and abs(pm) >= POP_MIN:
        f.append("pop" if pm > 0 else "neg")
    if pd.notna(r.rejoin_8) and r.rejoin_8 >= REJOIN:
        f.append("tr")
    return f


df["flags"] = [flags(r) for r in df.itertuples()]

# ---------- tree data (rendered lazily in the browser) ----------
t = df[df["ply"] < df["ply"].min() + a.tree_ply].copy()
paths = sorted(set(t["path_san"]), key=lambda p: (len(p.split()), p))
nid = {p: i for i, p in enumerate(paths)}


def child_id(r):
    target = r.transposes_to if r.transposes_to else (r.path_san + " " + r.move_san).strip()
    return nid.get(target, -1)


def num(x, nd):
    return None if pd.isna(x) else round(float(x), nd)


t = t.sort_values(["path_san", "move_games"], ascending=[True, False])
rows = [[nid[r.path_san], child_id(r), int(r.ply), r.move_san, int(r.move_games), num(r.pick_rate, 3),
         num(r.adj_pick_rate, 3), num(r.eval_dev, 2), num(r.practical_surplus, 3), num(r.practical_se, 3),
         num(r.popularity_surplus_merged, 2), num(r.rejoin_8, 2), int(r.white), int(r.draws), int(r.black),
         ",".join(r.flags), r.transposes_to, r.opening]
        for r in t.itertuples()]
tree_json = json.dumps(rows, ensure_ascii=False, separators=(",", ":"))

# ---------- notable-move tables ----------
big = df[(df["move_games"] >= BIG) & df["practical_surplus"].notna()].copy()


def line(r):
    p = r.path_san.split()
    s = []
    for i, mv in enumerate(p + [r.move_san]):
        s.append(f"{i // 2 + 1}.{mv}" if i % 2 == 0 else (mv if i else f"1...{mv}"))
    return " ".join(s)


def table(d, cols):
    head = "".join(f"<th>{c}</th>" for c, _ in cols)
    body = "".join("<tr>" + "".join(f"<td>{fn(r)}</td>" for _, fn in cols) + "</tr>" for r in d.itertuples())
    return f'<table class="t sortable"><tr>{head}</tr>{body}</table>'


pct = lambda x: "–" if pd.isna(x) else f"{x:.0%}"
pts = lambda x: "–" if pd.isna(x) else f"{x * 100:+.1f}"
base_cols = [(T("Line", "수순"), lambda r: f'<span class="ln">{html.escape(line(r))}</span>'),
             (T("Games", "판수"), lambda r: f"{r.move_games:,}"),
             (T("Pick", "채택률"), lambda r: pct(r.pick_rate)),
             (T("Merged pick", "합산 채택률"), lambda r: pct(r.adj_pick_rate)),
             (T("Eval vs alt.", "대안 대비 평가"), lambda r: f"{r.eval_dev:+.2f}"),
             (T("Practical (pts)", "실전 초과득점 (%p)"), lambda r: f"{pts(r.practical_surplus)} <small>±{r.practical_se * 100:.1f}</small>"),
             (T("Popularity", "인기 초과도"), lambda r: f"{r.popularity_surplus_merged:+.2f}"),
             (T("Signals", "신호"), lambda r: flags_html(r.flags, r.rejoin_8))]
sections = [
    (T("Outscore the engine", "엔진 예측 이상 득점"),
     T("Score more than the engine eval and the players' strength predict.", "엔진 평가와 선수 실력으로 예측한 것보다 더 득점한 수."),
     big[big["flags"].apply(lambda f: any(x.startswith("out") for x in f))].sort_values("practical_surplus", ascending=False).head(15)),
    (T("Underscore the engine", "엔진 예측 이하 득점"),
     T("Score less than the engine eval and the players' strength predict.", "엔진 평가와 선수 실력으로 예측한 것보다 덜 득점한 수."),
     big[big["flags"].apply(lambda f: any(x.startswith("under") for x in f))].sort_values("practical_surplus").head(15)),
    (T("Played beyond the engine", "엔진 평가보다 많이 두는 수"),
     T("Chosen far more often than their eval predicts (transpositions merged).", "평가로 예측한 것보다 훨씬 자주 선택되는 수 (전치 합산)."),
     big.sort_values("popularity_surplus_merged", ascending=False).head(15)),
    (T("Neglected by players", "덜 두어지는 수"),
     T("Eval at least as good as the alternatives, yet rarely chosen (transpositions merged).", "평가가 다른 후보 수 이상인데도 드물게 선택되는 수 (전치 합산)."),
     big[big.eval_dev >= 0].sort_values("popularity_surplus_merged").head(15)),
]
tr_ = big.sort_values("dest_multiplier", ascending=False).head(15)

# ---------- sharpness of positions (sharpness.py) ----------
sharp_html = ""
_pp = P["moves"].parent / f"{NAME}_positions.parquet"
if _pp.exists():
    SP = pd.read_parquet(_pp)
    SP = SP[(SP["games"] >= BIG) & (SP["n_cand"] >= 2)].copy()
    SJ = json.load(open(P["moves"].parent / f"{NAME}_sharpness.json"))
    _ep = P["moves"].parent / "engine_sharpness.parquet"
    if _ep.exists():
        SP = SP.merge(pd.read_parquet(_ep, columns=["fen_before", "gap", "near"]), on="fen_before", how="left")
    else:
        SP["gap"], SP["near"] = float("nan"), float("nan")

    def pline(r):
        p = r.path_san.split() if r.path_san else []
        if not p:
            return T("start", "시작 포지션")
        return " ".join(f"{i // 2 + 1}.{m}" if i % 2 == 0 else m for i, m in enumerate(p))

    pcols = [(T("Position after", "포지션 (수순)"), lambda r: f'<span class="ln">{html.escape(pline(r))}</span>'),
             (T("Games", "판수"), lambda r: f"{int(r.games):,}"),
             (T("Avg loss (cp)", "평균 손실 (cp)"), lambda r: f"{r.loss * 100:.1f}"),
             (T("Moves losing ≥ 0.5", "0.5폰 이상 손실"), lambda r: f"{r.err:.1%}"),
             (T("Decisive vs exp. (pts)", "예측 대비 결판 (%p)"), lambda r: "–" if pd.isna(r.decisive_x) else f"{r.decisive_x:+.1f}"),
             (T("Draws", "무승부"), lambda r: f"{1 - r.decisive:.0%}"),
             (T("Engine gap", "엔진 격차"), lambda r: "–" if pd.isna(r.gap) else f"{r.gap:.2f}" + (" ⚠" if r.near == 1 else "")),
             (T("Coverage", "포함률"), lambda r: f"{r.coverage:.0%}")]
    v = SJ["valid_loss"]
    sharp_html = (
        '<p class="sub">' + T(
            f"Positions with at least {BIG:,} games. <b>Avg loss</b>: how much eval (centipawns) the side to move gives away on average with the moves "
            "actually played (best eval − eval after the move, games-weighted, Stockfish 19 depth 18). <b>Decisive vs expected</b>: decisive games "
            "compared with positions of the same player strength, |eval| and depth. "
            f"Across all positions, one standard deviation more loss goes with {v['coef_per_sd']:+.2f} ± {v['se']:.2f} pts more decisive games. "
            "Coverage is the share of games whose move has an eval. <b>Engine gap</b>: best minus second-best move by Stockfish 19 (depth 18, MultiPV 4), pawns, "
            "for positions both databases share; ⚠ = only one move within 0.3 pawn of the best. The Opening groups tab ranks whole opening families by a sharpness index.",
            f"{BIG:,}판 이상 나온 포지션이에요. <b>평균 손실</b>은 실제로 둔 수들로 두는 쪽이 평균적으로 잃는 평가(센티폰)예요. "
            "최선 평가 − 둔 뒤 평가를 판수로 가중했고, Stockfish 19 깊이 18 기준이에요. "
            "<b>예측 대비 결판</b>은 선수 실력, |평가|, 깊이가 같은 포지션과 비교한 결판률이에요. "
            f"전체 포지션에서 평균 손실이 1표준편차 크면 결판률이 {v['coef_per_sd']:+.2f} ± {v['se']:.2f}%p 높아요. "
            "포함률은 평가가 있는 수로 둔 대국의 비율이에요. <b>엔진 격차</b>는 Stockfish 19(깊이 18, MultiPV 4)로 본 최선 수와 차선 수의 평가 차이(폰)로, "
            "두 DB 공통 포지션에만 있어요. ⚠는 최선에서 0.3폰 이내인 수가 하나뿐이라는 뜻이에요. 오프닝 계열 전체의 날카로움 지수는 오프닝 그룹 탭에 있어요.") + "</p>"
        + f'<h3>{T("Where the side to move errs most", "두는 쪽이 가장 많이 잃는 포지션")}</h3>'
        + table(SP.sort_values("loss", ascending=False).head(15), pcols)
        + f'<h3>{T("Most decisive vs expected", "예측보다 결판이 많은 포지션")}</h3>'
        + table(SP.dropna(subset=["decisive_x"]).sort_values("decisive_x", ascending=False).head(10), pcols)
        + f'<h3>{T("Most drawish vs expected", "예측보다 비김이 많은 포지션")}</h3>'
        + table(SP.dropna(subset=["decisive_x"]).sort_values("decisive_x").head(10), pcols))
tr_cols = [base_cols[0], base_cols[1], base_cols[2], base_cols[3],
           (T("DB-wide share", "DB 전체 기준 점유율"), lambda r: pct(r.global_pick_rate)),
           (T("Destination ×", "도착지 배수"), lambda r: f"{r.dest_multiplier:,.0f}"),
           (T("Merges within 8 plies", "8반수 안 합류"), lambda r: pct(r.rejoin_8))]
notable = "".join(f'<h3>{h}</h3><p class="sub">{d}</p>{table(x, base_cols)}' for h, d, x in sections)
notable += (f'<h3>{T("Biggest transpositions", "전치가 큰 수")}</h3><p class="sub">'
            + T("Moves whose destinations are reached far more often by other move orders, anywhere in the database.",
                "도착 포지션이 DB 전체에서 다른 수순으로 훨씬 더 많이 도달되는 수.") + "</p>" + table(tr_, tr_cols))

# ---------- key numbers ----------
a1, a1r = A["A1_games_weighted"], A["A1_with_rating"]
ph = A["A3_phase"]
b_raw, b_m, b_pos = B["B2_eval_rating_games"], B["B2m_eval_rating_games_route_merged"], B["B2_eval_rating_position"]
raw, rc, elo_ = a1["params"]["evc_w"] * 100, a1r["params"]["evc_w"] * 100, a1r["params"]["r100_w"] * 100
who = max(0.0, 1 - rc / raw) if raw else 0
last = [k for k in ph if ph[k]["moves"] >= 500][-1]
kpis = [
    (f"{raw:.1f}", T(f"expected-score pts per pawn (≈ {elo(raw):.0f} Elo)", f"1폰당 기대득점 %p (약 {elo(raw):.0f} Elo)"),
     T("A move 1 pawn better than the alternatives has this much higher expected score (games-weighted, within position).",
       "다른 후보 수보다 평가가 1폰 좋은 수의 기대득점이 이만큼 높아요 (판수 가중, 같은 포지션 안에서 비교).")),
    (f"{rc:.1f}", T("after adjustment for average rating", "평균 레이팅 보정"),
     T(f"Players 100 Elo stronger score {elo_:.1f} pts more; about {who:.0%} of the eval effect is who plays the move.",
       f"레이팅이 100 높은 선수들은 기대득점이 {elo_:.1f}%p 높아요. 평가 효과의 약 {who:.0%}는 누가 그 수를 두느냐에서 나와요.")),
    (f"{ph['ply 0-9']['slope'] * 100:.1f} → {ph[last]['slope'] * 100:.1f}",
     T(f"pts per pawn, ply 0–9 → {last.replace('ply ', '')}", f"1폰당 %p, 0–9반수 → {last.replace('ply ', '')}반수"),
     T("Eval differences turn into results more strongly later in the game.", "수순이 깊어질수록 평가 차이가 결과로 더 크게 이어져요.")),
    (follow_txt(b_m['odds_per_0.1_pawn']), T("engine-following", "엔진 추종도"),
     T(f"Of two moves 0.3 pawn apart in the same position, the better one is chosen this often (50% = eval ignored). Busy positions, transpositions merged; "
       f"each position counted once: {follow_txt(b_pos['odds_per_0.1_pawn'])}.",
       f"같은 포지션에서 평가가 0.3폰 차이 나는 두 수 중 좋은 쪽을 고르는 비율이에요 (50% = 평가 무시). 많이 둔 포지션 기준, 전치 합산이고, "
       f"포지션을 하나씩 똑같이 세면 {follow_txt(b_pos['odds_per_0.1_pawn'])}예요.")),
]
kpi_html = "".join(f'<div class="k"><b>{v}</b><span>{l}</span><p>{d}</p></div>' for v, l, d in kpis)
fig_html = img_pair(a.fig, "Eval vs. results", "평가와 결과")

CSS = I18N_CSS + UNITS_CSS + THEME_CSS + """
.tree{padding:8px 12px}.tree .row{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:5px 4px;border-bottom:1px solid #1f2430;border-radius:6px}
.tree .row:hover{background:#1e2330}.tree .kids{margin-left:20px;border-left:1px solid var(--line);padding-left:8px}
.tg{cursor:pointer;color:var(--acc);width:14px;display:inline-block;font-family:ui-monospace,monospace;user-select:none}.tg.no{color:#3a4050;cursor:default}
.mv{font-weight:800;font-family:ui-monospace,Menlo,monospace;min-width:72px;color:#fff}
.n{font:12px ui-monospace,Menlo,monospace;color:var(--mut);white-space:nowrap}.op{font-size:11.5px;color:var(--mut)}
"""

JS = r"""
const R = TREE, kids = {};
R.forEach((r, i) => (kids[r[0]] = kids[r[0]] || []).push(i));
const t2 = (en, ko) => `<span data-l="en">${en}</span><span data-l="ko">${ko}</span>`;
const pc = x => x == null ? '–' : (x*100).toFixed(0) + '%';
function mvno(ply, san){ const n = Math.floor(ply/2)+1; return ply%2 ? n+'...'+san : n+'.'+san; }
function cls(x){ return x == null ? '' : x > 0 ? 'pos' : x < 0 ? 'neg' : ''; }
function rowHtml(r){
  const [pid,cid,ply,san,n,pick,adj,ev,ps,se,pop,rj,w,d,b,fl,tp,op] = r, tot = Math.max(w+d+b,1);
  const chips = fl ? fl.split(',').map(f => flagChip(f, rj)).join('') : '';
  const merged = (adj != null && Math.abs(adj-pick) >= 0.005) ? ` → ${pc(adj)}` : '';
  return `<span class="mv">${mvno(ply,san)}</span>${chips}
    <span class="n">${t2('pick','채택')} ${pc(pick)}${merged} · ${n.toLocaleString()} ${t2('games','판')}</span>
    <span class="n ${cls(ev)}">${t2('eval','평가')} ${ev==null?'–':(ev>0?'+':'')+ev.toFixed(2)}</span>
    <span class="n ${cls(ps)}">${t2('practical','실전')} ${ps==null?'–':((ps>0?'+':'')+(ps*100).toFixed(1)+' ±'+(se*100).toFixed(1))}</span>
    <span class="n ${cls(pop)}">${t2('popularity','인기')} ${pop==null?'–':(pop>0?'+':'')+pop.toFixed(2)}</span>
    <span class="bar" title="W ${pc(w/tot)} · D ${pc(d/tot)} · B ${pc(b/tot)}"><i style="width:${w/tot*100}%;background:var(--w)"></i><i style="width:${d/tot*100}%;background:var(--d)"></i><i style="width:${b/tot*100}%;background:var(--b)"></i></span>
    ${tp ? `<span class="op">↪ ${t2('same position as','같은 포지션:')} ${tp}</span>` : ''}`;
}
function render(node, el){
  (kids[node] || []).forEach(i => {
    const r = R[i], div = document.createElement('div'), has = r[1] >= 0 && kids[r[1]];
    div.innerHTML = `<div class="row"><span class="tg ${has?'':'no'}">${has?'▸':'·'}</span>${rowHtml(r)}</div>`;
    if (has){
      const tg = div.querySelector('.tg'); let box = null;
      tg.onclick = () => { if (box){ box.remove(); box = null; tg.textContent='▸'; return; }
        box = document.createElement('div'); box.className='kids'; div.appendChild(box); render(r[1], box); tg.textContent='▾'; };
    }
    el.appendChild(div);
  });
}
const treeEl = document.getElementById('tree'); render(0, treeEl);
document.getElementById('q').addEventListener('keydown', e => {
  if (e.key !== 'Enter') return;
  const toks = e.target.value.replace(/\d+\.+/g,' ').trim().split(/\s+/).filter(Boolean);
  treeEl.innerHTML=''; let node = 0, el = treeEl;
  render(0, el);
  for (const t of toks){
    const rowsHere = [...el.children]; const i = (kids[node]||[]).findIndex(k => R[k][3] === t);
    if (i < 0) break; const tg = rowsHere[i].querySelector('.tg'); if (tg.classList.contains('no')) break;
    tg.click(); el = rowsHere[i].querySelector('.kids'); node = R[kids[node][i]][1];
    rowsHere[i].scrollIntoView({block:'center'});
  }
});
"""

chip = lambda c, en, ko: f'<span class="chip {c}">{T(en, ko)}</span>'
legend = f"""<dl class="legend">
<dt>{T("Pick → merged pick", "채택률 → 합산 채택률")}</dt><dd>{T(
"Share of games in the position that played the move; after the arrow, the route-merged share (move orders that transpose within 8 plies from this position share their destination's popularity). Shown only when they differ.",
"그 포지션의 대국 중 이 수를 둔 비율이에요. 화살표 뒤는 전치를 합친 채택률로, 이 포지션에서 8반수 안에 같은 포지션으로 합류하는 수순들은 도착지의 인기를 나눠 가져요. 두 값이 다를 때만 표시해요.")}</dd>
<dt>{T("Eval", "평가")}</dt><dd>{T(
"Stockfish 19 (depth 18) eval of the move minus the pick-weighted average of the alternatives, in pawns, from the mover's side.",
"Stockfish 19(깊이 18)로 본 이 수의 평가에서 다른 후보 수들의 채택률 가중 평균을 뺀 값이에요. 폰 단위, 두는 쪽 기준이에요.")}</dd>
<dt>{T("Practical", "실전 초과득점")}</dt><dd>{T(
"Expected-score points above or below what the eval and the strength of the players who chose the move predict, shrunk toward 0 for small samples, ± its standard error.",
"엔진 평가와 그 수를 고른 선수들의 실력으로 예측한 것보다 실제 기대득점이 몇 %p 높거나 낮은지예요. 표본이 작으면 0 쪽으로 보정하고, ± 뒤는 표준오차예요.")}</dd>
<dt>{T("Popularity", "인기 초과도")}</dt><dd>{T(
"log(actual route-merged share ÷ share predicted from eval and player strength). +1 ≈ chosen 2.7× more than predicted.",
"log(실제 합산 채택률 ÷ 평가와 선수 실력으로 예측한 채택률). +1이면 예측보다 약 2.7배 더 많이 선택된다는 뜻이에요.")}</dd>
<dt>{T("Signals", "신호")}</dt><dd>{flag_legend(POP_N)}</dd>
<dt>{T("Bar", "막대")}</dt><dd>{T("White win · draw · Black win.", "백 승 · 무승부 · 흑 승.")}</dd></dl>"""

title_en, title_ko = a.title, D.get("title_ko", a.title)
doc = f"""<!DOCTYPE html><html {html_attrs(title_en, title_ko)}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title_en)}</title><style>{CSS}</style></head><body><script>{I18N_JS}</script>{SWITCH}
<header><h1>{T(html.escape(title_en), html.escape(title_ko))}</h1>
<div class="sub">{T("Opening moves measured by pick rate, engine eval and practical results, compared with regression models instead of fixed tags.",
"오프닝의 각 수를 채택률, 엔진 평가, 실전 결과로 측정하고, 고정된 태그 대신 회귀 모형으로 비교했어요.")}</div>
<span class="src">{T(html.escape(D["label"]), html.escape(D.get("label_ko", D["label"])))} · {html.escape(meta['range'])} · {root_games:,} {T("games", "판")}</span><span class="src">{html.escape(meta['engine'])} · {T("depth 18", "깊이 18")}</span>
<span class="src">{T(f"positions ≥ {D['min_games']:,} games · moves ≥ {D['min_move_games']:,} games", f"포지션 {D['min_games']:,}판 이상 · 수 {D['min_move_games']:,}판 이상")}</span></header>
<main>
<h2>{T("Key findings", "핵심 결과")}</h2><div class="kpis">{kpi_html}</div>
<div class="card">{fig_html}</div>
<h2>{T("How to read the numbers", "숫자 읽는 법")}</h2><div class="card">{units_block()}{legend}</div>
<h2>{T("Notable moves", "눈에 띄는 수")}</h2><p class="sub">{T(f"Moves with at least {BIG:,} games.", f"{BIG:,}판 이상 둔 수.")}</p><div class="card">{notable}</div>
{f'<h2>{T("Sharpness", "날카로움")}</h2><div class="card">{sharp_html}</div>' if sharp_html else ""}
<h2>{T("Variation tree", "변형 트리")}</h2><p class="sub">{T(
f"First {a.tree_ply} plies; click ▸ to expand. Type a line (e.g. <code>e4 c5 Nf3 d6</code>) and press Enter to jump. The CSV in analysis/out has every move.",
f"{a.tree_ply}반수까지 보여 줘요. ▸를 누르면 펼쳐지고, 수순(예: <code>e4 c5 Nf3 d6</code>)을 입력하고 엔터를 누르면 그 위치로 이동해요. 모든 수는 analysis/out의 CSV에 있어요.")}</p>
<input id="q" placeholder="e4 e6 d4 d5 Nd2" data-ph-en="e4 e6 d4 d5 Nd2" data-ph-ko="예: e4 e6 d4 d5 Nd2"><div class="card tree" id="tree"></div>
</main><script>const TREE={tree_json};{flag_js()}{JS}{SORT_JS}</script></body></html>"""
open(a.out, "w", encoding="utf-8").write(doc)
print(f"{a.out}: {len(doc)/1e6:.1f} MB, tree rows {len(rows):,}")
