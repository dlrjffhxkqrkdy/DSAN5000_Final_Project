"""Bundle all reports into one self-contained web page: ../out/opening_study.html
Each report becomes a tab; a tab's content is only loaded when it is first opened, so the page opens quickly.
An EN / KR switch at the top right changes the language of the page and of every tab.
Run after run_all.sh (masters, lichess_nb, lichess), matched.py, compare.py, groups.py and groups_report.py."""
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import OUT, ROOT  # noqa: E402
from i18n import CSS as I18N_CSS, JS as I18N_JS, SWITCH, T, TB, UNITS_CSS, elo, html_attrs, units_block  # noqa: E402
from theme import CSS as THEME_CSS, flag_legend  # noqa: E402

R = ROOT / "out"
TABS = [  # (id, label en, label ko, file, group)
    ("groups", "Opening groups", "오프닝 그룹", "report_groups.html", "main"),
    ("compare", "Masters vs 2000+", "마스터 vs 2000+", "report_compare_lichess_nb.html", "main"),
    ("masters", "Masters", "마스터", "report_masters.html", "main"),
    ("lichess_nb", "Lichess 2000+", "리체스 2000+", "report_lichess_nb.html", "main"),
    ("ref_compare", "Compare (with bullet)", "비교 (불릿 포함)", "report_compare_lichess.html", "ref"),
    ("ref_lichess", "Lichess 2000+ (with bullet)", "리체스 2000+ (불릿 포함)", "report_lichess.html", "ref"),
]
TABS = [t for t in TABS if (R / t[3]).exists()]

# ---------------- overview tab ----------------
thr = json.load(open(R / "lichess_nobullet_thresholds.json"))
mt = json.load(open(OUT / "matched_lichess_nb.json"))
A = {n: json.load(open(OUT / f"{n}_model_a.json")) for n in ("masters", "lichess_nb")}
m, o = mt["masters_shared"], mt["lichess_nb_shared"]
am, ao = A["masters"]["A1_games_weighted"]["params"]["evc_w"] * 100, A["lichess_nb"]["A1_games_weighted"]["params"]["evc_w"] * 100
data_rows = [
    (T("Masters", "마스터"), T("Lichess masters database (OTB, FIDE 2200+)", "리체스 마스터 DB (오프라인 대국, FIDE 2200+)"),
     "1952–2026", "2,997,412", "100 / 10", T("Main", "주 분석")),
    (T("Lichess 2000+", "리체스 2000+"),
     T("Lichess games, rating buckets 2000, 2200, 2500+; blitz, rapid, classical", "리체스 대국, 레이팅 구간 2000·2200·2500+, 블리츠·래피드·클래시컬"),
     "2013-01 – 2026-12", f"{thr['games']:,}", f"{thr['min_games']:,} / {thr['min_move_games']:,}", T("Main", "주 분석")),
    (T("Lichess 2000+ (with bullet)", "리체스 2000+ (불릿 포함)"), T("Same, plus bullet games", "같은 조건에 불릿 대국까지 포함"),
     "2013-01 – 2026-12", "1,382,326,695", "46,000 / 4,600", T("Reference", "참고")),
]
heads = [T("Dataset", "데이터"), T("Source", "출처"), T("Period", "기간"), T("Games", "판수"),
         T("Min. games (position / move)", "최소 판수 (포지션 / 수)"), T("Role", "용도")]
data_tbl = "<table><tr>" + "".join(f"<th>{h}</th>" for h in heads) + "</tr>" + \
    "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in data_rows) + "</table>"


def dl(items):
    return "<dl>" + "".join(f"<dt>{T(a, c)}</dt><dd>{T(b, d)}</dd>" for a, b, c, d in items) + "</dl>"


