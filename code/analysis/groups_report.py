"""Opening-group report -> ../out/report_groups.html (+ out/fig_groups.png). Run after groups.py."""
import base64
import html
import functools
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import DATASETS, OUT, ROOT  # noqa: E402
from i18n import CSS as I18N_CSS, JS as I18N_JS, SWITCH, T, UNITS_CSS, figure, html_attrs, tr, units_block  # noqa: E402
from theme import CSS as THEME_CSS, SHARP_T, follow_txt, hint, arrow_flag, flag_chip, flag_legend, flags_html  # noqa: E402

OTHER = os.environ.get("COMPARE", "lichess_nb")
LM, LL = DATASETS["masters"]["label"], DATASETS[OTHER]["label"]
LMK, LLK = DATASETS["masters"]["label_ko"], DATASETS[OTHER]["label_ko"]
CM, CL, INK, MUT, GRID = "#4f8ff7", "#f08a4b", "#e7e9ef", "#8d93a3", "#2a2f3a"
G = pd.read_csv(OUT / "groups.csv")

# ---------------- signals of the move that enters each group (per dataset) ----------------
import chess  # noqa: E402

PS_MIN, Z_MIN, POP_MIN, REJOIN = 0.02, 2.0, 1.0, 0.5
POPN = {"m": DATASETS["masters"]["min_games"], "l": DATASETS[OTHER]["min_games"]}
MET = {}
for s_, name in (("m", "masters"), ("l", OTHER)):
    d = pd.read_csv(OUT / f"{name}_move_metrics.csv",
                    usecols=["fen_before", "move_uci", "n", "practical_surplus", "practical_se", "popularity_surplus_merged", "rejoin_8"])
    MET[s_] = {(r.fen_before, r.move_uci): r for r in d.itertuples()}


def _key(b):
    return " ".join(b.fen().split()[:4])


def entering_flags(line):
    """Signals of the last move of a group's line, in each dataset: ({m: [...], l: [...]}, {m: rate, l: rate})."""
    b = chess.Board()
    toks = line.split()
    for t in toks[:-1]:
        b.push_san(t)
    k, uci = _key(b), b.parse_san(toks[-1]).uci()
    out, rates = {}, {}
    for s_ in ("m", "l"):
        r = MET[s_].get((k, uci))
        fs = []
        if r is not None:
            af = arrow_flag(r.practical_surplus if pd.notna(r.practical_surplus) else None,
                            r.practical_se if pd.notna(r.practical_se) else None, Z_MIN)
            if af:
                fs.append(af)
            if pd.notna(r.popularity_surplus_merged) and r.n >= POPN[s_] and abs(r.popularity_surplus_merged) >= POP_MIN:
                fs.append("pop" if r.popularity_surplus_merged > 0 else "neg")
            if pd.notna(r.rejoin_8) and r.rejoin_8 >= REJOIN:
                fs.append("tr")
        out[s_], rates[s_] = fs, (r.rejoin_8 if r is not None else None)
    return out, rates


SIG = {ln: entering_flags(ln) for ln in G["line"]}

# merge destinations of each entering move (merge_dest.py) -> the merge chip's own hover text
_md = OUT / "merge_dest.json"
MD = json.load(open(_md)) if _md.exists() else {"m": {}, "l": {}}


def _mvs(line):
    t = line.split()
    return " ".join((f"{i // 2 + 1}.{m}" if i % 2 == 0 else m) for i, m in enumerate(t))


def merge_tip(line, s_, rate):
    b = chess.Board()
    toks = line.split()
    for t in toks[:-1]:
        b.push_san(t)
    dest = MD.get(s_, {}).get(f"{_key(b)} {b.parse_san(toks[-1]).uci()}", [])
    db_en, db_ko = (LM, LMK) if s_ == "m" else (LL, LLK)
    head_en = f"Merge rate {rate:.0%} ({db_en}): {rate:.0%} of the games that enter this line join another move order's main line within 8 plies."
    head_ko = f"전환률 {rate:.0%} ({db_ko}): 이 라인으로 들어온 대국의 {rate:.0%}가 8반수 안에 다른 수순의 주류 라인으로 합류해요."
    if not dest:
        return head_en, head_ko
    li = "".join(f"<br>· {html.escape(n) if n else '(unnamed)'} <span style='color:#8d93a3'>{html.escape(_mvs(l))}</span> — {p:.0%}" for n, l, p in dest)
    li_ko = "".join(f"<br>· {html.escape(n) if n else '(이름 없음)'} <span style='color:#8d93a3'>{html.escape(_mvs(l))}</span> — {p:.0%}" for n, l, p in dest)
    return head_en + "<br>Main destinations (share of all games):" + li, head_ko + "<br>주요 합류처 (전체 대국 대비):" + li_ko
both = G[G["slope_m"].notna() & G["slope_l"].notna()].copy()

# ---------------- figure ----------------
both["ob"] = pd.cut(both["order"], [0, 2, 4, 6, 8, 10, 60], labels=["1–2", "3–4", "5–6", "7–8", "9–10", "11+"])
med = both.groupby("ob", observed=True)[["slope_rc_m", "slope_rc_l"]].median()


def draw(lang):
    lm, ll = tr(lang, LM, LMK), tr(lang, LL, LLK)
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
    a = ax[0]
    lim = [-2, max(both[["slope_rc_m", "slope_rc_l"]].max()) + 1]
    a.plot(lim, lim, color=GRID, lw=1.5, zorder=1)
    a.text(lim[1] * .72, lim[1] * .78, tr(lang, "equal effect", "효과가 같은 선"), color=MUT, fontsize=9, rotation=34)
    sz = (both["games_m"] / both["games_m"].max()) ** .5 * 300 + 16
    a.scatter(both["slope_rc_m"], both["slope_rc_l"], s=sz, color=CM, alpha=.6, edgecolor="#161922", lw=1, zorder=2)
    a.set_xlim(lim); a.set_ylim(lim)
    a.set_xlabel(tr(lang, f"{lm}: expected-score pts per pawn (adjusted for average rating)", f"{lm}: 1폰당 기대득점 %p (평균 레이팅 보정)"))
    a.set_ylabel(tr(lang, f"{ll}: expected-score pts per pawn", f"{ll}: 1폰당 기대득점 %p"))
    a.set_title(tr(lang, f"Each dot is an opening group ({len(both)}); size = Masters games",
                   f"점 하나가 오프닝 그룹 하나 ({len(both)}개), 크기 = 마스터 판수"), loc="left", color=INK, fontsize=11)
    a = ax[1]
    x = np.arange(len(med))
    for col, c, lab in (("slope_rc_m", CM, lm), ("slope_rc_l", CL, ll)):
        a.plot(x, med[col], color=c, lw=2, marker="o", ms=8, label=lab)
        a.annotate(f"{med[col].iloc[-1]:.1f}", (x[-1], med[col].iloc[-1]), xytext=(8, -3), textcoords="offset points", color=INK, fontsize=9)
    a.set_xticks(x)
    a.set_xticklabels([f"{i}\n(n={n})" for i, n in zip(med.index, both.groupby("ob", observed=True).size())])
    a.set_xlabel(tr(lang, "group order (ply where the named line starts)", "그룹 차수 (이름 붙은 라인이 시작되는 반수)"))
    a.set_ylabel(tr(lang, "median expected-score pts per pawn", "1폰당 기대득점 중앙값 (%p)"))
    a.grid(axis="y", color=GRID, lw=.8); a.set_ylim(0, None); a.legend(frameon=False, loc="upper left")
    a.set_title(tr(lang, "Rating-adjusted eval effect by group order", "그룹 차수별 평가 효과 (평균 레이팅 보정)"), loc="left", color=INK, fontsize=11)
    fig.tight_layout()
    return fig


fig_html = figure(draw, OUT / "fig_groups.png", "group effects", "그룹별 효과")

# ---------------- sharpness (sharpness.py -> groups.py) ----------------
import statsmodels.api as sm  # noqa: E402

SH_MIN_POS = 20                       # a group needs this many positions for a sharpness index
for s_ in ("m", "l"):
    ok = (G[f"positions_{s_}"] >= SH_MIN_POS) & G[f"loss_{s_}"].notna() & G[f"decisive_x_{s_}"].notna()
    zs = lambda c: (G.loc[ok, c] - G.loc[ok, c].mean()) / G.loc[ok, c].std()
    G[f"sharp_{s_}"] = np.nan
    G.loc[ok, f"sharp_{s_}"] = ((zs(f"loss_{s_}") + zs(f"decisive_x_{s_}")) / 2).rank(pct=True) * 100
for ln_, sm_, sl_ in zip(G["line"], G["sharp_m"], G["sharp_l"]):          # ⚡ signal: group sharpness, per database
    for s_, v_ in (("m", sm_), ("l", sl_)):
        if pd.notna(v_) and v_ >= SHARP_T:
            SIG[ln_][0][s_].append("sharp")
