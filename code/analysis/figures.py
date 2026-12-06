"""Figures for the regression study -> analysis/out/fig_<dataset>.png and fig_<dataset>_ko.png"""
import json
import os
import sys

import matplotlib.pyplot as plt
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import D, NAME, P  # noqa: E402
from i18n import figure, tr  # noqa: E402

A = json.load(open(P["model_a"]))
b = pd.read_csv(P["a2_bins"])
e = pd.read_csv(P["a4_emp"])
ph = A["A3_phase"]
INK, C1, C2, GRID = "#e7e9ef", "#4f8ff7", "#f08a4b", "#2a2f3a"


def draw(lang):
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.4))
    a = ax[0]
    a.axhline(0, color=GRID, lw=1); a.axvline(0, color=GRID, lw=1)
    a.scatter(b["ev_dev"], b["score_dev"] * 100, s=(b["games"] / b["games"].max()) ** .5 * 400 + 12, color=C1, alpha=.8, zorder=3)
    x = pd.Series([-0.7, 0.6]); s = A["A1_games_weighted"]["params"]["evc_w"]
    a.plot(x, x * s * 100, color=C1, lw=1.2, ls="--",
           label=tr(lang, f"slope {s*100:.1f} pts per pawn", f"기울기: 1폰당 {s*100:.1f}%p"))
    a.set_xlabel(tr(lang, "eval vs. alternatives (pawns, mover POV)", "대안 대비 평가 (폰, 두는 쪽 기준)"))
    a.set_ylabel(tr(lang, "expected score vs. position average (pts)", "포지션 평균 대비 기대득점 (%p)"))
    a.set_title(tr(lang, "Better engine moves score better", "엔진 평가가 좋은 수가 더 득점한다"), loc="left", color=INK)
    a.legend(frameon=False)
    a = ax[1]
    a.plot(e["ev"], e["S"] * 100, color=C1, marker="o", ms=3, lw=2, label=tr(lang, "expected score", "기대 득점"))
    a.plot(e["ev"], e["draw"] * 100, color=C2, marker="o", ms=3, lw=2, label=tr(lang, "draw rate", "무승부율"))
    a.axhline(50, color=GRID, lw=1); a.axvline(0, color=GRID, lw=1)
    a.set_xlabel(tr(lang, "eval after the move (pawns, mover POV)", "수를 둔 뒤 평가 (폰, 두는 쪽 기준)")); a.set_ylabel("%")
    a.set_title(tr(lang, f"Eval to result ({D['label']})", f"평가와 결과 ({D['label_ko']})"), loc="left", color=INK)
    a.legend(frameon=False)
    a = ax[2]
    names = list(ph)
    lab = [tr(lang, k, k.replace("ply ", "") + "반수") for k in names]
    vals = [ph[k]["slope"] * 100 for k in names]; ses = [ph[k]["se"] * 196 for k in names]
    a.bar(lab, vals, yerr=ses, color=C1, alpha=.85, capsize=3)
    a.set_ylabel(tr(lang, "expected-score pts per pawn", "1폰당 기대득점 (%p)"))
    a.set_title(tr(lang, "Eval matters more later in the game", "수순이 깊을수록 평가가 결과에 더 크게 작용"), loc="left", color=INK)
    for i, v in enumerate(vals):
        a.text(i, v + ses[i] + 0.3, f"{v:.1f}", ha="center", color=INK, fontsize=9)
    fig.tight_layout()
    return fig


figure(draw, P["fig"])
print(P["fig"])
