"""EN/KR support shared by every report builder.

Both languages are written into the page; CSS shows the one selected on <html data-lang="en|ko">.
- T(en, ko)              inline text in both languages
- TB(tag, en, ko, attrs) block element in both languages
- SWITCH, CSS, JS        the top-right EN / KR switch (hidden when the page is embedded in opening_study.html,
                         which drives the language of its tabs itself)
- figure(draw, path)     renders a matplotlib figure in both languages and returns an <img> pair
The choice is remembered in localStorage and can be forced with ?lang=ko or ?lang=en.
"""
import base64
import html as _html

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def T(en, ko=None):
    ko = en if ko is None else ko
    return f'<span data-l="en">{en}</span><span data-l="ko">{ko}</span>'


def TB(tag, en, ko, attrs=""):
    return f'<{tag} data-l="en"{attrs}>{en}</{tag}><{tag} data-l="ko"{attrs}>{ko}</{tag}>'


def esc(s):
    return _html.escape(str(s))


def html_attrs(title_en, title_ko):
    """Attributes for the <html> element: titles for both languages."""
    return f'lang="en" data-lang="en" data-title-en="{esc(title_en)}" data-title-ko="{esc(title_ko)}"'


CSS = """
html[data-lang="ko"] [data-l="en"],html:not([data-lang="ko"]) [data-l="ko"]{display:none!important}
html[data-lang="ko"] body{word-break:keep-all}
.langsw{position:fixed;top:12px;right:16px;z-index:100;display:flex;border:1px solid #d9d6cf;border-radius:8px;overflow:hidden;
background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.06)}
.langsw button{font:600 12px/1 -apple-system,"Segoe UI",Inter,sans-serif;border:0;background:#fff;color:#666;padding:7px 11px;cursor:pointer}
.langsw button+button{border-left:1px solid #d9d6cf}.langsw button.on{background:#191919;color:#fff}
html.embedded .langsw{display:none}
"""

SWITCH = ('<div class="langsw" role="group" aria-label="Language">'
          '<button type="button" data-set="en" aria-label="English">EN</button>'
          '<button type="button" data-set="ko" aria-label="한국어">KR</button></div>')

# Runs first thing in <body>; exposes window.setLang(lang) for the parent page.
JS = r"""
(function(){
  var root = document.documentElement, embedded = window.parent !== window;
  if (embedded) root.classList.add('embedded');
  function initial(){
    try { var q = new URLSearchParams(location.search).get('lang'); if (q === 'ko' || q === 'en') return q; } catch(e){}
    try { var s = localStorage.getItem('opening-study-lang'); if (s === 'ko' || s === 'en') return s; } catch(e){}
    return (navigator.language || '').toLowerCase().indexOf('ko') === 0 ? 'ko' : 'en';
  }
  function set(l, save){
    l = l === 'ko' ? 'ko' : 'en';
    root.setAttribute('data-lang', l); root.lang = l;
    var t = root.getAttribute('data-title-' + l); if (t) document.title = t;
    document.querySelectorAll('[data-ph-en]').forEach(function(i){ i.placeholder = i.getAttribute('data-ph-' + l); });
    document.querySelectorAll('.langsw button').forEach(function(b){
      var on = b.getAttribute('data-set') === l; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); });
    if (save) { try { localStorage.setItem('opening-study-lang', l); } catch(e){} }
    window.dispatchEvent(new CustomEvent('langchange', {detail: l}));
  }
  window.setLang = set;
  document.addEventListener('click', function(e){
    var b = e.target.closest && e.target.closest('.langsw button'); if (b) set(b.getAttribute('data-set'), true); });
  set(embedded && window.parent.__lang ? window.parent.__lang : initial(), false);
  document.addEventListener('DOMContentLoaded', function(){ set(root.getAttribute('data-lang'), false); });
})();
"""

KO_FONTS = ["Noto Sans CJK KR", "Noto Sans CJK JP", "Apple SD Gothic Neo", "AppleGothic", "Malgun Gothic", "NanumGothic", "DejaVu Sans"]