SJ = {s_: json.load(open(OUT / f"{n_}_sharpness.json")) for s_, n_ in (("m", "masters"), ("l", OTHER))}
PM = pd.read_parquet(OUT / "masters_positions.parquet").set_index("fen_before")
PL = pd.read_parquet(OUT / f"{OTHER}_positions.parquet").set_index("fen_before")
MJ = PM.join(PL, lsuffix="_m", rsuffix="_l", how="inner")
MJ = MJ[(MJ["n_cand_m"] >= 2) & (MJ["n_cand_l"] >= 2)]
both = G[G["slope_m"].notna() & G["slope_l"].notna()].copy()     # refresh with the new columns


def joint(s_):
    x = both[[f"loss_{s_}", f"slope_rc_{s_}", f"decisive_x_{s_}", f"games_{s_}"]].dropna()
    z = lambda c: (x[c] - x[c].mean()) / x[c].std()
    m = sm.WLS(x[f"decisive_x_{s_}"], sm.add_constant(pd.DataFrame({"loss": z(f"loss_{s_}"), "sens": z(f"slope_rc_{s_}")})),
               weights=np.sqrt(x[f"games_{s_}"])).fit()
    return m.params, m.bse, x[f"decisive_x_{s_}"].std()


JM, JL = joint("m"), joint("l")
_ej = OUT / "engine_sharpness.json"
EJ = json.load(open(_ej)) if _ej.exists() else None
EP = pd.read_parquet(OUT / "engine_sharpness.parquet") if EJ else None
MJ["pb"] = pd.cut(MJ["ply_m"], [-1, 3, 7, 11, 15, 20, 60], labels=["0–3", "4–7", "8–11", "12–15", "16–20", "21+"])
by_ply = MJ.groupby("pb", observed=True)[["loss_m", "loss_l"]].median() * 100
LAB = ["Ruy Lopez: Berlin Defense", "Petrov's Defense", "Sicilian Defense: Kan Variation, Knight Variation",
       "King's Indian Defense: Sämisch Variation", "Benoni Defense: Old Benoni", "Queen's Gambit Declined: Exchange Variation",
       "Indian Defense: Spielmann-Indian"]


def draw_sharp(lang):
    fig, ax = plt.subplots(1, 3 if EJ else 2, figsize=(16 if EJ else 13, 4.6))
    a = ax[0]
    x = both.dropna(subset=["loss_m", "decisive_x_m"])
    sz = (x["games_m"] / x["games_m"].max()) ** .5 * 300 + 16
    a.scatter(x["loss_m"] * 100, x["decisive_x_m"], s=sz, color=CM, alpha=.6, edgecolor="#161922", lw=1)
    a.axhline(0, color=GRID, lw=1.2)
    seen, k_ = set(), 0
    for _, r in x[x["name"].isin(LAB)].sort_values("games_m", ascending=False).iterrows():
        if r["name"] in seen:
            continue
        seen.add(r["name"]); k_ += 1
        a.annotate(r["name"].replace(" Defense", "").replace(" Variation", "").split(": ")[-1], (r["loss_m"] * 100, r["decisive_x_m"]),
                   xytext=(6, 4 if k_ % 2 else -11), textcoords="offset points", color=INK, fontsize=8.5)
    a.set_xlabel(tr(lang, "average eval lost per move (centipawns)", "수당 평균 평가 손실 (센티폰)"))
    a.set_ylabel(tr(lang, "decisive games vs. expected (pts)", "예측 대비 결판률 (%p)"))
    a.set_title(tr(lang, f"{LM}: each dot is an opening group", f"{LMK}: 점 하나가 오프닝 그룹 하나"), loc="left", color=INK, fontsize=11)
    a = ax[1]
    xx = np.arange(len(by_ply))
    for col, c, lab in (("loss_m", CM, tr(lang, LM, LMK)), ("loss_l", CL, tr(lang, LL, LLK))):
        a.plot(xx, by_ply[col], color=c, lw=2, marker="o", ms=8, label=lab)
    a.set_xticks(xx); a.set_xticklabels(by_ply.index)
    a.set_ylim(0, None); a.grid(axis="y", color=GRID, lw=.8); a.legend(frameon=False, loc="lower left")
    a.set_xlabel(tr(lang, "ply", "반수"))
    a.set_ylabel(tr(lang, "median eval lost per move (centipawns)", "수당 평가 손실 중앙값 (센티폰)"))
    a.set_title(tr(lang, f"Same {len(MJ):,} positions in both databases", f"두 DB 공통 포지션 {len(MJ):,}개"), loc="left", color=INK, fontsize=11)
    if EJ:
        a = ax[2]
        bg = pd.DataFrame(EJ["by_gap"])
        xx = np.arange(len(bg))
        for col, c, lab in (("loss_m", CM, tr(lang, LM, LMK)), ("loss_l", CL, tr(lang, LL, LLK))):
            a.plot(xx, bg[col] * 100, color=c, lw=2, marker="o", ms=8, label=lab)
        a.set_xticks(xx); a.set_xticklabels([f"{g}\n(n={n:,})" for g, n in zip(bg["gb"], bg["n"])])
        a.set_ylim(0, None); a.grid(axis="y", color=GRID, lw=.8); a.legend(frameon=False, loc="upper left")
        a.set_xlabel(tr(lang, "engine gap: best minus second-best move (pawns)", "엔진 격차: 최선 수 − 차선 수 (폰)"))
        a.set_ylabel(tr(lang, "median eval lost per move (centipawns)", "수당 평가 손실 중앙값 (센티폰)"))
        a.set_title(tr(lang, "The narrower the path, the wider the gap", "길이 좁을수록 두 레벨 차이가 커져요"), loc="left", color=INK, fontsize=11)
    fig.tight_layout()
    return fig


