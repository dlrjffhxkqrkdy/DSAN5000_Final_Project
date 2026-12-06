# opening_tagger: automatic 27-tag evaluation of chess opening moves

Walks the opening tree using the Lichess opening explorer (Masters DB and Lichess DB) and a local
Stockfish 19. Each move gets one of 27 tags, built from three axes: **pick rate × engine eval change ×
practical results**. Output is CSV/JSON plus an HTML report laid out like the ssgssg2.com opening-study
screen: numbered chapters with `└` sublines, a short annotation on every move, and source labels.

## Setup

```bash
pip install chess
# 1) Stockfish 19: download from https://stockfishchess.org/download/
# 2) Lichess token: https://lichess.org/account/oauth/token/create (no scopes needed)
export LICHESS_TOKEN=lip_xxxxxxxx
export STOCKFISH=/path/to/stockfish
```

The explorer no longer accepts anonymous requests, so you need the token.

## Running

```bash
# From the initial position, 8 plies deep, both databases
python -m opening_tagger crawl --db both --max-ply 8

# Go deep into one opening (e.g. the Najdorf)
python -m opening_tagger crawl --db both --start "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6" --max-ply 20

# Report (the first two files feed the Masters-vs-Lichess comparison table)
python -m opening_tagger report "out/masters_*.json" "out/lichess_*.json" -o out/report.html  # tree limited to 10 plies by default (--tree-ply)

python -m opening_tagger tags   # list the 27 tags

# Change thresholds later without re-crawling (rewrites the JSON and CSV in place)
python -m opening_tagger retag "out/masters_*.json" --pick-low 0.15 --band 0.10
```

Explorer responses and engine evals are cached in `cache.sqlite`. If a run is interrupted, running it
again picks up where it stopped.

## Data scope (defaults)

| Item | Setting |
|---|---|
| Masters | 1952–2026 (`--masters-since/--masters-until`) |
| Lichess | 2013-01 – 2026-12, rating buckets 2000 · 2200 · 2500+ combined (`--ratings`), all speeds (narrow with `--speeds`) |
| Analysed positions | The next moves are analysed only if the position before the move has **≥ 100 games** (`--min-games`) |
| Individual moves | Moves with fewer than 10 games are skipped (`--min-move-games`; use 0 to keep all) |
| Engine | depth 22 per position (`--depth`), White POV, pawns, clamped to ±10 |

Transpositions are analysed once. Other paths that reach the same position are marked `↪ transposes to`.

## Tag system

All three axes are measured **from the mover's point of view**. When White moves, "mover wins" means
a White win. When Black moves, it means a Black win. That way a tag means the same thing for either colour.

- **Pick rate:** high ≥ 66% (consensus move) / medium 15–66% (real alternative) / low < 15% (sideline),
  as a share of the parent position's games (`--pick-low`). The low cut was originally 33%, but 37% of
  Masters positions have no move above 66%, so 33% pushed main alternatives such as 1...e5 (24%),
  1...d5 (26%) and the French 3.Nd2 (31%) into "low". Flank openings like 1.Nf3 (10%) and 1.c4 (7%)
  stay "low" at Masters level by design.
- **Eval change (default `--eval-baseline weighted`):** compares the mover-POV eval after the move with
  the pick-rate-weighted average eval of all moves actually played from the parent. Up > +0.10 /
  stable ±0.10 / down < −0.10. "Up" means better than what players typically choose here.
- **Result (default `--wdl-mode relative`):** the outcome (mover win / draw / opponent win) whose share
  rose the most compared with the parent position. Ties go draw > opponent win > mover win.

| | Up · Win | Up · Draw | Up · Loss | Stable · Win | Stable · Draw | Stable · Loss | Down · Win | Down · Draw | Down · Loss |
|---|---|---|---|---|---|---|---|---|---|
| **High** | Royal Road | Initiative Draw Weapon | Engine-Only Highway | Proven Workhorse | Solid Main Line | Tricky Main Line | Practical Favorite | Habitual Choice | Popular Mistake |
| **Medium** | Rising Alternative | Sturdy Alternative | Precision-Demanding Alternative | Proven Alternative | Balanced Alternative | Difficult Alternative | Practical Gamble | Holding Alternative | Not Recommended |
| **Low** | Hidden Gem | Hidden Draw Weapon | Theory-Only Sideline | Sound Offbeat Try | Quiet Sideline | Pointless Sideline | Surprise Weapon | Escape Sideline | Dubious (?!) |

Each tag has a three-letter code: `pick (H/M/L) + eval (U/S/D) + result (W/R/L)`. For example,
`LDW` = Surprise Weapon. Names and descriptions live in `opening_tagger/tags.py`.

### Why these defaults

- **`weighted` instead of `parent`:** the eval before a move equals the eval after the best move.
  With a perfect engine, no move can raise the mover's eval above it. Under `parent`, "up" almost only
  appears from search-depth noise, so 9 of the 27 tags would sit empty. Use `--eval-baseline parent`
  to get the literal before/after comparison.
- **`relative` instead of `absolute`:** raw shares are dominated by White's first-move advantage and
  by each database's draw rate. Most Black moves would read "opponent wins", draws would rarely win
  at Lichess 2000+, and draws would win almost everywhere in Masters. Use `--wdl-mode absolute` to
  get the raw largest share.

## Output columns (CSV)

| Column | Meaning |
|---|---|
| `path_san` | moves before this one |
| `move_san` | this move |
| `side` | White / Black |
| `pick_rate` | share of the parent position's games |
| `eval_before`, `eval_after` | White POV |
| `eval_baseline` | mover-POV reference |
| `eval_delta` | mover-POV change vs. the reference |
| `white`, `draws`, `black` | game counts |
| `mine`, `draw`, `theirs` | mover-POV shares |
| `lift_mine`, `lift_draw`, `lift_theirs` | share change vs. the parent position |
| `tag`, `tag_name` | the assigned tag |
| `transposes_to` | first path that reached the same position |

## Scale and speed

The Lichess API takes one request at a time and asks you to wait a minute after a 429. Masters
positions with ≥ 100 games number in the tens of thousands; Lichess 2000+ has far more. Start with
`--max-ply 8–10` or narrow the run with `--start`, and set a ceiling with `--max-positions`. Engine
evaluation takes a few seconds per position at depth 22.

## Tests

```bash
python tests/test_pipeline.py /path/to/stockfish   # end-to-end with fake explorer data and a real engine
```
