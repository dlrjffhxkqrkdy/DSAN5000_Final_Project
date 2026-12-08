# What Is an Opening Move Worth? Engine Evaluation vs. Practical Results in Master and Club Chess

DSAN 5000 final project. It compares Stockfish 19's evaluation of chess opening moves with the results of the games in which they
were played, in two Lichess databases: Masters (over-the-board, 2200+) and Lichess 2000+ (online blitz, rapid and classical).

Website: **https://seanhwang.georgetown.domains/dsan5000-project/**

## Repository layout

| Path | What it holds |
|---|---|
| `index.qmd` | Landing page: introduction, literature review, research questions, about me |
| `report/report.qmd`, `report/figures/` | Non-technical final report and its figures |
| `technical-details/*/main.ipynb` | Data collection, cleaning, EDA, unsupervised and supervised learning (saved with outputs) |
| `technical-details/progress-log.qmd`, `llm-usage-log.qmd` | Logs |
| `code/opening_tagger/` | Collector: Lichess opening-explorer API client, Stockfish evaluation, breadth-first crawl |
| `code/analysis/` | Analysis pipeline behind the interactive opening study |
| `code/export_data.py` | Copies collection and pipeline outputs into `data/` under the names the notebooks use |
| `code/report_figures.py` | Draws the report's figures from `data/processed-data/` |
| `data/` | Raw and processed data (**not in Git**, see below) |
| `assets/interactive/opening_study.html` | Interactive bilingual opening study (**not in Git**, 37 MB; included in the data download) |

## Path A: reproduce the notebooks, figures and website from the published data

This is the quick path (minutes). It needs Python 3.10+, the packages in `requirements.txt` and Quarto.

```bash
git clone https://github.com/dlrjffhxkqrkdy/DSAN5000_Final_Project.git
cd DSAN5000_Final_Project
pip install -r requirements.txt

# 1. Download DSAN5000_data.zip (118 MB) from
#    https://drive.google.com/drive/folders/1u1lk8WEpJm3fImOQAPUgsbnvxgaSn8fr?usp=sharing
#    and unzip it in the repository root (unzip DSAN5000_data.zip).
#    It creates data/raw-data/, data/processed-data/pipeline/ and assets/interactive/opening_study.html.

# 2. Re-run the notebooks in order (Data Cleaning writes data/processed-data/*.parquet, which the later notebooks read)
for nb in data-collection data-cleaning eda unsupervised-learning supervised-learning; do
  jupyter nbconvert --to notebook --execute --inplace "technical-details/$nb/main.ipynb"
done

# 3. Redraw the report figures and render the site into _site/
python3 code/report_figures.py
quarto render
```

The notebooks are committed with their outputs, so `quarto render` alone also rebuilds the site without re-running them.

## Path B: collect everything again from the Lichess API

This path takes several days of crawling on one machine. It needs, in addition, a Lichess API token (free, no scopes:
<https://lichess.org/account/oauth/token/create>) and the Stockfish 19 binary for your system saved as
`code/stockfish/stockfish-macos-universal` (or pass another path with `--engine`).

```bash
cd code
export LICHESS_TOKEN=...

# 1. Crawls (resumable; the explorer responses and engine evaluations are cached in code/cache.sqlite)
./run_full.sh masters              # Masters: positions with >= 100 games, moves >= 10, Stockfish depth 18
./run_lichess_nobullet.sh          # Lichess 2000+ (blitz, rapid, classical), thresholds scaled to database size

# 2. Analysis pipeline (writes code/analysis/out/ and the interactive study code/out/opening_study.html)
analysis/run_pipeline.sh
# second engine pass (MultiPV 4, about 3 hours) for the engine-gap measures, then rerun the pipeline.
# Path A's data already contain its results (stockfish_multipv.csv, engine_sharpness.parquet); starting from empty, it is
# required to reproduce every output, because the Data Collection and Data Cleaning notebooks read those files.
(cd analysis && caffeinate -i python3 engine_multipv.py) && analysis/run_pipeline.sh
# reference only: the two "with bullet" tabs of the interactive study need the earlier Lichess crawl that included bullet
./run_full.sh lichess && analysis/run_all.sh lichess && (cd analysis && COMPARE=lichess python3 compare.py) && analysis/run_pipeline.sh

# 3. Copy the results into data/ and assets/, then continue with Path A, step 2
cd .. && python3 code/export_data.py
```

## Deployment

`./build.sh` renders the site and, if you answer yes, commits and pushes to GitHub. If you answer yes again, it then syncs `_site/` to GU Domains with `rsync` (SSH key access to the cPanel account is required).

## Dependencies

Python 3.10+ with the packages in `requirements.txt`; Quarto; for Path B also Stockfish 19 and a Lichess API token.