sharp_fig = figure(draw_sharp, OUT / "fig_sharpness.png", "sharpness", "날카로움")
c_ = lambda v: f"{v * 100:.1f}"
sharp_items = [
    ("Two things make an opening sharp.",
     "How much eval the side to move gives away on average (<i>average loss</i>, in centipawns, from Stockfish evals of the moves actually played), "
     "and how often the games end decisively compared with games of the same rating, eval and depth (<i>decisiveness</i>, in pts). "
     "The <i>sharpness</i> index averages the two (as z-scores within each database) and ranks groups from 0 (calmest) to 100 (sharpest).",
     "오프닝을 날카롭게 만드는 두 가지.",
     "두는 쪽이 평균적으로 평가를 얼마나 잃는지(<i>평균 손실</i>, 실제로 둔 수의 Stockfish 평가로 계산, 센티폰), 그리고 같은 레이팅·평가·수 깊이의 대국과 비교해 "
     "결판이 얼마나 자주 나는지(<i>결판 경향</i>, %p)예요. <i>날카로움</i> 지수는 두 값을 DB 안에서 표준화해 평균한 뒤, 그룹 순위를 0(가장 차분)부터 100(가장 날카로움)으로 나타내요."),
    ("Mistakes predict decisive games; a strong eval effect predicts draws.",
     f"Across {LM} groups, one standard deviation more average loss goes with {JM[0]['loss']:+.1f} ± {JM[1]['loss']:.1f} pts more decisive games, "
     f"while one standard deviation more eval sensitivity (pts per pawn) goes with {JM[0]['sens']:+.1f} ± {JM[1]['sens']:.1f} pts. "
     "Lines where a small edge reliably turns into points are technical lines (Berlin, Petrov, QGD Exchange): eval sensitivity measures how "
     "<i>convertible</i> an edge is, not how sharp the line is, so it is not part of the index.",
     "실수는 결판을, 큰 평가 효과는 비김을 예고해요.",
     f"{LMK} 그룹에서 평균 손실이 1표준편차 크면 결판률이 {JM[0]['loss']:+.1f} ± {JM[1]['loss']:.1f}%p 높고, 평가 민감도(1폰당 %p)가 1표준편차 크면 "
     f"{JM[0]['sens']:+.1f} ± {JM[1]['sens']:.1f}%p예요. 작은 우세가 꾸준히 점수로 바뀌는 라인은 Berlin, Petrov, QGD Exchange 같은 기술적인 라인이에요. "
     "평가 민감도는 라인이 얼마나 날카로운지가 아니라 우세가 얼마나 <i>전환되기 쉬운지</i>를 재는 값이라, 지수에서 뺐어요."),
    ("2000+ players lose more eval in the same positions.",
     f"On the {len(MJ):,} positions both databases share, the average loss is {c_(MJ['loss_m'].median())} vs {c_(MJ['loss_l'].median())} centipawns per move "
     f"(medians), higher at 2000+ in {(MJ['loss_l'] > MJ['loss_m']).mean():.0%} of positions. "
     f"A move that loses ≥ 0.5 pawn is played in {MJ['err_m'].mean():.1%} vs {MJ['err_l'].mean():.1%} of games. "
     f"The same positions are error-prone at both levels (rank correlation {MJ['loss_m'].corr(MJ['loss_l'], method='spearman'):.2f}).",
     "같은 포지션에서 2000+가 평가를 더 많이 잃어요.",
     f"두 DB 공통 포지션 {len(MJ):,}개에서 수당 평균 손실은 {c_(MJ['loss_m'].median())} 대 {c_(MJ['loss_l'].median())}센티폰(중앙값)이고, "
     f"{(MJ['loss_l'] > MJ['loss_m']).mean():.0%}의 포지션에서 2000+가 더 커요. 0.5폰 이상 잃는 수가 나오는 대국은 {MJ['err_m'].mean():.1%} 대 {MJ['err_l'].mean():.1%}예요. "
     f"실수가 잦은 포지션은 두 레벨에서 같아요 (순위 상관 {MJ['loss_m'].corr(MJ['loss_l'], method='spearman'):.2f})."),
    ("At 2000+, decisiveness says little.",
     f"Only {1 - SJ['l']['decisive_wmean']:.0%} of 2000+ games (blitz, rapid, classical) are drawn, against {1 - SJ['m']['decisive_wmean']:.0%} among masters, "
     f"so groups differ by just {JL[2]:.1f} pts in decisiveness (vs {JM[2]:.1f} for masters). At 2000+ the index rests mostly on the average loss.",
     "2000+에서는 결판 경향이 별 정보를 주지 않아요.",
     f"2000+ 대국(블리츠·래피드·클래시컬)은 {1 - SJ['l']['decisive_wmean']:.0%}만 비기고 마스터는 {1 - SJ['m']['decisive_wmean']:.0%}가 비겨서, 그룹 간 결판 경향 차이가 "
     f"{JL[2]:.1f}%p뿐이에요(마스터는 {JM[2]:.1f}%p). 그래서 2000+의 지수는 주로 평균 손실로 정해져요."),
]
if EJ:
    bg = pd.DataFrame(EJ["by_gap"])
    r0, r4 = bg.iloc[0], bg.iloc[-1]
    gq = lambda k: EJ[k]
    sharp_items.insert(3, (
        "Engine sharpness: a single good move hurts 2000+ far more.",
        f"Stockfish 19 (depth 18, top four moves) finds only one move within 0.3 pawn of the best in {EJ['only_move_share']:.0%} of the {EJ['positions']:,} shared positions. "
        f"As the gap between the best and second-best move grows, both levels lose more, but the 2000+ / masters ratio of median loss rises from "
        f"{r0['loss_l'] / r0['loss_m']:.1f}× (gap ≤ 0.1) to {r4['loss_l'] / r4['loss_m']:.1f}× (gap &gt; 1; {int(r4['n'])} positions), and the share of games with a move losing ≥ 0.5 pawn "
        f"from {r0['err_m']:.0%} / {r0['err_l']:.0%} to {r4['err_m']:.0%} / {r4['err_l']:.0%}. Games-weighted, one standard deviation more gap means "
        f"{gq('loss_on_gap_m')['per_sd'] * 100:+.1f} ± {gq('loss_on_gap_m')['se'] * 100:.1f} cp more loss for masters and {gq('loss_on_gap_l')['per_sd'] * 100:+.1f} ± {gq('loss_on_gap_l')['se'] * 100:.1f} cp at 2000+. "
        f"The gap does not predict decisiveness ({gq('dx_on_gap_m')['per_sd']:+.2f} ± {gq('dx_on_gap_m')['se']:.2f} pts for masters), so it is shown next to the index, not inside it.",
        "엔진 기준 날카로움: 좋은 수가 하나뿐이면 2000+가 훨씬 더 흔들려요.",
        f"공통 포지션 {EJ['positions']:,}개 중 {EJ['only_move_share']:.0%}에서는 Stockfish 19(깊이 18, 상위 4수)가 보기에 최선에서 0.3폰 이내인 수가 하나뿐이에요. "
        f"최선 수와 차선 수의 격차가 클수록 두 레벨 모두 더 많이 잃지만, 손실 중앙값의 2000+ / 마스터 배율이 {r0['loss_l'] / r0['loss_m']:.1f}배(격차 0.1 이하)에서 "
        f"{r4['loss_l'] / r4['loss_m']:.1f}배(격차 1 초과, 포지션 {int(r4['n'])}개)로 커지고, 0.5폰 이상 잃는 수가 나온 대국 비율은 {r0['err_m']:.0%} / {r0['err_l']:.0%}에서 "
        f"{r4['err_m']:.0%} / {r4['err_l']:.0%}로 늘어요. 판수로 가중하면 격차가 1표준편차 클 때 손실이 마스터 {gq('loss_on_gap_m')['per_sd'] * 100:+.1f} ± {gq('loss_on_gap_m')['se'] * 100:.1f}cp, "
        f"2000+ {gq('loss_on_gap_l')['per_sd'] * 100:+.1f} ± {gq('loss_on_gap_l')['se'] * 100:.1f}cp예요. 격차는 결판 경향을 예측하지 못해서"
        f"(마스터 {gq('dx_on_gap_m')['per_sd']:+.2f} ± {gq('dx_on_gap_m')['se']:.2f}%p), 지수에 넣지 않고 옆 열에 따로 보여 줘요."))

sh_top = lambda s_: " · ".join(list(dict.fromkeys(G.loc[G[f"sharp_{s_}"].notna() & G[f"slope_{s_}"].notna()].nlargest(12, f"sharp_{s_}")["name"]))[:5])
sh_bot = lambda s_: " · ".join(list(dict.fromkeys(G.loc[G[f"sharp_{s_}"].notna() & G[f"slope_{s_}"].notna()].nsmallest(12, f"sharp_{s_}")["name"]))[:5])
sharp_items.append(("Sharpest (masters):", f"{html.escape(sh_top('m'))}. <b>Calmest:</b> {html.escape(sh_bot('m'))}.",
                    "가장 날카로운 그룹 (마스터):", f"{html.escape(sh_top('m'))}. <b>가장 차분:</b> {html.escape(sh_bot('m'))}."))
sharp_items.append(("Sharpest (2000+):", f"{html.escape(sh_top('l'))}. <b>Calmest:</b> {html.escape(sh_bot('l'))}.",
                    "가장 날카로운 그룹 (2000+):", f"{html.escape(sh_top('l'))}. <b>가장 차분:</b> {html.escape(sh_bot('l'))}."))
trap_html = ""
if EJ:
    def _mv(p):
        t = p.split()
        return " ".join((f"{i // 2 + 1}.{m}" if i % 2 == 0 else m) for i, m in enumerate(t))
    tp = EP[(EP["gap"] >= 0.3) & (EP["games_m"] >= 300)].assign(d=lambda x: x["loss_l"] - x["loss_m"]).nlargest(12, "d")
    trs = "".join(f'<tr><td><span class="ln">{html.escape(_mv(r.path_san))}</span></td><td>{r.gap:.2f}</td><td>{int(r.games_m):,}</td>'
                  f'<td>{int(r.games_l):,}</td><td>{r.loss_m * 100:.0f}</td><td>{r.loss_l * 100:.0f}</td></tr>'
                  for r in tp.itertuples())
    trap_html = (f'<h3>{T("Only-move positions masters handle and 2000+ do not", "마스터는 풀고 2000+는 자주 틀리는 외길 포지션")}</h3>'
                 '<p class="sub">' + T("Best move at least 0.3 pawn ahead of the second best; ≥ 300 Masters games; sorted by how much more 2000+ loses.",
                                      "최선 수가 차선 수보다 0.3폰 이상 앞서고 마스터 대국이 300판 이상인 포지션을, 2000+가 더 잃는 정도 순으로 정렬했어요.") + "</p>"
                 '<table class="t sortable" style="width:auto"><tr>'
                 + "".join(f"<th>{T(e, k)}</th>" for e, k in (("Position after", "포지션 (수순)"), ("Gap (pawns)", "격차 (폰)"), ("Masters games", "마스터 판수"),
                                                               ("2000+ games", "2000+ 판수"), ("Masters loss (cp)", "마스터 손실 (cp)"), ("2000+ loss (cp)", "2000+ 손실 (cp)")))
                 + f"</tr>{trs}</table>")

