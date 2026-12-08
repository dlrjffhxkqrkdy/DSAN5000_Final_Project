"""Masters vs a Lichess dataset -> out/compare_moves_<x>.csv, out/fig_compare_<x>.png, ../out/report_compare_<x>.html
Run after ./run_all.sh masters and ./run_all.sh <x>.   COMPARE=lichess (default) or COMPARE=lichess_nb."""
import base64
import html
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import DATASETS, OUT, ROOT  # noqa: E402
from i18n import CSS as I18N_CSS, JS as I18N_JS, SWITCH, T, UNITS_CSS, elo, figure, html_attrs, tr, units_block  # noqa: E402
from theme import CSS as THEME_CSS, SORT_JS, follow_txt  # noqa: E402

OTHER = os.environ.get("COMPARE", "lichess")        # lichess (all speeds) or lichess_nb (no bullet)
NAMES = ["masters", OTHER]
LAB = {n: DATASETS[n]["label"] for n in NAMES}
LABK = {n: DATASETS[n].get("label_ko", DATASETS[n]["label"]) for n in NAMES}
LT = {n: T(LAB[n], LABK[n]) for n in NAMES}
COL = {"masters": "#4f8ff7", OTHER: "#f08a4b"}
A = {n: json.load(open(OUT / f"{n}_model_a.json")) for n in NAMES}
B = {n: json.load(open(OUT / f"{n}_model_b.json")) for n in NAMES}
M = {n: pd.read_csv(OUT / f"{n}_move_metrics.csv") for n in NAMES}
TRN = {n: pd.read_csv(OUT / f"{n}_transpositions.csv") for n in NAMES}
RAW = {n: pd.read_parquet(OUT / f"{n}_moves.parquet") for n in NAMES}

# ---------------- headline numbers ----------------
def tree_shape(n):
    d = RAW[n].drop_duplicates("fen_before")
    return d.groupby("ply").size()

shape = {n: tree_shape(n) for n in NAMES}
games = {n: int(RAW[n].loc[RAW[n]["ply"] == 0, "n"].sum()) for n in NAMES}
draws = {n: float(np.average(RAW[n].loc[RAW[n]["ply"] == 0, "draw"], weights=RAW[n].loc[RAW[n]["ply"] == 0, "n"])) for n in NAMES}


def tr_share(n):
    t = TRN[n]
    return float((t["rejoin_8"] * t["n"]).sum() / t["n"].sum())


