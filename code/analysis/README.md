# Regression study (Masters and Lichess 2000+)

Replaces the hand-set 27 tags with model-based, continuous measures. Everything runs from one script per dataset:

```bash
cd analysis
./run_all.sh masters      # dataset, transpositions, route-merged picks, models A/B, metrics, figure, report
./run_all.sh lichess
python3 compare.py        # Masters vs Lichess 2000+ incl. bullet (reference only) -> ../out/report_compare_lichess.html

# Lichess without bullet (after ../run_lichess_nobullet.sh has finished)
./run_all.sh lichess_nb
COMPARE=lichess_nb python3 matched.py     # same-position robustness check -> out/matched_lichess_nb.json
COMPARE=lichess_nb python3 compare.py     # -> ../out/report_compare_lichess_nb.html (main comparison)
python3 groups.py && python3 groups_report.py   # opening families as nested groups -> ../out/report_groups.html
python3 build_combined.py                 # everything in one file -> ../out/opening_study.html
```
All reports are bilingual (EN/KR switch at the top right; `?lang=ko` forces Korean). Text lives in the report
builders as `T(en, ko)` pairs (see `i18n.py`); figures are rendered once per language (`*_ko.png`).

Paths and thresholds live in `config.py` (Lichess thresholds are scaled to its size: 46,000 / 4,600 games).
Outputs: `analysis/out/<dataset>_*.{parquet,csv,json}`, `analysis/out/fig_<dataset>.png`,
`out/report_<dataset>.html`, `out/report_compare.html`, `analysis/out/compare_moves.csv`.

## Unit of analysis
One row per (position, move) above the move threshold, in positions above the position threshold and ≥ 2 candidate moves
(Masters 123,507 moves; Lichess thresholds 46,000 / 4,600). Everything is from the mover's point of view.

## Models
- **A (results):** score deviation from the position average regressed on eval deviation from the alternatives,
  with position fixed effects, games-weighted, SEs clustered by opening family. Optional control: average
  rating of the players who chose the move.
- **B (choice):** conditional logit of which move is chosen, on eval deviation, rating deviation and score.

## Per-move metrics (`out/masters_move_metrics.csv`)
- `eval_dev`: engine eval vs. the pick-weighted average of the alternatives (pawns)
- `practical_surplus`: score above what eval and player strength predict (0.01 = 1 point), shrunk for sample noise; `practical_se` is its raw standard error
- `popularity_surplus`: log(actual share / share predicted from eval and player strength)
- `adj_pick_rate`: route-merged pick rate; move orders that transpose within 8 plies share the destination's popularity
- `popularity_surplus_merged`: popularity surplus computed from `adj_pick_rate`
- `global_pick_rate`: DB-wide destination share; like `adj_pick_rate`, but each destination is weighted by the games
  that reach it in the whole database from any earlier position, normalised over the candidate moves
- `dest_multiplier`: games reaching the move's destinations / games the move sends there (1 = no transposition)
- `popularity_surplus_global`: popularity surplus from `global_pick_rate`. Read with care: this measures how
  mainstream a move's destinations are, not how often players choose it. A move into a niche line looks
  "under-played" whenever a sibling move transposes into a main line (e.g. 1.e4 e6 2.Nf3 d5 vs 2...c5).
- `rejoin_8`: probability that the move's games merge into another move order's main stream within 8 plies

## Transpositions
- `transpositions.py`: `inflow_share` (share of the destination's games that arrived by this move order) and
  `rejoin_4/8` (probability of merging into a position reached mostly by another move order).
- `route_merged.py`: route-merged pick rate. Only move orders available from the same position count; a move
  that leads into a line usually reached from a *different* earlier position (e.g. 2...c6 into the Slav, usually
  reached by 1...d5) keeps its low rate. Both use a Markov assumption, since the explorer has no game paths.

## Sharpness

- `sharpness.py` (part of `run_all.sh`): per position, the **average eval loss** of the moves actually played
  (best played move's eval − each move's eval, games-weighted, centipawns), the share of moves losing ≥ 0.5 pawn, and
  **decisiveness vs expected** (draw share predicted from rating, |eval| and ply, minus the actual draw share).
  → `out/<dataset>_positions.parquet`, `out/<dataset>_sharpness.json` (includes the validation regression).
- `groups.py` aggregates them per opening group; `groups_report.py` ranks groups by a 0–100 **sharpness index**
  (mean of the within-database z-scores of average loss and decisiveness). Eval sensitivity (pts per pawn) is *not*
  part of it: across groups it goes with more draws, i.e. it measures how convertible an edge is.
- `engine_multipv.py` (step 2, run on the Mac): Stockfish MultiPV 4 at depth 18 for the gap between the best and
  second-best move and the number of near-equal moves. Resumable; writes `out/multipv.sqlite`.
- `merge_dest.py`: for each group's entering move, the groups its transposing games merge into (hover text of the merge chip) -> `out/merge_dest.json`; run after `groups.py`.
- `engine_sharpness.py`: gap / only-move share against practical loss and decisiveness -> `out/engine_sharpness.*`;
  then rerun `groups.py`, `groups_report.py`, `build_report.py` and `build_combined.py`.