sharp_html = "<ul>" + "".join(f"<li>{T(f'<b>{a}</b> {b}', f'<b>{c}</b> {d}')}</li>" for a, b, c, d in sharp_items) + "</ul>" + '<p class="sub">' + T(
    f"Average loss: for each position, the games-weighted mean over the moves played of (best eval − eval after the move), evals clipped to ±2 pawns, "
    f"Stockfish 19 at depth 18; moves below the crawl's game threshold have no eval and are left out (median coverage {SJ['m']['coverage_median']:.0%} / "
    f"{SJ['l']['coverage_median']:.0%} of games). A group's loss is the games-weighted mean over its positions. Decisiveness: draw share predicted from "
    "average rating, |eval| and ply (games-weighted regression per database) minus the actual draw share, at the group's named position. "
    f"The index needs ≥ {SH_MIN_POS} positions in the group. Engine gap: Stockfish 19 depth 18 MultiPV 4 on the positions both databases share; a group's only-move share needs ≥ 20 such positions.",
    f"평균 손실은 포지션마다 실제로 둔 수들의 (최선 평가 − 둔 뒤 평가)를 판수로 가중 평균한 값이에요. 평가는 ±2폰에서 자르고 Stockfish 19 깊이 18을 썼어요. "
    f"크롤링 최소 판수에 못 미친 수는 평가가 없어 빠져요 (판수 기준 포함률 중앙값 {SJ['m']['coverage_median']:.0%} / {SJ['l']['coverage_median']:.0%}). "
    "그룹의 손실은 그룹 안 포지션들의 판수 가중 평균이에요. 결판 경향은 그룹의 이름 붙은 포지션에서, 평균 레이팅·|평가|·반수로 예측한 비김 비율(DB별 판수 가중 회귀)에서 "
    f"실제 비김 비율을 뺀 값이에요. 지수는 그룹에 포지션이 {SH_MIN_POS}개 이상일 때만 계산해요. 엔진 격차는 두 DB 공통 포지션을 Stockfish 19 깊이 18, MultiPV 4로 분석한 값이고, 그룹의 외길 비율은 그런 포지션이 20개 이상일 때만 계산해요.") + "</p>"

# ---------------- hierarchical table ----------------
G["has_est"] = (G["slope_m"].notna() | G["slope_l"].notna() | (G["positions_m"] >= SH_MIN_POS) | (G["positions_l"] >= SH_MIN_POS))
kids = {}
for _, r in G.iterrows():
    kids.setdefault(r["parent_line"] if isinstance(r["parent_line"], str) else "", []).append(r)
keep = {}


def mark(line):                       # keep a group if it or a descendant has an estimate
    ks = [mark(c["line"]) for c in kids.get(line, [])]
    me = G.loc[G["line"] == line, "has_est"].any() if line else True
    keep[line] = bool(me or any(ks))
    return keep[line]


mark("")


def f1(v, se=None):
    if pd.isna(v):
        return '<span class="na">–</span>'
    s = f"{v:.1f}"
    return s + (f'<small> ±{se:.1f}</small>' if se is not None and pd.notna(se) else "")


def odds(x):
    return "–" if pd.isna(x) else f"×{x:.2f}"


def cp(x):
    return '<span class="na">–</span>' if pd.isna(x) else f"{x * 100:.1f}"


def dx(x):
    return '<span class="na">–</span>' if pd.isna(x) else f"{x:+.1f}"


def shp(x):                           # sharpness index 0-100 as a small bar
    if pd.isna(x):
        return '<span class="na">–</span>'
    v = int(round(x))
    return f'<span class="shp" style="--v:{v}"><i></i>{v}</span>'


def om(x):
    return '<span class="na">–</span>' if x is None or pd.isna(x) else f"{x:.0%}"


def mv(line):
    t = line.split()
    return " ".join((f"{i // 2 + 1}.{m}" if i % 2 == 0 else m) for i, m in enumerate(t))


def D(m, l):
    """Both databases' values; CSS shows the one picked by the Masters / 2000+ switch."""
    return f'<span data-ds="m">{m}</span><span data-ds="l">{l}</span>'


# ---------------- basic data (raw inputs): games, pick rate, eval, results, rating ----------------
import sqlite3  # noqa: E402
from config import CACHE  # noqa: E402

_con = sqlite3.connect(f"file:{CACHE}?mode=ro", uri=True)
EVB, EVA = {}, {}
for s_, n_ in (("m", "masters"), ("l", OTHER)):
    c_ = pd.read_csv(ROOT / "out" / f"{DATASETS[n_]['db']}.csv", usecols=["fen_before", "move_uci", "eval_before", "eval_after"])
    EVB[s_] = c_.drop_duplicates("fen_before").set_index("fen_before")["eval_before"].to_dict()
    EVA[s_] = {(f, u): e for f, u, e in zip(c_["fen_before"], c_["move_uci"], c_["eval_after"])}


def _explorer(s_, fen):
    r = _con.execute("SELECT body FROM explorer WHERE db=? AND fen=?", (DATASETS["masters" if s_ == "m" else OTHER]["db"], fen)).fetchone()
    return json.loads(r[0]) if r else None


@functools.lru_cache(maxsize=None)
def basic(line, s_):
    """Raw numbers for a group: games, pick rate of the entering move, eval (White's view), W/D/B, average rating."""
    b = chess.Board()
    toks = line.split()
    for t in toks[:-1]:
        b.push_san(t)
    pk, mvu = _key(b), b.parse_san(toks[-1]).uci()
    b.push_uci(mvu)
    k = _key(b)
    par, pos = _explorer(s_, pk), _explorer(s_, k)
    out = {}
    me = next((m for m in (par or {}).get("moves", []) if m["uci"] == mvu), None)
    if par and me:
        tp = par["white"] + par["draws"] + par["black"]
        out["pick"] = (me["white"] + me["draws"] + me["black"]) / tp if tp else np.nan
    src = pos if pos else me                     # the whole position if we have it, else the games of this move order
    if src:
        g_ = src["white"] + src["draws"] + src["black"]
        out["games"], out["wdb"] = g_, (src["white"] / g_, src["draws"] / g_, src["black"] / g_) if g_ else None
    if pos and pos.get("moves"):
        rs = [(m["averageRating"], m["white"] + m["draws"] + m["black"]) for m in pos["moves"] if m.get("averageRating")]
        out["rating"] = sum(a * w for a, w in rs) / sum(w for _, w in rs) if rs else np.nan
    elif me and me.get("averageRating"):
        out["rating"] = me["averageRating"]
    ev = EVB[s_].get(k)
    out["ev"] = ev if ev is not None else EVA[s_].get((pk, mvu), np.nan)
    return out


def _bcell(d):
    return (f'{d["games"]:,}' if d.get("games") else "–",
            (f'{d["pick"]:.0%}' if d["pick"] >= .1 else f'{d["pick"]:.1%}') if pd.notna(d.get("pick", np.nan)) else "–",
            f'{d["ev"]:+.2f}' if pd.notna(d.get("ev", np.nan)) else "–",
            (f'<span class="bar"><i style="width:{d["wdb"][0]:.1%};background:var(--w)"></i><i style="width:{d["wdb"][1]:.1%};background:var(--d)"></i>'
             f'<i style="width:{d["wdb"][2]:.1%};background:var(--b)"></i></span> <span class="wdb">{d["wdb"][0]:.0%} · {d["wdb"][1]:.0%} · {d["wdb"][2]:.0%}</span>')
            if d.get("wdb") else "–",
            f'{d["rating"]:.0f}' if pd.notna(d.get("rating", np.nan)) else "–")


OB = f'<span class="tag-ob">{T("out of book", "이론 벗어남")}</span>'


def row(r, depth):
    sh = lambda x: "–" if pd.isna(x) else (f"{x:.1%}" if x < .1 else f"{x:.0%}")
    sg = lambda s_: flags_html(SIG[r["line"]][0][s_], SIG[r["line"]][1][s_],
                               {"tr": merge_tip(r["line"], s_, SIG[r["line"]][1][s_])} if "tr" in SIG[r["line"]][0][s_] else None) or "<span class=na>–</span>"
    return (f'<td><span class="ord {"ow" if int(r["order"]) % 2 else "ob"}" title="{"White" if int(r["order"]) % 2 else "Black"}">{int(r["order"])}</span></td>'
            f'<td class="nm" style="padding-left:{8 + min(depth, 14) * 10}px"><b>{html.escape(r["name"])}</b>{OB if r["kind"] == "offbook" else ""}<br><span class="ln">{html.escape(mv(r["line"]))}</span></td>'
            f'<td>{D(sh(r["share_m"]), sh(r["share_l"]))}</td>'
            + "".join(f'<td class="cb">{D(a_, b_)}</td>' for a_, b_ in zip(_bcell(basic(r["line"], "m")), _bcell(basic(r["line"], "l"))))
            + f'<td class="cd">{D(f1(r["slope_m"], r.get("slope_se_m")), f1(r["slope_l"], r.get("slope_se_l")))}</td>'
            f'<td class="cd">{D(f1(r["slope_rc_m"], r.get("slope_rc_se_m")), f1(r["slope_rc_l"], r.get("slope_rc_se_l")))}</td>'
            f'<td class="cd">{D(follow_txt(r["odds_pos_m"]), follow_txt(r["odds_pos_l"]))}</td>'
            f'<td class="cd">{D(shp(r["sharp_m"]), shp(r["sharp_l"]))}</td>'
            f'<td class="cd">{D(cp(r["loss_m"]), cp(r["loss_l"]))}</td>'
            f'<td class="cd">{D(dx(r["decisive_x_m"]), dx(r["decisive_x_l"]))}</td>'
            f'<td class="cd">{om(r.get("onlymove"))}</td>'
            f'<td class="cd">{D(format(int(r["moves_m"]), ","), format(int(r["moves_l"]), ","))}</td>'
            f'<td class="sig">{D(sg("m"), sg("l"))}</td>')


