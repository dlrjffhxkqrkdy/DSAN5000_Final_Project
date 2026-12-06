"""Shared dark "tier-list" theme (in the spirit of op.gg / lol.ps / metatft) for every report.

- CSS            page styling; append it AFTER a report's own CSS so it wins
- FLAG_*         the move signals (▲ ▼ 🔥 Hot ❄️ Cold ➜ merge) with bilingual hover tips
- flag_chip()    one signal chip, Python side;  FLAG_JS  the same for pages that render rows in JS
- flag_legend()  the bilingual legend of the signals
- SORT_JS        click a header of any <table class="sortable"> to sort it
- PLOT           colours for matplotlib (dark panel background)
"""
from i18n import T

PLOT = {"bg": "#161922", "ink": "#e7e9ef", "mut": "#8d93a3", "grid": "#2a2f3a", "s1": "#4f8ff7", "s2": "#f08a4b"}

CSS = """
:root{color-scheme:dark;--bg:#0e1015;--panel:#161922;--panel2:#1c202b;--line:#272c38;--text:#e7e9ef;--mut:#8d93a3;
--acc:#5b8cff;--pos:#3fcf8e;--neg:#ff6b6b;--hot:#ff8a3d;--cold:#5cc8ff;--gold:#e9b949;--s1:#4f8ff7;--s2:#f08a4b;
--w:#e9e6df;--d:#6b7080;--b:#2b2f3a}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
 font:14px/1.55 Pretendard,-apple-system,"Segoe UI",Inter,"Apple SD Gothic Neo","Noto Sans KR",sans-serif}
header{padding:22px 120px 18px 28px;background:linear-gradient(180deg,#171b27 0%,#0e1015 100%);border-bottom:1px solid var(--line)}
html.embedded header{padding-right:28px}
h1{font-size:22px;margin:0 0 6px;font-weight:800;letter-spacing:-.01em;color:#fff}
h2{font-size:15px;margin:30px 0 10px;font-weight:750;display:flex;align-items:center;gap:9px;color:#fff}
h2::before{content:"";width:4px;height:16px;border-radius:2px;background:var(--acc);flex:none}
h3{font-size:13.5px;margin:22px 0 4px;color:#fff}
.sub{color:var(--mut);font-size:12.5px;margin:2px 0 8px}
main{max-width:1240px;margin:0 auto;padding:8px 28px 64px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin:10px 0;overflow-x:auto}
.src{display:inline-block;font-size:11.5px;padding:3px 10px;border-radius:999px;background:var(--panel2);color:var(--mut);
 border:1px solid var(--line);margin:8px 6px 0 0}
a{color:var(--acc)}code{background:var(--panel2);color:#cdd3e0;padding:1px 5px;border-radius:4px;font-size:12px}
small{color:var(--mut)}
table{border-collapse:collapse;width:100%;font-size:12.5px}
th{color:var(--mut);font-weight:650;text-align:left;padding:8px;border-bottom:1px solid var(--line);background:var(--panel2);font-size:11.5px;white-space:nowrap}
td{padding:7px 8px;border-bottom:1px solid var(--line);vertical-align:top}
tr:hover td{background:#1e2330}
.t td:not(:first-child),.num{font-family:ui-monospace,"SF Mono",Menlo,monospace;white-space:nowrap}
.ln{font-family:ui-monospace,"SF Mono",Menlo,monospace;color:var(--text)}
table.sortable th{cursor:pointer;user-select:none}table.sortable th:hover{color:var(--text)}
table.sortable th.asc::after{content:" ▲";font-size:9px}table.sortable th.desc::after{content:" ▼";font-size:9px}
.rank{color:var(--mut);font-family:ui-monospace,Menlo,monospace;width:28px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.k{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px;position:relative;overflow:hidden}
.k::before{content:"";position:absolute;left:0;top:0;right:0;height:3px;background:linear-gradient(90deg,var(--acc),transparent)}
.k b{font-size:26px;display:block;font-weight:800;color:#fff}.k span{font-size:12px;color:var(--mut)}
.k p{font-size:12px;margin:8px 0 0;color:#c4c9d4}
@media (max-width:820px){.kpis{grid-template-columns:repeat(2,1fr)}}
img{max-width:100%;border-radius:8px;display:block}
input{background:var(--panel2);color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px 12px;
 font:13px ui-monospace,Menlo,monospace;width:420px;max-width:100%}
input:focus{outline:none;border-color:var(--acc)}input::placeholder{color:#6c7282}
ul{padding-left:20px}li{margin:7px 0}li b{color:#fff}
dl dt{font-weight:700;margin-top:10px;color:#fff}dl dd{margin:2px 0 0;color:var(--mut);font-size:12.5px}
.units{background:#1a1e29;border:1px solid var(--line);border-left:3px solid var(--gold);border-radius:8px;
 padding:11px 14px;margin:0 0 12px;font-size:13px;line-height:1.65;color:#cfd4de}.units b{color:#fff}
.pos{color:var(--pos)}.neg{color:var(--neg)}.na{color:#4d5363}
/* move signals */
.chip{display:inline-flex;align-items:center;gap:4px;font-size:11.5px;font-weight:750;padding:2px 8px;border-radius:999px;
 white-space:nowrap;position:relative;cursor:help;line-height:1.5}
.f-up{background:rgba(63,207,142,.14);color:var(--pos);letter-spacing:-1px}.f-down{background:rgba(255,107,107,.14);color:var(--neg);letter-spacing:-1px}
.f-hot{background:rgba(255,138,61,.15);color:var(--hot)}.f-cold{background:rgba(92,200,255,.13);color:var(--cold)}
.f-tr{background:rgba(141,147,163,.16);color:#c9cdd7}.f-sharp{background:rgba(233,185,73,.15);color:var(--gold)}
.tag-ob{display:inline-block;margin-left:6px;font-size:10.5px;font-weight:700;padding:1px 6px;border-radius:5px;background:#262b38;color:#a9b0c0;vertical-align:1px}
.chip .tip{display:none;position:absolute;bottom:calc(100% + 6px);left:0;z-index:30;width:max-content;max-width:380px;
 white-space:normal;background:#090b10;color:var(--text);border:1px solid #333a49;padding:7px 10px;border-radius:8px;
 font-weight:500;font-size:12px;line-height:1.5;box-shadow:0 6px 20px rgba(0,0,0,.45)}
.chip:hover .tip{display:block}
.hd{position:relative;cursor:help;border-bottom:1px dotted #6c7282}
.hd .tip{display:none;position:absolute;top:calc(100% + 8px);left:0;z-index:40;width:max-content;max-width:320px;white-space:normal;
 background:#090b10;color:var(--text);border:1px solid #333a49;padding:8px 11px;border-radius:8px;font-weight:500;font-size:12px;line-height:1.55;
 text-align:left;box-shadow:0 6px 20px rgba(0,0,0,.45);font-family:Pretendard,-apple-system,"Segoe UI",Inter,"Apple SD Gothic Neo","Noto Sans KR",sans-serif}
.hd:hover .tip{display:block}th:last-child .hd .tip,th:nth-last-child(2) .hd .tip{left:auto;right:0}.chip .tip{letter-spacing:normal;font-family:Pretendard,-apple-system,"Segoe UI",Inter,"Apple SD Gothic Neo","Noto Sans KR",sans-serif}
.legend-flags{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:8px 24px;font-size:12.5px;color:#c4c9d4}
.legend-flags .lg{display:flex;gap:10px;align-items:center}.legend-flags .lgc{display:inline-flex;gap:4px;flex:none;min-width:112px}
.legend-flags .lgnote{grid-column:1/-1;color:var(--mut);font-size:11.5px}
.legend-flags .chip .tip{bottom:auto;top:calc(100% + 6px)}
.card:has(.legend-flags),dd:has(.legend-flags){overflow:visible}
/* W/D/B bar */
.bar{display:inline-flex;width:92px;height:7px;border-radius:4px;overflow:hidden;background:var(--b);vertical-align:middle}
.bar i{display:block;height:100%}
.langsw{background:var(--panel);border-color:var(--line);box-shadow:none}
.langsw button{background:var(--panel);color:var(--mut)}.langsw button+button{border-left-color:var(--line)}
.langsw button.on{background:var(--acc);color:#fff}
"""