rows = [
    (T("Games in database", "DB 전체 판수"), lambda n: f"{games[n]:,}"),
    (T("Draw rate", "무승부율"), lambda n: f"{draws[n]:.0%}"),
    (T("Positions analysed", "분석한 포지션"), lambda n: f"{RAW[n]['fen_before'].nunique():,}"),
    (T("Widest ply (positions)", "가장 넓은 반수 (포지션 수)"), lambda n: T(f"ply {shape[n].idxmax()}", f"{shape[n].idxmax()}반수") + f" ({shape[n].max():,})"),
    (T("Deepest ply reached", "가장 깊은 반수"), lambda n: f"{shape[n].index.max()}"),
    (T("Expected-score pts per pawn (within position)", "1폰당 기대득점 %p (같은 포지션 안 비교)"), lambda n: f"{A[n]['A1_games_weighted']['params']['evc_w'] * 100:.1f}"),
    (T("… adjusted for average rating", "… 평균 레이팅 보정"), lambda n: f"{A[n]['A1_with_rating']['params']['evc_w'] * 100:.1f}"),
    (T("Expected-score pts per +100 Elo of choosers", "선택한 선수 레이팅 +100당 기대득점 %p"), lambda n: f"{A[n]['A1_with_rating']['params']['r100_w'] * 100:.1f}"),
    (T("Expected score at eval +1.0", "평가 +1.0일 때 기대득점"), lambda n: f"{A[n]['A4_curve']['1.0']:.0%}"),
    (T("Engine-following, 0.3-pawn gap (busy positions)", "엔진 추종도, 0.3폰 차 (많이 둔 포지션)"), lambda n: follow_txt(B[n]['B2m_eval_rating_games_route_merged']['odds_per_0.1_pawn'])),
    (T("Engine-following, 0.3-pawn gap (each position once)", "엔진 추종도, 0.3폰 차 (포지션 하나씩)"), lambda n: follow_txt(B[n]['B2m_eval_rating_position_route_merged']['odds_per_0.1_pawn'])),
    (T("Games merging into another move order within 8 plies", "8반수 안에 다른 수순으로 합류하는 대국"), lambda n: f"{tr_share(n):.0%}"),
]
# same positions only (from matched.py), if available
_mf = OUT / f"matched_{OTHER}.json"
if _mf.exists():
    MT = json.load(open(_mf))
    rows += [
        (T(f"Same {MT['shared_positions']:,} positions: expected-score pts per pawn", f"공통 포지션 {MT['shared_positions']:,}개: 1폰당 기대득점 %p"), lambda n: "{0} ±{1}".format(*MT[f"{n}_shared"]["A1_games"]["evc"])),
        (T("… per move (unweighted)", "… 수마다 같은 가중"), lambda n: "{0} ±{1}".format(*MT[f"{n}_shared"]["A1_per_move"]["evc"])),
        (T("… adjusted for average rating", "… 평균 레이팅 보정"), lambda n: "{0} ±{1}".format(*MT[f"{n}_shared"]["A1_rating_ctrl"]["evc"])),
        (T("… engine-following (busy / each position)", "… 엔진 추종도 (많이 둔 포지션 / 포지션 하나씩)"), lambda n: f"{follow_txt(MT[f'{n}_shared']['choice_odds_busy'])} / {follow_txt(MT[f'{n}_shared']['choice_odds_per_position'])}"),
    ]
for n in NAMES:
    print(LAB[n], [r[1](n) for r in rows])

# ---------------- same move, both databases ----------------
j = M["masters"].merge(M[OTHER], on=["fen_before", "move_uci"], suffixes=("_m", "_l"))
j.to_csv(OUT / f"compare_moves_{OTHER}.csv", index=False)
corr_pick = j[["pick_rate_m", "pick_rate_l"]].corr().iloc[0, 1]
corr_ps = j[["practical_surplus_m", "practical_surplus_l"]].corr().iloc[0, 1]
print(f"shared moves {len(j):,}; pick-rate corr {corr_pick:.2f}; practical-surplus corr {corr_ps:.2f}")


def line(r):
    p = (r.path_san_m if isinstance(r.path_san_m, str) else "").split() + [r.move_san_m]
    return " ".join((f"{i // 2 + 1}.{x}" if i % 2 == 0 else x) for i, x in enumerate(p))


j["dpick"] = np.log(j["pick_rate_l"].clip(lower=1e-3) / j["pick_rate_m"].clip(lower=1e-3))
pop = j[(j["n_m"] >= 500) & (j["n_l"] >= 10 * DATASETS[OTHER]["min_games"]) & (j["ply_m"] <= 12)]
more_l = pop.sort_values("dpick", ascending=False).head(15)
more_m = pop.sort_values("dpick").head(15)
both = j[(j["n_m"] >= 500) & (j["practical_surplus_m"] >= .02) & (j["practical_surplus_l"] >= .02)] \
    .sort_values("practical_surplus_l", ascending=False).head(12)
split = j[(j["n_m"] >= 500)].assign(gap=lambda d: d["practical_surplus_l"] - d["practical_surplus_m"])
l_only = split[(split.practical_surplus_l >= .02) & (split.practical_surplus_m <= 0)].sort_values("gap", ascending=False).head(12)
m_only = split[(split.practical_surplus_m >= .02) & (split.practical_surplus_l <= 0)].sort_values("gap").head(12)

# ---------------- figure ----------------
INK, GRID = "#e7e9ef", "#2a2f3a"