# ---------------- board panel data: FEN, last move, eval, engine top moves ----------------
import shutil  # noqa: E402
import tempfile  # noqa: E402

PV = {}
_mp = OUT / "multipv.sqlite"
if _mp.exists():
    _t = os.path.join(tempfile.mkdtemp(), "mp.sqlite")
    shutil.copy(_mp, _t)
    for f_, rk_, u_, cp_ in sqlite3.connect(_t).execute("SELECT fen, rank, move_uci, cp FROM pv WHERE depth=18 ORDER BY fen, rank"):
        PV.setdefault(f_, []).append((u_, cp_))


def board_attrs(line):
    b = chess.Board()
    toks = line.split()
    for t in toks:
        b.push_san(t)
    lm = b.peek().uci()
    ev = basic(line, "m").get("ev", np.nan)
    if pd.isna(ev):
        ev = basic(line, "l").get("ev", np.nan)
    pv = []
    for u_, cp_ in PV.get(_key(b), [])[:4]:
        try:
            mv_ = chess.Move.from_uci(u_)
            w_ = cp_ if b.turn == chess.WHITE else -cp_          # stored from the side to move; show White's view
            pv.append(f"{b.san(mv_)} {w_ / 100:+.2f}")
        except Exception:
            pass
    wdb = []
    for s_ in ("m", "l"):
        d_ = basic(line, s_)
        wdb.append(",".join(f"{x:.4f}" for x in d_["wdb"]) + f",{d_['games']}" if d_.get("wdb") else "")
    return (f' data-fen="{b.fen()}" data-lm="{lm}" data-ev="{"" if pd.isna(ev) else f"{ev:.2f}"}"'
            f' data-pv="{html.escape("|".join(pv))}" data-wm="{wdb[0]}" data-wl="{wdb[1]}"')


ROWS = []          # flat rows in tree order; parent/child links live in data attributes (tbody cannot nest)


def build(line, depth, parent):
    ch = sorted([c for c in kids.get(line, []) if keep.get(c["line"])], key=lambda c: -(c["games_m"] if pd.notna(c["games_m"]) else 0))
    for c in ch:
        me = len(ROWS)
        ROWS.append(None)                       # placeholder: we only know whether it has children after recursing
        n_before = len(ROWS)
        build(c["line"], depth + 1, me)
        has = len(ROWS) > n_before
        hidden = depth > 1                      # first two levels visible on load; top level starts expanded
        sig = SIG[c["line"]][0]
        ROWS[me] = (f'<tr data-id="{me}" data-parent="{parent}" data-depth="{depth}" data-sm="{" ".join(sig["m"])}" data-sl="{" ".join(sig["l"])}"{board_attrs(c["line"])}'
                    f'{" data-has=1" if has else ""}{" data-open=1" if depth == 0 and has else ""}{" hidden" if hidden else ""}>'
                    f'<td class="tg">{("▾" if depth == 0 else "▸") if has else ""}</td>{row(c, depth)}</tr>')


build("", 0, -1)
table = "<tbody>" + "".join(ROWS) + "</tbody>"

# ---------------- page ----------------
n = len(both)
gt = (both["slope_rc_m"] > both["slope_rc_l"]).mean()
corr = both[["slope_rc_m", "slope_rc_l"]].corr().iloc[0, 1]
sig_l = int((both["slope_rc_l"] / both["slope_rc_se_l"] > 2).sum())
top_l = both.nlargest(6, "slope_rc_l")
gap = both.assign(g=both["slope_rc_m"] - both["slope_rc_l"]).nlargest(6, "g")
lst = lambda d: ", ".join(f"{html.escape(r['name'])} ({r['slope_rc_m']:.1f} vs {r['slope_rc_l']:.1f})" for _, r in d.iterrows())
pk_m, pk_l = med["slope_rc_m"].idxmax(), med["slope_rc_l"].idxmax()
md_m, md_l = both["slope_rc_m"].median(), both["slope_rc_l"].median()
items = [
    ("The gap holds in every family.",
     f"In {gt:.0%} of the {n} groups with enough data in both databases, a pawn of eval is worth more (after adjustment for average rating) among "
     f"masters than at {html.escape(LL)}. Medians across groups: {md_m:.1f} vs {md_l:.1f} expected-score pts.",
     "모든 계열에서 차이가 나타나요.",
     f"두 DB 모두 데이터가 충분한 그룹 {n}개 중 {gt:.0%}에서, 평균 레이팅을 보정한 평가 1폰의 가치가 {html.escape(LLK)}보다 마스터에서 더 커요. "
     f"그룹별 중앙값은 {md_m:.1f}%p 대 {md_l:.1f}%p예요."),
    ("At 2000+ the effect is small but usually real.",
     f"In {sig_l} of {n} groups the rating-adjusted effect is more than two standard errors above zero, mostly 1–3 pts.",
     "2000+에서도 효과는 작지만 대체로 있어요.",
     f"그룹 {n}개 중 {sig_l}개에서 평균 레이팅 보정 효과가 표준오차의 2배 이상 0보다 커요. 크기는 대부분 1–3%p예요."),
    ("Eval matters more a few moves into the opening.",
     f"The median effect rises from groups starting at ply 1–2 into the middle of the opening (masters peak at ply {pk_m}, "
     f"2000+ at ply {pk_l}) and eases for the deepest named lines.",
     "오프닝 몇 수에 걸쳐 평가의 영향이 커져요.",
     f"효과의 중앙값은 1–2반수에서 시작하는 그룹부터 오프닝 중반으로 갈수록 커져요 (마스터는 {pk_m}반수, 2000+는 {pk_l}반수에서 최대). "
     "가장 깊은 라인에서는 다시 줄어요."),
    ("Families rank only loosely alike.",
     f"A family where eval matters more for masters is only slightly more likely to be one where it matters more at 2000+ (correlation {corr:.2f}).",
     "계열 순위는 두 레벨이 크게 일치하지 않아요.",
     f"마스터에서 평가가 중요한 계열이 2000+에서도 중요할 가능성은 조금 높을 뿐이에요 (상관 {corr:.2f})."),
    ("Where eval matters most at 2000+:", lst(top_l) + ".", "2000+에서 평가가 가장 중요한 계열 (마스터 vs 2000+):", lst(top_l) + "."),
    ("Largest gap:", lst(gap) + ".", "두 레벨 차이가 가장 큰 계열:", lst(gap) + "."),
]
findings = "<ul>" + "".join(f"<li>{T(f'<b>{a}</b> {b}', f'<b>{c}</b> {d}')}</li>" for a, b, c, d in items) + "</ul>"
findings += '<p class="sub">' + T(
    "Groups are the subtrees under named positions of the Lichess opening book; the group order is the ply at which the named position "
    "arises, and groups nest (Najdorf ⊂ Sicilian ⊂ King's Pawn Game). Effects: within-position regression of score on eval vs. "
    "alternatives, games-weighted, controlling for the players' average rating; ± standard errors clustered by sub-line. "
    "A group is estimated with ≥ 200 moves in ≥ 30 positions. Opening names are kept in English, as on Lichess.",
    "그룹은 리체스 오프닝 북에서 이름이 붙은 포지션 아래의 하위 트리예요. 그룹 차수는 그 포지션이 나오는 반수이고, 그룹은 겹겹이 포함돼요 "
    "(나이도프 ⊂ 시실리안 ⊂ King's Pawn Game). 효과는 같은 포지션 안에서 득점을 대안 대비 평가에 회귀한 기울기로, 판수로 가중하고 "
    "선수 평균 레이팅을 통제했어요. ± 뒤는 하위 라인 단위로 묶은 표준오차예요. 수 200개, 포지션 30개 이상일 때만 추정했어요. "
    "오프닝 이름은 리체스 표기 그대로 영어로 두었어요.") + "</p>"