# (class, icon/label EN, icon/label KO, tip EN, tip KO).  ▲ / ▼ repeat 1–3 times by size (see LEVELS).
LEVELS = (0.02, 0.04, 0.06)          # |practical surplus| for 1, 2, 3 arrows: 2 / 4 / 6 pts ≈ 14 / 28 / 42 Elo
FLAGS = {
    "out": ("f-up", "▲", "▲", "The side that played this move scores ≥ {p} pts (≈ {e} Elo) more than eval and player strength predict (≥ 2 SE). Black's moves are judged from Black's side.",
            "엔진 예측 이상 득점: 평가와 선수 실력으로 예측한 것보다 기대득점이 {p}%p(약 {e} Elo) 이상 높아요 (표준오차 2배 이상)."),
    "under": ("f-down", "▼", "▼", "The side that played this move scores ≥ {p} pts (≈ {e} Elo) less than eval and player strength predict (≥ 2 SE). Black's moves are judged from Black's side.",
              "엔진 예측 이하 득점: 평가와 선수 실력으로 예측한 것보다 기대득점이 {p}%p(약 {e} Elo) 이상 낮아요 (표준오차 2배 이상)."),
    "pop": ("f-hot", "🔥 Hot", "🔥 Hot", "Hot: chosen about 2.7× (or more) as often as its eval and player strength predict.",
            "Hot: 평가와 선수 실력으로 예측한 것보다 약 2.7배 이상 자주 선택돼요."),
    "neg": ("f-cold", "❄️ Cold", "❄️ Cold", "Cold: chosen about 2.7× (or more) less often than its eval and player strength predict.",
            "Cold: 평가와 선수 실력으로 예측한 것보다 약 2.7배 이상 덜 선택돼요."),
    "sharp": ("f-sharp", "⚡ Sharp", "⚡ 날카로움", "Sharp: among the sharpest {p}% of opening groups in this database (sharpness index ≥ {t}: average eval loss and decisive games vs expected).",
              "날카로움: 이 DB의 오프닝 그룹 중 날카로움 상위 {p}% (날카로움 지수 {t} 이상: 평균 평가 손실과 예측 대비 결판으로 계산)."),
    "tr": ("f-tr", "Merge ➜", "전환률 ➜", "Merge rate: share of games that join another move order's main line within 8 plies.",
           "전환률: 8반수 안에 다른 수순의 주류 라인으로 합류하는 대국의 비율이에요."),
}
ELO = {1: 14, 2: 28, 3: 42}
SHARP_T = 80                         # sharpness index (0-100 rank within a database) for the ⚡ signal


