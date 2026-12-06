# What Is an Opening Move Worth? Engine Evaluation vs. Practical Results in Master and Club Chess

DSAN 5000 final project. It measures how much a chess opening move's engine evaluation (Stockfish 19) is worth in
real games, and how that differs between masters and strong online club players (Lichess 2000+).

## Repository layout

| Path | What it holds |
|---|---|
| `index.qmd` | Landing page: topic, literature review, research questions, about me |
| `report/report.qmd` | Non-technical final report |
| `technical-details/*/main.ipynb` | Data collection, cleaning, EDA, unsupervised and supervised learning |
| `technical-details/progress-log.qmd`, `llm-usage-log.qmd` | Logs |
| `code/opening_tagger/` | Data collection package: Lichess opening-explorer API client, Stockfish evaluation, breadth-first crawl |
| `code/analysis/` | Analysis pipeline behind the interactive opening study (regressions, choice model, transpositions, opening groups, sharpness) |
| `data/raw-data/`, `data/processed-data/` | Data (not in git; see below) |
| `assets/interactive/opening_study.html` | Interactive, bilingual (EN/KR) opening explorer built from the analysis (not in git; deployed with the site) |

## Data

Data files are not committed. Download them from: **<add the data link here>** and unpack into `data/`.

## How to run

```bash
pip install -r requirements.txt

# 1. Collect (needs a Lichess API token and Stockfish 19; takes hours, results are cached)
export LICHESS_TOKEN=...            # https://lichess.org/account/oauth/token
cd code && ./run_full.sh masters    # Masters database
./run_lichess_nobullet.sh           # Lichess 2000+ (blitz, rapid, classical)

# 2. Analysis pipeline (optional; its outputs are in data/processed-data/pipeline/)
cd analysis && ./run_all.sh masters && ./run_all.sh lichess_nb

# 3. Notebooks and site
quarto render        # executes nothing new: notebooks are saved with their outputs
./build.sh           # render, push to GitHub, sync to GU Domains
```

## Dependencies

Python 3.10+, the packages in `requirements.txt`, Quarto, and (for collection only) Stockfish 19 and a Lichess API token.
