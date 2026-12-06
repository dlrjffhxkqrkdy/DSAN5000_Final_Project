"""Shared paths. Pick the dataset with the DATASET environment variable: masters (default) or lichess.
All paths are absolute, so scripts work from any directory."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # opening_tagger/
OUT = Path(__file__).resolve().parent / "out"           # analysis/out/
OUT.mkdir(exist_ok=True)

DATASETS = {
    # min_games / min_move_games: the thresholds the crawl used (Lichess scaled by its size: 461x Masters)
    "masters": {"db": "masters_1952_2026", "label": "Masters", "title": "Masters Opening Study",
                "label_ko": "마스터", "title_ko": "마스터 오프닝 연구",
                "min_games": 100, "min_move_games": 10},
    "lichess": {"db": "lichess_2000-2200-2500_2013-01_2026-12", "label": "Lichess 2000+ (with bullet)",
                "title": "Lichess 2000+ Opening Study (with bullet)", "label_ko": "리체스 2000+ (불릿 포함)",
                "title_ko": "리체스 2000+ 오프닝 연구 (불릿 포함)", "min_games": 46000, "min_move_games": 4600},
}
# Lichess without bullet: thresholds come from the run script (out/lichess_nobullet_thresholds.json)
_thr = Path(__file__).resolve().parent.parent / "out" / "lichess_nobullet_thresholds.json"
if _thr.exists():
    import json as _json
    _t = _json.load(open(_thr))
    DATASETS["lichess_nb"] = {"db": "lichess_2000-2200-2500_2013-01_2026-12_blitz-rapid-classical",
                              "label": "Lichess 2000+", "title": "Lichess 2000+ Opening Study",
                              "label_ko": "리체스 2000+", "title_ko": "리체스 2000+ 오프닝 연구",
                              "min_games": _t["min_games"], "min_move_games": _t["min_move_games"]}

NAME = os.environ.get("DATASET", "masters")
D = DATASETS[NAME]
CACHE = ROOT / "cache.sqlite"
P = {
    "crawl": ROOT / "out" / f"{D['db']}.csv",
    "crawl_json": ROOT / "out" / f"{D['db']}.json",
    "moves": OUT / f"{NAME}_moves.parquet",
    "model_a": OUT / f"{NAME}_model_a.json",
    "model_b": OUT / f"{NAME}_model_b.json",
    "a2_bins": OUT / f"{NAME}_A2_bins.csv",
    "a4_emp": OUT / f"{NAME}_A4_empirical.csv",
    "transpositions": OUT / f"{NAME}_transpositions.csv",
    "route_merged": OUT / f"{NAME}_route_merged_k8.csv",
    "metrics": OUT / f"{NAME}_move_metrics.csv",
    "fig": OUT / f"fig_{NAME}.png",
    "report": ROOT / "out" / f"report_{NAME}.html",
}