FOLLOW_GAP = 0.3                     # pawns


def follow(odds01, gap=FOLLOW_GAP):
    """Engine-following: share of choices that go to the better of two moves `gap` pawns apart in the same position,
    from the choice model's odds per +0.1 pawn (50% = eval ignored, 100% = always the better move)."""
    r = odds01 ** (gap / 0.1)
    return r / (1 + r)


def follow_txt(odds01):
    import math
    return "–" if odds01 is None or (isinstance(odds01, float) and math.isnan(odds01)) else f"{follow(odds01):.0%}"


def hint(label, tip):
    """A header label with a hover explanation (label and tip already bilingual)."""
    return f'<span class="hd">{label}<span class="tip">{tip}</span></span>'


def level(ps):
    """Number of arrows for a practical surplus (0 if below the first step)."""
    a = abs(ps)
    return sum(a >= t for t in LEVELS)


def arrow_flag(ps, se, z_min=2.0):
    """'out:2' / 'under:1' / None for a practical surplus and its standard error."""
    import math
    if ps is None or se is None or (isinstance(ps, float) and math.isnan(ps)) or not se > 0 or abs(ps) / se < z_min:
        return None
    lv = level(ps)
    return f"{'out' if ps > 0 else 'under'}:{lv}" if lv else None


def flag_chip(f, rate=None, tip=None):
    """tip=(en, ko) replaces the generic hover text (e.g. a line's own merge destinations)."""
    name, _, lv = f.partition(":")
    lv = int(lv or 1)
    cls, en, ko, ten, tko = FLAGS[name]
    if name in ("out", "under"):
        en = ko = en * lv
        p = int(LEVELS[lv - 1] * 100)
        ten, tko = ten.format(p=p, e=ELO[lv]), tko.format(p=p, e=ELO[lv])
    if name == "sharp":
        ten, tko = ten.format(p=100 - SHARP_T, t=SHARP_T), tko.format(p=100 - SHARP_T, t=SHARP_T)
    if tip:
        ten, tko = tip
    extra = f" {rate:.0%}" if (name == "tr" and rate is not None) else ""
    return f'<span class="chip {cls}">{T(en, ko)}{extra}<span class="tip">{T(ten, tko)}</span></span>'