def draw(lang):
    L = {n: tr(lang, LAB[n], LABK[n]) for n in NAMES}
    fig, ax = plt.subplots(1, 4, figsize=(19, 4.4))
    for n in NAMES:
        b = pd.read_csv(OUT / f"{n}_A2_bins.csv")
        ax[0].plot(b["ev_dev"], b["score_dev"] * 100, marker="o", lw=2, color=COL[n], label=L[n])
        e = pd.read_csv(OUT / f"{n}_A4_empirical.csv")
        ax[1].plot(e["ev"], e["S"] * 100, marker="o", ms=3, lw=2, color=COL[n], label=L[n] + tr(lang, " score", " 기대득점"))
        ax[1].plot(e["ev"], e["draw"] * 100, ls="--", color=COL[n], alpha=.7, label=L[n] + tr(lang, " draws", " 무승부율"))
        ph = A[n]["A3_phase"]
        keys = ["ply 0-9", "ply 10-19", "ply 20-29"]          # phases with enough moves in both databases
        xs = np.arange(len(keys)) + (-.2 if n == "masters" else .2)
        ax[2].bar(xs, [ph[k]["slope"] * 100 for k in keys], width=.4, color=COL[n], label=L[n])
        s = shape[n]
        ax[3].plot(s.index, s.values, color=COL[n], lw=2, label=L[n])
    ax[0].axhline(0, color=GRID); ax[0].axvline(0, color=GRID)
    ax[0].set_xlabel(tr(lang, "eval vs. alternatives (pawns)", "대안 대비 평가 (폰)"))
    ax[0].set_ylabel(tr(lang, "expected score vs. position average (pts)", "포지션 평균 대비 기대득점 (%p)"))
    ax[0].set_title(tr(lang, "Eval advantage → score", "평가 우위 → 득점"), loc="left", color=INK); ax[0].legend(frameon=False)
    ax[1].axhline(50, color=GRID); ax[1].axvline(0, color=GRID)
    ax[1].set_xlabel(tr(lang, "eval after the move (pawns)", "수를 둔 뒤 평가 (폰)")); ax[1].set_ylabel("%")
    ax[1].set_title(tr(lang, "Eval → score and draw rate", "평가 → 기대득점과 무승부율"), loc="left", color=INK)
    ax[1].legend(frameon=False, fontsize=8)
    ax[2].set_xticks(range(3))
    ax[2].set_xticklabels([tr(lang, "ply 0-9", "0-9반수"), tr(lang, "ply 10-19", "10-19반수"), tr(lang, "ply 20-29", "20-29반수")])
    ax[2].set_ylabel(tr(lang, "expected-score pts per pawn", "1폰당 기대득점 (%p)"))
    ax[2].set_title(tr(lang, "By game phase", "수순 깊이별"), loc="left", color=INK)
    ax[2].set_ylim(0, ax[2].get_ylim()[1] * 1.3); ax[2].legend(frameon=False, loc="upper left")
    ax[3].set_xlabel(tr(lang, "ply", "반수")); ax[3].set_ylabel(tr(lang, "positions analysed", "분석한 포지션 수"))
    ax[3].set_title(tr(lang, "Shape of the opening tree", "오프닝 트리의 모양"), loc="left", color=INK); ax[3].legend(frameon=False)
    fig.tight_layout()
    return fig


fig_html = figure(draw, OUT / f"fig_compare_{OTHER}.png", "comparison", "비교")

# ---------------- report ----------------
pct = lambda x: f"{x:.0%}" if x >= .01 else f"{x:.1%}"


def table(d, cols):
    head = "".join(f"<th>{c}</th>" for c, _ in cols)
    body = "".join("<tr>" + "".join(f"<td>{f(r)}</td>" for _, f in cols) + "</tr>" for r in d.itertuples())
    return f'<table class="t sortable"><tr>{head}</tr>{body}</table>'