measures = dl([
    ("Pick rate / merged pick rate",
     "Share of the position's games that played the move; the merged rate credits move orders that transpose into the same positions within 8 plies.",
     "채택률 / 합산 채택률", "그 포지션의 대국 중 이 수를 둔 비율이에요. 합산 채택률은 8반수 안에 같은 포지션으로 합류하는 수순들을 합쳐서 계산해요."),
    ("Eval vs. alternatives", "Engine eval of the move minus the pick-weighted average of the other candidates (pawns).",
     "대안 대비 평가", "이 수의 엔진 평가에서 다른 후보 수들의 채택률 가중 평균을 뺀 값이에요 (폰 단위)."),
    ("Practical surplus", "Score above or below what the eval and the strength of the players who chose the move predict, shrunk toward zero for small samples.",
     "실전 초과득점", "엔진 평가와 그 수를 고른 선수들의 실력으로 예측한 것보다 실제로 얼마나 더(덜) 득점했는지예요. 표본이 작으면 0 쪽으로 보정해요."),
    ("Popularity surplus", "How much more or less often the move is chosen than its eval and player strength predict.",
     "인기 초과도", "평가와 선수 실력으로 예측한 것보다 이 수가 얼마나 더(덜) 자주 선택되는지예요."),
    ("Transposition", "Probability that the move's games merge into another move order's main line within 8 plies.",
     "전치", "이 수를 둔 대국이 8반수 안에 다른 수순의 주류 라인으로 합류할 확률이에요."),
])
models = dl([
    ("A. Eval → results", "Within each position, score deviation regressed on eval deviation (position fixed effects, games-weighted, "
     "standard errors clustered by opening family), optionally adjusting for the average rating of the players who chose each move.",
     "A. 평가 → 결과", "포지션마다 득점 편차를 평가 편차에 회귀했어요 (포지션 고정효과, 판수 가중, 오프닝 계열 단위로 묶은 표준오차). "
     "필요하면 선수 레이팅도 통제해요."),
    ("B. Eval → choice", "Conditional logit of which move is chosen within a position.",
     "B. 평가 → 선택", "포지션 안에서 어떤 수가 선택되는지를 조건부 로짓으로 추정했어요."),
    ("Robustness", f"Both models re-estimated on the {mt['shared_positions']:,} positions present in both trees.",
     "강건성 확인", f"두 트리에 공통으로 있는 포지션 {mt['shared_positions']:,}개만으로 두 모형을 다시 추정했어요."),
    ("Opening groups", "The same models, family by family: named lines of the Lichess opening book form nested groups whose order is the ply where the line starts.",
     "오프닝 그룹", "같은 모형을 계열별로 추정했어요. 리체스 오프닝 북의 이름 붙은 라인이 겹겹이 포함되는 그룹이 되고, 그 라인이 시작되는 반수가 그룹 차수예요."),
])
go = lambda tab, en, ko: f'<a href="#{tab}" data-go="{tab}">{T(en, ko)}</a>'
headline = "<ul>" + "".join(f"<li>{x}</li>" for x in [
    T(f"One pawn of opening eval is worth {am:.1f} expected-score pts (≈ {elo(am):.0f} Elo) among masters and {ao:.1f} pts (≈ {elo(ao):.0f} Elo) at Lichess 2000+.",
      f"오프닝 평가 1폰은 마스터에서 기대득점 {am:.1f}%p(약 {elo(am):.0f} Elo), 리체스 2000+에서 {ao:.1f}%p(약 {elo(ao):.0f} Elo)의 가치가 있어요."),
    T(f"On identical positions, adjusted for the average rating of the players who chose each move: {m['A1_rating_ctrl']['evc'][0]} ±{m['A1_rating_ctrl']['evc'][1]} vs "
      f"{o['A1_rating_ctrl']['evc'][0]} ±{o['A1_rating_ctrl']['evc'][1]} pts (± is the standard error; ≈ {elo(m['A1_rating_ctrl']['evc'][0]):.0f} vs {elo(o['A1_rating_ctrl']['evc'][0]):.0f} Elo). In the matched Lichess 2000+ positions, higher engine evaluations had little association with score after adjusting for the average rating of the players who chose each move.",
      f"같은 포지션끼리 비교하고 각 수를 선택한 선수들의 평균 레이팅을 보정하면 {m['A1_rating_ctrl']['evc'][0]} ±{m['A1_rating_ctrl']['evc'][1]}%p 대 "
      f"{o['A1_rating_ctrl']['evc'][0]} ±{o['A1_rating_ctrl']['evc'][1]}%p예요(±는 표준오차, 약 {elo(m['A1_rating_ctrl']['evc'][0]):.0f} 대 {elo(o['A1_rating_ctrl']['evc'][0]):.0f} Elo). 같은 포지션의 리체스 2000+에서는 평균 레이팅을 보정하고 나면 엔진 평가와 득점의 관련이 거의 보이지 않아요."),
    T("Details are in the ", "자세한 내용은 ") + go("compare", "Masters vs 2000+", "마스터 vs 2000+") +
    T(" tab; the same comparison family by family is in ", " 탭에, 계열별 비교는 ") + go("groups", "Opening groups", "오프닝 그룹") + T(".", " 탭에 있어요."),
]) + "</ul>"