CSS = I18N_CSS + UNITS_CSS + THEME_CSS + """
td{white-space:nowrap;font-family:ui-monospace,"SF Mono",Menlo,monospace}td:nth-child(3){font-family:inherit;white-space:normal}
td b{color:#fff}.ln{color:var(--mut);font-size:11.5px}.l{color:var(--s2)}
.ord{display:inline-block;min-width:24px;text-align:center;border-radius:6px;background:#232838;color:#c9cfdc;font-size:11px;font-weight:700;padding:2px 5px}
.ord.ow{background:#ecebe6;color:#15171c}.ord.ob{background:#050608;color:#e7e9ef;box-shadow:inset 0 0 0 1px #3a4050}
.tg{cursor:pointer;color:var(--acc);width:14px;user-select:none}tr[hidden]{display:none}
.key{font-size:12px;color:var(--mut);margin:4px 0 8px}.key b{color:var(--s1)}.key .l{font-weight:700}
td.sig div{display:flex;gap:4px;min-height:21px;align-items:center}.scroll{overflow-x:auto}.card.scroll{overflow:visible}
th{position:sticky;top:0;z-index:5}
#gw[data-ds="m"] [data-ds="l"],#gw[data-ds="l"] [data-ds="m"]{display:none!important}
#gw[data-ds="l"] td:not(.nm):not(:first-child):not(:nth-child(2)){color:#f4c3a3}
td.sig>span{display:flex;gap:4px;min-height:21px;align-items:center}
.ctl{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;margin:10px 0}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:9px;overflow:hidden;background:var(--panel)}
.seg button{font:650 12.5px/1 inherit;font-family:inherit;border:0;background:transparent;color:var(--mut);padding:8px 14px;cursor:pointer}
.seg button+button{border-left:1px solid var(--line)}
.seg button.on[data-ds="m"]{background:var(--s1);color:#fff}.seg button.on[data-ds="l"]{background:var(--s2);color:#fff}
.fl{display:flex;flex-wrap:wrap;gap:6px;align-items:center}.fl .lab{font-size:12px;color:var(--mut);margin-right:2px}
.fl button{border:1px solid transparent;border-radius:999px;padding:0;background:none;cursor:pointer;opacity:.55;transition:opacity .1s}
.fl button:hover{opacity:.85}.fl button.on{opacity:1;border-color:currentColor;box-shadow:0 0 0 1px currentColor}
.fl button .chip{cursor:pointer}.fl button .tip{display:none!important}.fl .n{font-weight:500;opacity:.8;margin-left:3px;font-size:11px}
.fl .clr{opacity:1;color:var(--mut);font-size:12px;padding:3px 9px;border:1px solid var(--line)}.fl .clr[hidden]{display:none}
#cnt{font-size:12px;color:var(--mut)}
td.nm{cursor:pointer}td.nm:hover b{color:var(--acc)}tr.sel td{background:#1f2636}
#bp{position:fixed;right:18px;top:70px;width:318px;z-index:60;background:#12151d;border:1px solid #333a49;border-radius:12px;padding:14px 14px 12px;
 box-shadow:0 12px 40px rgba(0,0,0,.55);font-size:12.5px;max-height:calc(100vh - 90px);overflow:auto}
#bp .x{position:absolute;right:10px;top:8px;background:none;border:0;color:var(--mut);font-size:15px;cursor:pointer}
#bp .bt{font-weight:750;color:#fff;padding-right:22px;line-height:1.35}#bp .bl{font:11px ui-monospace,Menlo,monospace;color:var(--mut);margin:3px 0 10px}
#bp .bw{display:flex;gap:6px}#bp .board{display:grid;grid-template-columns:repeat(8,1fr);width:272px;height:272px;border-radius:4px;overflow:hidden}
#bp .sq{position:relative;display:grid;place-items:center;font-size:27px;line-height:1;user-select:none}
#bp .sq.l{background:#f0d9b5}#bp .sq.d{background:#b58863}#bp .sq.hl.l{background:#cdd26a}#bp .sq.hl.d{background:#aaa23a}
#bp .pw{color:#fff;text-shadow:0 0 1px #000,0 0 1px #000,0 1px 2px rgba(0,0,0,.6)}#bp .pb{color:#111;text-shadow:0 0 1px rgba(255,255,255,.35)}
#bp .cf,#bp .cr{position:absolute;font:600 8.5px/1 -apple-system,sans-serif;opacity:.75}#bp .cf{right:2px;bottom:2px}#bp .cr{left:2px;top:2px}
#bp .sq.l .cf,#bp .sq.l .cr{color:#b58863}#bp .sq.d .cf,#bp .sq.d .cr{color:#f0d9b5}
#bp .evbar{position:relative;width:16px;height:272px;background:#2b2f3a;border-radius:3px;overflow:hidden}
#bp .evbar i{position:absolute;left:0;right:0;bottom:0;background:#ecebe6;transition:height .2s}
#bp .bev{margin:10px 0 6px;font-size:13px}#bp .bev b{font-size:17px;color:#fff;margin-right:6px}
#bp .bpv{display:flex;flex-wrap:wrap;gap:4px;margin:4px 0 8px}#bp .bpv>span:not(.lab){background:#1c202b;border:1px solid #2a2f3a;border-radius:6px;padding:2px 7px;font:11.5px ui-monospace,Menlo,monospace}
#bp .bpv .lab{padding:3px 4px 3px 0;color:var(--mut);font-size:11.5px}
#bp .bwdb{color:var(--mut);margin-bottom:8px}#bp .bwdb .bar{width:100%;height:8px;display:flex;margin-top:4px}
#bp .li{font-size:12px}
.seg.vw{margin-left:auto}.seg.vw button.on{background:var(--acc);color:#fff}
#gw[data-vw="basic"] .cd,#gw[data-vw="detail"] .cb{display:none}
.wdb{font-size:11px;color:var(--mut);margin-left:4px}td.cb .bar{width:80px}
td.sig .chip .tip{left:auto;right:0}
td.nm{min-width:330px;white-space:normal}td.nm .ln{font-size:11px}main{max-width:1400px}
.shp{display:inline-flex;align-items:center;gap:6px}.shp i{display:inline-block;width:44px;height:6px;border-radius:3px;
 background:linear-gradient(90deg,var(--hot) calc(var(--v)*1%),#2a2f3a 0)}.fl button:disabled{opacity:.25;cursor:default}
#gw.flat td.nm{padding-left:8px!important}#gw.flat .tg{visibility:hidden}
"""
BOARD_JS = r"""
(function(){
  const bp = document.getElementById('bp'), tt = (en, ko) => `<span data-l="en">${en}</span><span data-l="ko">${ko}</span>`;
  const G = {k:'♚',q:'♛',r:'♜',b:'♝',n:'♞',p:'♟\uFE0E'};
  const wc = e => 50 + 50 * (2 / (1 + Math.exp(-0.368208 * e)) - 1);
  let cur = null;
  function draw(r) {
    const [place, turn] = r.dataset.fen.split(' '), lm = r.dataset.lm || '';
    const hl = new Set([lm.slice(0, 2), lm.slice(2, 4)]);
    let html = '', rank = 8;
    for (const row of place.split('/')) {
      let file = 0;
      for (const ch of row) {
        if (/\d/.test(ch)) { for (let i = 0; i < +ch; i++) html += sq(file++, rank, ''); }
        else html += sq(file++, rank, ch);
      }
      rank--;
    }
    function sq(f, rk, ch) {
      const name = 'abcdefgh'[f] + rk, light = (f + rk) % 2 === 1;
      const pc = ch ? `<span class="${ch === ch.toUpperCase() ? 'pw' : 'pb'}">${G[ch.toLowerCase()]}</span>` : '';
      return `<div class="sq ${light ? 'l' : 'd'}${hl.has(name) ? ' hl' : ''}">${pc}${rk === 1 ? `<span class="cf">${'abcdefgh'[f]}</span>` : ''}${f === 0 ? `<span class="cr">${rk}</span>` : ''}</div>`;
    }
    bp.querySelector('.board').innerHTML = html;
    const nm = r.querySelector('td.nm');
    bp.querySelector('.bt').innerHTML = nm.querySelector('b').innerHTML;
    bp.querySelector('.bl').textContent = nm.querySelector('.ln').textContent;
    const ev = r.dataset.ev === '' ? null : +r.dataset.ev;
    bp.querySelector('.evbar i').style.height = (ev == null ? 50 : wc(ev)) + '%';
    const side = turn === 'w' ? tt('White to move', '백 차례') : tt('Black to move', '흑 차례');
    const lean = ev == null ? '' : Math.abs(ev) < 0.25 ? tt('about equal', '균형') : ev > 0 ? tt('White is better', '백 유리') : tt('Black is better', '흑 유리');
    bp.querySelector('.bev').innerHTML = (ev == null ? tt('no eval', '평가 없음') : `<b>${ev > 0 ? '+' : ''}${ev.toFixed(2)}</b>${lean}`) +
      ` <span style="color:var(--mut)">· ${side} · Stockfish 19 d18</span>`;
    const pv = r.dataset.pv ? r.dataset.pv.split('|') : [];
    bp.querySelector('.bpv').innerHTML = pv.length ? `<span class="lab">${tt('Engine top moves', '엔진 추천 수')}</span>` + pv.map(x => `<span>${x}</span>`).join('') :
      `<span class="lab">${tt('Top moves: only for positions both databases share', '엔진 추천 수는 두 DB 공통 포지션에만 있어요')}</span>`;
    const ds = document.getElementById('gw').dataset.ds, w = (ds === 'm' ? r.dataset.wm : r.dataset.wl);
    if (w) {
      const [a, d, b, n] = w.split(',').map(Number);
      bp.querySelector('.bwdb').innerHTML = `${ds === 'm' ? tt('Masters', '마스터') : tt('Lichess 2000+', '리체스 2000+')} · ${n.toLocaleString()} ${tt('games', '판')}: ` +
        `${tt('White', '백 승')} ${Math.round(a * 100)}% · ${tt('draw', '무')} ${Math.round(d * 100)}% · ${tt('Black', '흑 승')} ${Math.round(b * 100)}%` +
        `<span class="bar"><i style="width:${a * 100}%;background:var(--w)"></i><i style="width:${d * 100}%;background:var(--d)"></i><i style="width:${b * 100}%;background:var(--b)"></i></span>`;
    } else bp.querySelector('.bwdb').innerHTML = '';
    bp.querySelector('.li').href = 'https://lichess.org/analysis/standard/' + r.dataset.fen.replace(/ /g, '_');
  }
  function open(r) {
    if (cur) cur.classList.remove('sel');
    cur = r; r.classList.add('sel'); draw(r); bp.hidden = false;
  }
  document.querySelectorAll('tr[data-id] td.nm').forEach(td => td.addEventListener('click', () => open(td.parentElement)));
  bp.querySelector('.x').onclick = () => { bp.hidden = true; if (cur) cur.classList.remove('sel'); cur = null; };
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !bp.hidden) bp.querySelector('.x').click(); });
  document.querySelectorAll('.seg button[data-ds]').forEach(b => b.addEventListener('click', () => { if (cur && !bp.hidden) draw(cur); }));
})();
"""