ln = (T("Line", "수순"), lambda r: f'<span class="ln">{html.escape(line(r))}</span>')
pick_cols = [ln, (T("Masters pick", "마스터 채택률"), lambda r: pct(r.pick_rate_m)),
             (T("Lichess pick", "리체스 채택률"), lambda r: pct(r.pick_rate_l)),
             (T("Eval vs alt.", "대안 대비 평가"), lambda r: f"{r.eval_dev_l:+.2f}"),
             (T("Practical M / L (pts)", "실전 초과득점 마스터 / 리체스 (%p)"),
              lambda r: f"{r.practical_surplus_m * 100:+.1f} / {r.practical_surplus_l * 100:+.1f}")]
ps_cols = [ln, (T("Masters games", "마스터 판수"), lambda r: f"{r.n_m:,}"), (T("Lichess games", "리체스 판수"), lambda r: f"{r.n_l:,}"),
           (T("Eval vs alt.", "대안 대비 평가"), lambda r: f"{r.eval_dev_l:+.2f}"),
           (T("Practical Masters", "실전 초과득점 마스터"), lambda r: f"{r.practical_surplus_m * 100:+.1f}"),
           (T("Practical Lichess", "실전 초과득점 리체스"), lambda r: f"{r.practical_surplus_l * 100:+.1f}")]
kpi = "<table class='t kpt'><tr><th></th>" + "".join(f"<th>{LT[n]}</th>" for n in NAMES) + "</tr>" + \
      "".join(f"<tr><td>{h}</td>" + "".join(f"<td>{f(n)}</td>" for n in NAMES) + "</tr>" for h, f in rows) + "</table>"

am, ao = A["masters"]["A1_games_weighted"]["params"]["evc_w"] * 100, A[OTHER]["A1_games_weighted"]["params"]["evc_w"] * 100
sm, so = A["masters"]["A4_curve"]["1.0"], A[OTHER]["A4_curve"]["1.0"]
bm, bo = B["masters"]["B2m_eval_rating_games_route_merged"]["odds_per_0.1_pawn"], B[OTHER]["B2m_eval_rating_games_route_merged"]["odds_per_0.1_pawn"]
pm, pmd, po, pod = shape["masters"].idxmax(), shape["masters"].index.max(), shape[OTHER].idxmax(), shape[OTHER].index.max()
lo, lk = LAB[OTHER], LABK[OTHER]
items = [
    (f"Eval matters {am / ao:.1f}× less for results at 2000+.",
     f"A move one pawn better than the alternatives scores {am:.1f} expected-score pts more among masters (≈ {elo(am):.0f} Elo) but only {ao:.1f} pts (≈ {elo(ao):.0f} Elo) at {lo}; "
     f"an eval of +1.0 means {sm:.0%} vs {so:.0%} expected score. Results at this level depend much less on the opening eval.",
     f"2000+에서는 평가가 결과에 미치는 영향이 {am / ao:.1f}배 약해요.",
     f"다른 후보 수보다 1폰 좋은 수의 기대득점이 마스터에서는 {am:.1f}%p(약 {elo(am):.0f} Elo) 높지만 {lk}에서는 {ao:.1f}%p(약 {elo(ao):.0f} Elo)에 그쳐요. "
     f"평가 +1.0의 기대득점도 {sm:.0%} 대 {so:.0%}예요. 이 레벨에서는 결과가 오프닝 평가에 훨씬 덜 좌우돼요."),
]
if _mf.exists():
    _m, _o = MT["masters_shared"], MT[f"{OTHER}_shared"]
    k = MT["shared_positions"]
    items.append((
        "The gap survives on identical positions.",
        f"On the {k:,} positions in both trees, a pawn of eval is worth {_m['A1_games']['evc'][0]} pts among masters vs "
        f"{_o['A1_games']['evc'][0]} pts at {lo}. Adjusting for the average rating of the players who chose each move, it is "
        f"{_m['A1_rating_ctrl']['evc'][0]} ±{_m['A1_rating_ctrl']['evc'][1]} vs {_o['A1_rating_ctrl']['evc'][0]} ±{_o['A1_rating_ctrl']['evc'][1]} pts: "
        "in these matched 2000+ positions, higher evaluations had little association with score after that adjustment (± is the standard error; within most families the effect is 1–3 pts; see Opening groups).",
        "같은 포지션끼리 비교해도 차이가 남아요.",
        f"두 트리에 공통으로 있는 포지션 {k:,}개에서 평가 1폰의 가치는 마스터 {_m['A1_games']['evc'][0]}%p, {lk} {_o['A1_games']['evc'][0]}%p예요. "
        f"각 수를 선택한 선수들의 평균 레이팅을 보정하면 {_m['A1_rating_ctrl']['evc'][0]} ±{_m['A1_rating_ctrl']['evc'][1]}%p 대 "
        f"{_o['A1_rating_ctrl']['evc'][0]} ±{_o['A1_rating_ctrl']['evc'][1]}%p예요(±는 표준오차). 같은 포지션의 2000+에서는 평균 레이팅을 보정하고 나면 엔진 평가와 득점의 관련이 거의 보이지 않아요 "
        "(계열별로 보면 대부분 1–3%p, 오프닝 그룹 탭 참고)."))