overview = f"""
<h1 class="ttl">{T("Opening Study: Masters vs Lichess 2000+", "오프닝 연구: 마스터 vs 리체스 2000+")}</h1>
<h2>{T("What this study does", "연구 개요")}</h2>
{TB("p", "For every opening position played often enough, each candidate move is described by three measurements from the mover's "
    "point of view: how often it is chosen, how the engine rates it against the alternatives, and how it actually scores. Instead of "
    "sorting moves into fixed tags, regression models relate these measurements to each other, and each move is characterised by how "
    "far it departs from what the models predict.",
    "충분히 자주 둔 오프닝 포지션마다, 후보 수 하나하나를 두는 쪽 기준의 세 가지로 측정했어요. 얼마나 자주 선택되는지, 엔진이 다른 수에 비해 "
    "어떻게 평가하는지, 실제로 얼마나 득점하는지예요. 수를 고정된 태그로 나누는 대신 회귀 모형으로 세 측정값의 관계를 추정하고, 각 수가 "
    "모형의 예측에서 얼마나 벗어나는지로 그 수를 설명해요.")}
<h2>{T("Headline", "핵심 결과")}</h2>{headline}{units_block()}
<h2>{T("Data", "데이터")}</h2><div class="scroll">{data_tbl}</div>
{TB("p", f"Positions are expanded breadth-first from the starting position. A position's moves are analysed only if the position "
    f"reaches the game threshold; Lichess thresholds are scaled to the size of the database ({thr['ratio']:.0f}× Masters), so both trees "
    "cover positions of similar relative popularity. Every position is evaluated with Stockfish 19 at depth 18.",
    "시작 포지션부터 너비 우선으로 탐색했어요. 판수 기준을 넘는 포지션에서만 다음 수를 분석했고, 리체스 기준은 DB 크기"
    f"(마스터의 {thr['ratio']:.0f}배)에 맞춰 조정해서 두 트리가 비슷한 상대 인기의 포지션을 다루도록 했어요. 모든 포지션은 Stockfish 19, 깊이 18로 평가했어요.",
    ' class="sub"')}
<h2>{T("Measurements per move", "수마다 계산한 지표")}</h2>{measures}
<h2>{T("Signals", "신호")}</h2><div class="card">{flag_legend(100)}</div>
<h2>{T("Models", "모형")}</h2>{models}
<h2>{T("How to use this page", "이 페이지 사용법")}</h2>
{TB("p", "The <b>Main</b> tabs are the comparison, the two datasets it is based on, and the family-by-family breakdown. The <b>Reference</b> "
    "tabs keep the earlier Lichess run that included bullet games. In the dataset tabs, type a line such as <code>e4 c5 Nf3 d6</code> "
    "into the box above the variation tree and press Enter to jump to it. Use EN / KR at the top right to switch language.",
    "<b>주 분석</b> 탭은 비교 결과, 그 바탕이 된 두 데이터, 계열별 분석이에요. <b>참고</b> 탭에는 불릿을 포함했던 이전 리체스 분석을 남겨 두었어요. "
    "데이터 탭에서는 변형 트리 위 입력창에 <code>e4 c5 Nf3 d6</code> 같은 수순을 넣고 엔터를 누르면 그 위치로 이동해요. "
    "오른쪽 위 EN / KR로 언어를 바꿀 수 있어요.")}
{TB("p", "Reproduce: <code>cd analysis; ./run_all.sh masters; ./run_all.sh lichess_nb; COMPARE=lichess_nb python3 matched.py; "
    "COMPARE=lichess_nb python3 compare.py; python3 groups.py; python3 groups_report.py; python3 build_combined.py</code>. "
    "Per-move data: <code>analysis/out/&lt;dataset&gt;_move_metrics.csv</code>.",
    "재현: <code>cd analysis; ./run_all.sh masters; ./run_all.sh lichess_nb; COMPARE=lichess_nb python3 matched.py; "
    "COMPARE=lichess_nb python3 compare.py; python3 groups.py; python3 groups_report.py; python3 build_combined.py</code>. "
    "수별 데이터: <code>analysis/out/&lt;dataset&gt;_move_metrics.csv</code>.", ' class="sub"')}
"""


# ---------------- assemble ----------------
def embed(path):
    s = open(path, encoding="utf-8").read()
    return s.replace("</script", "<\\/script")     # keep the stored page from closing the holder <script>


tabs_html = f'<button data-tab="overview" class="on">{T("Overview", "개요")}</button>'
for g, en, ko in (("main", "Main", "주 분석"), ("ref", "Reference", "참고")):
    items = [t for t in TABS if t[4] == g]
    if items:
        tabs_html += f'<span class="grp">{T(en, ko)}</span>' + "".join(
            f'<button data-tab="{i}">{T(html.escape(le), html.escape(lk))}</button>' for i, le, lk, _, _ in items)