def flags_html(fs, rate=None, tips=None):
    tips = tips or {}
    return "".join(flag_chip(f, rate, tips.get(f.partition(":")[0])) for f in fs)


def flag_legend(pop_n, max_level=3, sharp=False):
    """One row per signal: chip(s) + a short description; hovering a chip shows its full tip."""
    lv = range(1, max_level + 1)
    pts = " / ".join(str(int(LEVELS[i - 1] * 100)) for i in lv)
    items = [
        ("".join(flag_chip(f"out:{i}") for i in lv), T(f"the side that played it scores more than predicted ({pts} pts+)", f"수를 둔 쪽이 예측보다 더 득점 ({pts}%p 이상)")),
        ("".join(flag_chip(f"under:{i}") for i in lv), T(f"the side that played it scores less than predicted ({pts} pts+)", f"수를 둔 쪽이 예측보다 덜 득점 ({pts}%p 이상)")),
        (flag_chip("pop"), T("played far more than its eval predicts", "평가에 비해 훨씬 많이 둠")),
        (flag_chip("neg"), T("played far less than its eval predicts", "평가에 비해 훨씬 덜 둠")),
    ]
    if sharp:
        items.append((flag_chip("sharp"), T(f"among the sharpest {100 - SHARP_T}% of groups", f"날카로움 상위 {100 - SHARP_T}% 그룹")))
    items.append((flag_chip("tr", 0.5), T("often joins another move order", "다른 수순으로 자주 합류")))
    return ('<div class="legend-flags">' + "".join(f'<div class="lg"><span class="lgc">{c}</span><span class="lgd">{d}</span></div>' for c, d in items)
            + f'<div class="lgnote">{T("Hover a signal for its exact definition.", "신호에 마우스를 올리면 정확한 정의가 보여요.")}</div></div>')


FLAG_JS = r"""
const _t2 = (en, ko) => `<span data-l="en">${en}</span><span data-l="ko">${ko}</span>`;
const FLAGS = %s, LEVELS = %s, SHARP_T = %s, ELO = {1: 14, 2: 28, 3: 42};
function flagChip(f, rate){
  const [name, lvs] = f.split(':'), lv = +(lvs || 1);
  let [cls, en, ko, ten, tko] = FLAGS[name];
  if (name === 'out' || name === 'under') {
    en = ko = en.repeat(lv); const p = Math.round(LEVELS[lv-1]*100);
    ten = ten.replace('{p}', p).replace('{e}', ELO[lv]); tko = tko.replace('{p}', p).replace('{e}', ELO[lv]);
  }
  if (name === 'sharp') { ten = ten.replace('{p}', 100 - SHARP_T).replace('{t}', SHARP_T); tko = tko.replace('{p}', 100 - SHARP_T).replace('{t}', SHARP_T); }
  const extra = (name === 'tr' && rate != null) ? ' ' + Math.round(rate*100) + '%%' : '';
  return `<span class="chip ${cls}">${_t2(en, ko)}${extra}<span class="tip">${_t2(ten, tko)}</span></span>`;
}
"""


def flag_js():
    import json
    return FLAG_JS % (json.dumps(FLAGS, ensure_ascii=False), json.dumps(LEVELS), SHARP_T)


SORT_JS = r"""
document.querySelectorAll('table.sortable').forEach(tbl => {
  const ths = tbl.querySelectorAll('tr:first-child th');
  ths.forEach((th, ci) => th.addEventListener('click', () => {
    const rows = [...tbl.querySelectorAll('tr')].slice(1);
    const dir = th.classList.contains('desc') ? 1 : -1;            // first click: high to low
    ths.forEach(h => h.classList.remove('asc', 'desc')); th.classList.add(dir < 0 ? 'desc' : 'asc');
    const key = r => { const c = r.children[ci]; if (!c) return ''; const t = c.innerText.replace(/[,%×+]/g, '').trim();
      const v = parseFloat(t.split(/\s/)[0]); return isNaN(v) ? t : v; };
    rows.sort((a, b) => { const x = key(a), y = key(b);
      return (typeof x === 'number' && typeof y === 'number') ? dir * (x - y) : dir * String(x).localeCompare(String(y)); });
    rows.forEach(r => r.parentNode.appendChild(r));
  }));
});
"""