items += [
    ("Masters follow the engine more closely.",
     f"Of two moves 0.3 pawn apart in the same position, masters pick the better one {follow_txt(bm)} of the time vs {follow_txt(bo)} at {lo} (50% would mean eval is ignored; busy positions, transpositions merged).",
     "마스터가 엔진이 좋다는 수를 더 잘 따라 둬요.",
     f"같은 포지션에서 평가가 0.3폰 차이 나는 두 수 중 좋은 쪽을 고르는 비율이 마스터는 {follow_txt(bm)}, {lk}는 {follow_txt(bo)}예요 (50%면 평가 무시, 많이 둔 포지션, 전치 합산)."),
    ("Wide and shallow vs narrow and deep.",
     f"{lo} branches into {shape[OTHER].max():,} positions by ply {po} and thins out by ply {pod}; masters peak later (ply {pm}) and share theory up to ply {pmd}.",
     "넓고 얕은 트리 대 좁고 깊은 트리.",
     f"{lk}는 {po}반수에서 포지션 {shape[OTHER].max():,}개로 가장 넓게 퍼졌다가 {pod}반수 무렵 사라져요. 마스터는 더 늦은 {pm}반수에서 정점을 찍고 {pmd}반수까지 이론을 공유해요."),
    ("Popularity agrees, practical value does not.",
     f"On the {len(j):,} moves present in both trees, pick rates correlate {corr_pick:.2f}, but practical surplus only {corr_ps:.2f}: "
     "a move that outscores the engine among masters usually does not at 2000+, and vice versa.",
     "인기는 비슷한데 실전 가치는 달라요.",
     f"두 트리에 공통으로 있는 수 {len(j):,}개에서 채택률의 상관은 {corr_pick:.2f}지만, 실전 초과득점의 상관은 {corr_ps:.2f}에 그쳐요. "
     "마스터에게 잘 통하는 수가 2000+에서도 통하는 경우는 드물고, 반대도 마찬가지예요."),
    ("Transpositions at 2000+ vs masters:",
     f"{tr_share(OTHER):.0%} of games merge into another move order within 8 plies, vs {tr_share('masters'):.0%} among masters.",
     "전치 비율:",
     f"2000+는 대국의 {tr_share(OTHER):.0%}가 8반수 안에 다른 수순으로 합류하고, 마스터는 {tr_share('masters'):.0%}예요."),
]
findings = "<ul>" + "".join(f"<li>{T(f'<b>{a}</b> {b}', f'<b>{c}</b> {d}')}</li>" for a, b, c, d in items) + "</ul>"
cav_en = ("Lichess includes all time controls (bullet too). " if OTHER == "lichess" else "Bullet excluded (blitz, rapid, classical). ") + \
    "Lichess ratings are not FIDE ratings, and both databases are evaluated with the same Stockfish 19 at depth 18. " + \
    f"Lichess thresholds are scaled to its size ({DATASETS[OTHER]['min_games']:,} / {DATASETS[OTHER]['min_move_games']:,} games vs 100 / 10)."