stores = "".join(f'<script type="text/html" id="doc-{i}">{embed(R / f)}</script>' for i, _, _, f, _ in TABS)
frames = "".join(f'<iframe id="f-{i}" title="{html.escape(le)}"></iframe>' for i, le, _, _, _ in TABS)

CSS = I18N_CSS + UNITS_CSS + THEME_CSS + """
html,body{height:100%}body{display:flex;flex-direction:column}
nav{display:flex;align-items:center;gap:4px;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;padding:10px 120px 10px 20px;background:#11141b;border-bottom:1px solid var(--line)}
nav .brand{flex:none;white-space:nowrap;font-size:15px;font-weight:850;margin:0 8px 0 0;color:#fff;display:flex;align-items:center;gap:8px}
nav .brand::before{content:"♞";display:inline-grid;place-items:center;width:26px;height:26px;border-radius:7px;background:var(--acc);color:#fff;font-size:16px}
nav button{font:inherit;font-size:12.5px;font-weight:600;padding:6px 9px;white-space:nowrap;flex:none;border:1px solid transparent;border-radius:8px;background:transparent;
 cursor:pointer;color:var(--mut)}nav button:hover{color:var(--text);background:var(--panel2)}
nav button.on{background:var(--panel2);color:#fff;border-color:var(--line);box-shadow:inset 0 -2px 0 var(--acc)}
.grp{flex:none;font-size:10px;color:#5d6375;text-transform:uppercase;letter-spacing:.06em;margin:0 0 0 8px;font-weight:700}
#view{flex:1;position:relative}iframe{position:absolute;inset:0;width:100%;height:100%;border:0;display:none;background:var(--bg)}
#overview{position:absolute;inset:0;overflow:auto;outline:none}#overview:focus,iframe:focus{outline:none}#overview .in{max-width:920px;margin:0 auto;padding:8px 28px 64px}
.ttl{font-size:24px;margin:28px 0 0;font-weight:850;color:#fff}.hero{color:var(--mut);margin:6px 0 0}
#overview table{background:var(--panel);border:1px solid var(--line);border-radius:10px;overflow:hidden}
.scroll{overflow-x:auto}.langsw{top:9px}
"""
JS = """
window.__lang = document.documentElement.getAttribute('data-lang');
const show = id => {
  document.querySelectorAll('nav button[data-tab]').forEach(b => b.classList.toggle('on', b.dataset.tab === id));
  document.getElementById('overview').style.display = id === 'overview' ? 'block' : 'none';
  document.querySelectorAll('iframe').forEach(f => f.style.display = 'none');
  if (id !== 'overview') {
    const f = document.getElementById('f-' + id);
    if (!f) return show('overview');
    if (!f.dataset.loaded) {
      f.addEventListener('load', () => { try { f.contentWindow.setLang(window.__lang); } catch (e) {} });
      f.srcdoc = document.getElementById('doc-' + id).textContent.replace(/<\\\\\\/script/g, '<' + '/script');
      f.dataset.loaded = 1;
    }
    f.style.display = 'block';
  }
  try { history.replaceState(null, '', location.pathname + location.search + '#' + id); } catch (e) {}
};
window.addEventListener('langchange', e => {
  window.__lang = e.detail;
  document.querySelectorAll('iframe[data-loaded]').forEach(f => { try { f.contentWindow.setLang(e.detail); } catch (x) {} });
});
document.querySelectorAll('nav button[data-tab]').forEach(b => b.onclick = () => show(b.dataset.tab));
document.querySelectorAll('[data-go]').forEach(a => a.onclick = e => { e.preventDefault(); show(a.dataset.go); });
show(location.hash.slice(1) || 'overview');
"""
doc = f"""<!DOCTYPE html><html {html_attrs("Opening Study: Masters vs Lichess 2000+", "오프닝 연구: 마스터 vs 리체스 2000+")}><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Opening Study: Masters vs Lichess 2000+</title><style>{CSS}</style></head><body><script>{I18N_JS}</script>{SWITCH}
<nav><span class="brand">{T("Opening Study", "오프닝 연구")}</span>{tabs_html}</nav>
<div id="view"><div id="overview"><div class="in">{overview}</div></div>{frames}</div>
{stores}<script>{JS}</script></body></html>"""
out = R / "opening_study.html"
open(out, "w", encoding="utf-8").write(doc)
print(f"{out}: {len(doc) / 1e6:.1f} MB, tabs: overview + {', '.join(t[0] for t in TABS)}")