def _style(lang):
    plt.rcParams.update(matplotlib.rcParamsDefault)
    bg, ink, mut, grid = "#161922", "#e7e9ef", "#8d93a3", "#2a2f3a"     # dark panel, matches theme.PLOT
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": grid, "axes.labelcolor": ink, "text.color": ink,
                         "xtick.color": mut, "ytick.color": mut, "figure.facecolor": bg, "axes.facecolor": bg,
                         "savefig.facecolor": bg, "legend.labelcolor": ink, "grid.color": grid,
                         "axes.spines.top": False, "axes.spines.right": False})
    if lang == "ko":
        plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": KO_FONTS, "axes.unicode_minus": False})


def figure(draw, path_en, alt_en="", alt_ko=""):
    """draw(lang) must build and return a matplotlib Figure. Saves <path_en> and <path>_ko.png; returns an <img> pair."""
    path_en = str(path_en)
    path_ko = path_en[:-4] + "_ko.png"
    out = []
    for lang, p, alt in (("en", path_en, alt_en), ("ko", path_ko, alt_ko)):
        _style(lang)
        fig = draw(lang)
        fig.savefig(p, dpi=150)
        plt.close(fig)
        b64 = base64.b64encode(open(p, "rb").read()).decode()
        out.append(f'<img data-l="{lang}" alt="{esc(alt)}" src="data:image/png;base64,{b64}">')
    _style("en")
    return "".join(out)


def tr(lang, en, ko):
    return ko if lang == "ko" else en


def img_pair(path_en, alt_en="", alt_ko=""):
    """<img> pair from an existing figure and its _ko twin (falls back to the English image)."""
    import os
    path_en = str(path_en)
    path_ko = path_en[:-4] + "_ko.png"
    out = []
    for lang, p, alt in (("en", path_en, alt_en), ("ko", path_ko if os.path.exists(path_ko) else path_en, alt_ko)):
        b64 = base64.b64encode(open(p, "rb").read()).decode()
        out.append(f'<img data-l="{lang}" alt="{esc(alt)}" src="data:image/png;base64,{b64}">')
    return "".join(out)


# ---------------- units ----------------
def elo(pts):
    """Elo difference that gives an expected score of 50% + pts/100 (logistic Elo formula)."""
    import math
    e = min(max(0.5 + pts / 100, 1e-6), 1 - 1e-6)
    return 400 * math.log10(e / (1 - e))


UNITS_EN = ("<b>How to read “pts”.</b> Results are measured as the mover's <b>expected score</b>: 1 for a win, ½ for a draw, "
            "0 for a loss, averaged over the games and shown on a 0–100 scale (50 means an average of half a point per game). <b>“pts” are percentage points "
            "of this expected score</b>, a different scale from the engine's: +1 pt means one extra game point per 100 games "
            "(one loss in 100 games turned into a win, or two draws turned into wins). The engine eval is in pawns, so "
            "<b>“pts per pawn”</b> is how much higher the expected score of a move is when the engine rates it one pawn better than the "
            "alternatives. Near 50%, 1 pt corresponds to about 7 Elo of rating difference, so 9.4 pts ≈ 66 Elo and 3.6 pts ≈ 25 Elo.")
UNITS_KO = ("<b>‘%p’ 읽는 법.</b> 결과는 두는 쪽의 <b>기대득점</b>으로 재요. 이기면 1, 비기면 ½, 지면 0을 대국마다 주고 평균을 낸 뒤 "
            "0–100 척도로 나타냈어요(50은 한 판당 평균 0.5점이라는 뜻이에요). <b>%p는 이 기대득점의 퍼센트포인트 차이</b>로, 엔진 평가와는 다른 척도예요. "
            "+1%p는 100판마다 승점이 1점 더 생긴다는 뜻이에요(100판 중 1판을 패배에서 승리로, 또는 2판을 무승부에서 승리로 바꾼 정도). "
            "엔진 평가는 폰 단위라서, <b>‘1폰당 %p’</b>는 엔진이 다른 후보 수보다 1폰 좋다고 평가한 수의 기대득점이 몇 %p 높은지를 뜻해요. "
            "기대득점 50% 근처에서 1%p는 Elo 레이팅 차이 약 7에 해당해서, 9.4%p는 약 66 Elo, 3.6%p는 약 25 Elo예요.")
UNITS_CSS = ".units{background:#f4f1ea;border-left:3px solid #b5821c;border-radius:6px;padding:10px 14px;margin:10px 0;font-size:13px;line-height:1.6}"


def units_block():
    return f'<div class="units">{T(UNITS_EN, UNITS_KO)}</div>'