cav_ko = ("리체스 데이터는 불릿을 포함한 모든 시간 제한이에요. " if OTHER == "lichess" else "불릿은 제외했어요 (블리츠, 래피드, 클래시컬). ") + \
    "리체스 레이팅은 FIDE 레이팅과 기준이 다르고, 두 DB 모두 같은 Stockfish 19(깊이 18)로 평가했어요. " + \
    f"리체스 판수 기준은 DB 크기에 맞춰 조정했어요 (포지션 {DATASETS[OTHER]['min_games']:,}판 / 수 {DATASETS[OTHER]['min_move_games']:,}판, 마스터는 100 / 10)."
findings += f'<p class="sub">{T("Caveats: " + cav_en, "주의: " + cav_ko)}</p>'

CSS = I18N_CSS + UNITS_CSS + THEME_CSS + ".kpt td:first-child{font-family:inherit;color:var(--text)}.kpt td span{font-family:inherit}"
t_en, t_ko = f"Masters vs {lo}", f"마스터 vs {lk}"
doc = f"""<!DOCTYPE html><html {html_attrs(t_en, t_ko)}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{t_en}</title><style>{CSS}</style></head><body><script>{I18N_JS}</script>{SWITCH}
<header><h1>{T(f"Masters vs {lo}: how the two levels play the opening", f"마스터 vs {lk}: 두 레벨은 오프닝을 어떻게 다르게 두나")}</h1>
<div class="sub">{T("Same positions, same engine (Stockfish 19, depth 18), same regression models.", "같은 포지션, 같은 엔진(Stockfish 19, 깊이 18), 같은 회귀 모형으로 비교했어요.")}</div></header><main>
<h2>{T("Findings", "결과")}</h2><div class="card">{units_block()}{findings}</div>
<h2>{T("Side by side", "나란히 비교")}</h2><div class="card">{kpi}</div>
<div class="card">{fig_html}</div>
<h2>{T("Same move, different popularity", "같은 수, 다른 인기")}</h2><p class="sub">{T(
f"Moves in the first 12 plies with at least 500 Masters and {10 * DATASETS[OTHER]['min_games']:,} Lichess games; raw pick rate.",
f"12반수 안에서 마스터 500판, 리체스 {10 * DATASETS[OTHER]['min_games']:,}판 이상 둔 수. 원래 채택률 기준이에요.")}</p>
<div class="card"><h3>{T(f"Much more popular at {lo}", f"{lk}에서 훨씬 많이 두는 수")}</h3>{table(more_l, pick_cols)}
<h3>{T("Much more popular among masters", "마스터가 훨씬 많이 두는 수")}</h3>{table(more_m, pick_cols)}</div>
<h2>{T("Same move, different practical value", "같은 수, 다른 실전 가치")}</h2><p class="sub">{T(
"Practical surplus: expected score above what eval and player strength predict (pts). Moves with at least 500 Masters games.",
"실전 초과득점: 평가와 선수 실력으로 예측한 것보다 기대득점이 높은 정도(%p). 마스터 500판 이상 둔 수.")}</p>
<div class="card"><h3>{T("Outscore the engine at both levels", "두 레벨 모두에서 엔진 예측 이상 득점")}</h3>{table(both, ps_cols)}
<h3>{T(f"Work at {lo} only", f"{lk}에서만 통하는 수")}</h3>{table(l_only, ps_cols)}
<h3>{T("Work among masters only", "마스터에게만 통하는 수")}</h3>{table(m_only, ps_cols)}</div>
</main><script>{SORT_JS}</script></body></html>"""
open(ROOT / "out" / f"report_compare_{OTHER}.html", "w", encoding="utf-8").write(doc)
print("written", ROOT / "out" / f"report_compare_{OTHER}.html", OUT / f"fig_compare_{OTHER}.png")