JS = """
const rows = [...document.querySelectorAll('tr[data-id]')];
const byId = rows.map(r => r), kidsOf = {};
rows.forEach(r => (kidsOf[r.dataset.parent] = kidsOf[r.dataset.parent] || []).push(r));
const initial = rows.map(r => [r.hidden, r.dataset.open]);
function setOpen(r, open) {
  if (!r.dataset.has) return;
  if (open) r.dataset.open = 1; else delete r.dataset.open;
  r.querySelector('.tg').textContent = open ? '▾' : '▸';
}
function hideBelow(id) {                     // collapse: hide every descendant and reset their state
  (kidsOf[id] || []).forEach(k => { k.hidden = true; setOpen(k, false); hideBelow(k.dataset.id); });
}
function toggle(r) {
  if (!r.dataset.has) return;
  if (r.dataset.open) { setOpen(r, false); hideBelow(r.dataset.id); }
  else { setOpen(r, true); (kidsOf[r.dataset.id] || []).forEach(k => k.hidden = false); }
}
rows.forEach(r => { const t = r.querySelector('.tg'); if (r.dataset.has) t.onclick = () => toggle(r); });
const gw = document.getElementById('gw'), q = document.getElementById('q'), cnt = document.getElementById('cnt');
const fbtn = [...document.querySelectorAll('.fl button[data-f]')], clr = document.querySelector('.fl .clr');
const sel = new Set();
const ds = () => gw.dataset.ds;
const sigs = r => (ds() === 'm' ? r.dataset.sm : r.dataset.sl).split(' ').filter(Boolean);
function counts() {                          // how many groups carry each signal in the chosen database
  fbtn.forEach(b => { const f = b.dataset.f;
    const n = rows.filter(r => sigs(r).includes(f)).length;
    b.querySelector('.n').textContent = n; b.disabled = !n && !sel.has(f); });
}
function apply() {
  const t = q.value.trim().toLowerCase();
  clr.hidden = !sel.size;
  gw.classList.toggle('flat', sel.size > 0);
  if (sel.size) {                            // signal filter: a flat list of the groups whose entering move has a chosen signal
    let n = 0;
    rows.forEach(r => { const ok = sigs(r).some(f => sel.has(f)) && (!t || r.querySelector('td.nm').textContent.toLowerCase().includes(t));
      r.hidden = !ok; n += ok; });
    cnt.innerHTML = `<span data-l="en">${n} group${n === 1 ? '' : 's'}</span><span data-l="ko">${n}개 그룹</span>`;
    return;
  }
  cnt.textContent = '';
  if (!t) { rows.forEach((r, i) => { r.hidden = initial[i][0]; setOpen(r, !!initial[i][1]); }); return; }
  rows.forEach(r => { r.hidden = true; setOpen(r, false); });
  rows.forEach(r => {
    if (!r.querySelector('td.nm').textContent.toLowerCase().includes(t)) return;
    r.hidden = false;
    let p = byId[+r.dataset.parent];        // reveal and open every ancestor of a match
    while (p) { p.hidden = false; setOpen(p, true); p = byId[+p.dataset.parent]; }
  });
}
function setDs(d, save) {
  gw.dataset.ds = d;
  document.querySelectorAll('.seg button[data-ds]').forEach(b => b.classList.toggle('on', b.dataset.ds === d));
  if (save) { try { localStorage.setItem('opening-study-ds', d); } catch (e) {} }
  counts(); apply();
}
document.querySelectorAll('.seg button[data-ds]').forEach(b => b.onclick = () => setDs(b.dataset.ds, true));
fbtn.forEach(b => b.onclick = () => { const f = b.dataset.f;
  sel.has(f) ? sel.delete(f) : sel.add(f); b.classList.toggle('on', sel.has(f)); apply(); });
clr.onclick = () => { sel.clear(); fbtn.forEach(b => b.classList.remove('on')); apply(); };
q.addEventListener('input', apply);
let d0 = 'm'; try { const v = localStorage.getItem('opening-study-ds'); if (v === 'l') d0 = 'l'; } catch (e) {}
setDs(d0, false);
function setVw(v, save) {
  gw.dataset.vw = v;
  document.querySelectorAll('.seg.vw button').forEach(b => b.classList.toggle('on', b.dataset.vw === v));
  if (save) { try { localStorage.setItem('opening-study-vw', v); } catch (e) {} }
}
document.querySelectorAll('.seg.vw button').forEach(b => b.onclick = () => setVw(b.dataset.vw, true));
let v0 = 'basic'; try { if (localStorage.getItem('opening-study-vw') === 'detail') v0 = 'detail'; } catch (e) {}
setVw(v0, false);"""
PRESENT = {f for ln, (fl, _) in SIG.items() if keep.get(ln) for s_ in ("m", "l") for f in fl[s_]}   # signals shown in either database
MAXLV = max([int(f.split(":")[1]) for f in PRESENT if ":" in f] or [1])
FILTERS = "".join(f'<button data-f="{f}">{flag_chip(f).replace("<span class=" + chr(34) + "tip", "<span class=" + chr(34) + "n" + chr(34) + "></span><span class=" + chr(34) + "tip", 1)}</button>'
                  for f in ("sharp", "out:1", "out:2", "out:3", "under:1", "under:2", "under:3", "pop", "neg", "tr") if f in PRESENT)
t_en, t_ko = f"Opening groups: {LM} vs {LL}", f"오프닝 그룹: {LMK} vs {LLK}"
DEF_EN = ("In the same position, how often players pick the better of two moves whose evals differ by 0.3 pawn: 50% means eval makes no difference, "
          "100% means they always pick the better one. From a choice model fitted over the group's positions, each position counted once.")
DEF_KO = ("같은 포지션에서 평가가 0.3폰 차이 나는 두 수 중 좋은 쪽을 고르는 비율이에요. 50%면 평가가 선택에 영향을 주지 않고, 100%면 항상 좋은 수를 골라요. "
          "그룹 안 포지션들에 맞춘 선택 모형으로 계산했고, 포지션마다 한 번씩 셌어요.")
HINTS = {   # header -> (EN, KO) hover explanation
    "Share of games": ("Share of all games in the database that reach the group's position (any move order).",
                       "DB 전체 대국 중 이 그룹의 포지션에 도달한 비율이에요 (수순 무관)."),
    "Games": ("Games that reach the group's position, transpositions included.", "그룹의 포지션에 도달한 대국 수예요 (전치 포함)."),
    "Pick rate": ("How often the entering move is chosen in the position just before it.", "직전 포지션에서 그룹으로 들어가는 수를 둔 비율이에요."),
    "Eval<br>(White's view)": ("Stockfish 19, depth 18, in pawns; + favours White.", "Stockfish 19, 깊이 18, 폰 단위예요. +면 백이 유리해요."),
    "White win · draw · Black win": ("Results of the games that reach the position.", "그 포지션에 도달한 대국의 결과예요."),
    "Avg rating": ("Average rating of the players in those games.", "그 대국들의 평균 레이팅이에요."),
    "Pts per pawn": ("Inside the group's positions, how many expected-score points a move gains per pawn of eval over the alternatives (± standard error).",
                     "그룹 안 포지션에서, 다른 후보 수보다 평가가 1폰 좋은 수가 기대득점을 몇 %p 더 얻는지예요 (± 표준오차)."),
    "Pts per pawn,<br>rating-adjusted": ("The same, after adjustment for the average rating of the players who chose each move.",
                                             "같은 값을, 각 수를 선택한 선수들의 평균 레이팅을 보정해서 구한 거예요."),
    "Engine-following<br>(0.3-pawn gap)": (DEF_EN, DEF_KO),
    "Sharpness<br>(0–100)": ("Rank of the group (0 calmest, 100 sharpest) by average eval loss and decisive games vs expected.",
                             "평균 평가 손실과 예측 대비 결판률로 매긴 그룹 순위예요 (0 가장 차분, 100 가장 날카로움)."),
    "Avg loss<br>(cp per move)": ("Average eval the side to move gives away with the moves actually played, centipawns.",
                                  "실제로 둔 수로 두는 쪽이 평균적으로 잃는 평가예요 (센티폰)."),
    "Decisive vs<br>expected (pts)": ("Decisive games compared with positions of the same strength, eval and depth; + = fewer draws.",
                                      "실력·평가·깊이가 같은 포지션과 비교한 결판률이에요. +면 비김이 적어요."),
    "Only-move<br>positions": ("Share of the group's positions where only one move stays within 0.3 pawn of the best (Stockfish MultiPV).",
                               "그룹 포지션 중 최선에서 0.3폰 이내인 수가 하나뿐인 비율이에요 (Stockfish MultiPV)."),
    "Moves": ("Candidate moves in the group's positions used by the regressions.", "회귀분석에 쓰인, 그룹 포지션들의 후보 수 개수예요."),
}


def _h(en, ko):
    if en in HINTS:
        return hint(T(en, ko), T(*HINTS[en]))
    return T(en, ko)


th = lambda en, ko: f"<th>{_h(en, ko)}</th>"
thb = lambda en, ko: f'<th class="cb">{_h(en, ko)}</th>'
thd = lambda en, ko: f'<th class="cd">{_h(en, ko)}</th>'
doc = f"""<!DOCTYPE html><html {html_attrs(t_en, t_ko)}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(t_en)}</title><style>{CSS}</style></head><body><script>{I18N_JS}</script>{SWITCH}
<header><h1>{T(html.escape(t_en), html.escape(t_ko))}</h1>
<div class="sub">{T("How much a pawn of opening eval is worth, family by family, using the named lines of the Lichess opening book as nested groups.",
"리체스 오프닝 북의 이름 붙은 라인을 겹겹이 포함되는 그룹으로 삼아, 오프닝 평가 1폰의 가치를 계열별로 비교했어요.")}</div></header>
<main><h2>{T("All groups", "전체 그룹")}</h2>
<div class="card">{flag_legend(DATASETS[OTHER]["min_games"], MAXLV, sharp=True)}<p class="sub" style="margin:8px 0 0">{T(
"Arrows, Hot / Cold and merge belong to the move that enters each group (e.g. 1...c5 for the Sicilian Defense); ⚡ belongs to the whole group. All are computed separately in each database; popularity signals use each database's game threshold (Masters 100). "
"Groups marked <span class='tag-ob'>out of book</span> start where play leaves the Lichess opening book: they carry the nearest named line's name plus the move that left it, and later moves stay in that group. "
f"A group is listed when it has an eval-effect estimate or at least {SH_MIN_POS} positions in either database.",
"화살표, Hot / Cold, 전환률은 각 그룹으로 들어가는 수(예: 시실리안 디펜스의 1...c5)의 신호이고, ⚡는 그룹 전체의 신호예요. 모두 DB마다 따로 계산했고, 인기 신호의 최소 판수는 DB별 기준을 따라요(마스터 100판). "
"<span class='tag-ob'>이론 벗어남</span> 표시가 붙은 그룹은 리체스 오프닝 북에서 벗어난 지점부터 시작해요. 가장 가까운 이름 붙은 라인의 이름 뒤에 북에서 벗어나게 한 수를 붙여 부르고, 그 뒤의 수는 모두 같은 그룹에 들어가요. "
f"평가 효과를 추정할 수 있거나 어느 한 DB에서 포지션이 {SH_MIN_POS}개 이상인 그룹만 표에 실었어요.")}</p></div>
<div class="ctl"><div class="seg" role="group"><button data-ds="m">{T(html.escape(LM), html.escape(LMK))}</button><button data-ds="l">{T(html.escape(LL), html.escape(LLK))}</button></div>
<input id="q" placeholder="Najdorf, Caro-Kann, c4 e5 …" data-ph-en="Najdorf, Caro-Kann, c4 e5 …" data-ph-ko="예: Najdorf, Caro-Kann, c4 e5">
<div class="seg vw" role="group"><button data-vw="basic">{T("Basic data", "기본 분석")}</button><button data-vw="detail">{T("Detailed analysis", "상세 분석")}</button></div></div>
<div class="ctl"><div class="fl"><span class="lab">{T("Gather by signal", "신호로 모아 보기")}</span>{FILTERS}
<button class="clr" hidden>{T("Clear", "해제")}</button></div><span id="cnt"></span></div>
<div class="key">{T("Order = the ply of the move that enters the group: a white badge is White's move, a black badge Black's (signals are from that side's view). Pick a database on the left and a view on the right (basic data: the raw numbers the analysis uses; detailed analysis: the regression results); click a group's name to see its position on a board with the engine eval; ▸ opens sub-groups, the box filters by name or move, and the signal buttons gather every group that carries any of the chosen signals (in the chosen database).",
"차수는 그룹으로 들어가는 수의 반수예요. 흰색 배지는 백이 둔 수, 검은색 배지는 흑이 둔 수이고, 신호도 그 쪽 기준이에요. 왼쪽에서 DB를, 오른쪽에서 보기를 고르세요 (기본 분석: 분석에 쓴 기초 데이터, 상세 분석: 회귀분석 결과). 그룹 이름을 누르면 그 포지션의 보드와 엔진 평가가 떠요. ▸를 누르면 하위 그룹이 열리고, 입력창은 이름이나 수순으로 거르며, 신호 버튼을 누르면 선택한 DB에서 그 신호(여러 개면 그중 하나라도)가 붙은 그룹만 모아 보여줘요.")}</div>
<div class="card scroll" style="padding:0" id="gw" data-ds="m" data-vw="basic"><table><thead><tr><th></th>{th("Order", "차수")}{th("Group", "그룹")}{th("Share of games", "대국 비중")}
{thb("Games", "판수")}{thb("Pick rate", "선택률")}{thb("Eval<br>(White's view)", "엔진 평가<br>(백 기준)")}{thb("White win · draw · Black win", "백 승 · 무 · 흑 승")}{thb("Avg rating", "평균 레이팅")}
{thd("Pts per pawn", "1폰당 %p")}{thd("Pts per pawn,<br>rating-adjusted", "1폰당 %p<br>(평균 레이팅 보정)")}{thd("Engine-following<br>(0.3-pawn gap)", "엔진 추종도<br>(0.3폰 차)")}{thd("Sharpness<br>(0–100)", "날카로움<br>(0–100)")}{thd("Avg loss<br>(cp per move)", "평균 손실<br>(수당 cp)")}{thd("Decisive vs<br>expected (pts)", "예측 대비<br>결판 (%p)")}{thd("Only-move<br>positions", "외길<br>포지션")}{thd("Moves", "수")}{th("Signals", "신호")}</tr></thead>{table}</table></div>

<h2>{T("Findings", "결과")}</h2><div class="card">{units_block()}{findings}</div>
<div class="card">{fig_html}</div>
<h2>{T("Sharpness", "날카로움")}</h2><div class="card">{sharp_html}</div>
<div class="card">{sharp_fig}</div>{f'<div class="card">{trap_html}</div>' if trap_html else ""}
</main>
<aside id="bp" hidden><button class="x" aria-label="close">✕</button><div class="bt"></div><div class="bl"></div>
<div class="bw"><div class="evbar"><i></i><span></span></div><div class="board"></div></div>
<div class="bev"></div><div class="bpv"></div><div class="bwdb"></div><a class="li" target="_blank" rel="noopener">{T("Open in Lichess analysis ↗", "리체스 분석판에서 열기 ↗")}</a></aside>
<script>{JS}{BOARD_JS}</script></body></html>"""
out = ROOT / "out" / "report_groups.html"
open(out, "w", encoding="utf-8").write(doc)
print(out, f"{len(doc)/1e6:.1f} MB")
