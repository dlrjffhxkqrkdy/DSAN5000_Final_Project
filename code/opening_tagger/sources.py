"""Data sources: the Lichess opening explorer (Masters / Lichess databases) and a local Stockfish.

- The explorer no longer accepts anonymous requests, so a personal token is required.
  Create one at https://lichess.org/account/oauth/token/create (no scopes needed)
  and put it in the LICHESS_TOKEN environment variable.
- Per Lichess API etiquette: one request at a time, and wait a full minute after a 429.
- All explorer responses and engine evals are cached in sqlite, so an interrupted run resumes where it left off.
"""
from __future__ import annotations

import json
import os
import sqlite3
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

import chess
import chess.engine

EXPLORER = "https://explorer.lichess.ovh"


def _ssl_context():
    """Use certifi's CA bundle when available. python.org builds of Python on macOS ship without
    system certificates, which makes every HTTPS request fail with CERTIFICATE_VERIFY_FAILED."""
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


@dataclass(frozen=True)
class DbSpec:
    """One database query configuration. `key` identifies it in the cache and output files."""
    key: str
    label: str          # source label shown in the report
    endpoint: str       # "masters" | "lichess"
    params: tuple       # query parameters (sorted tuple)

    def query(self, fen: str) -> str:
        p = dict(self.params)
        p["fen"] = fen
        return f"{EXPLORER}/{self.endpoint}?{urllib.parse.urlencode(p)}"


def masters_spec(since: int = 1952, until: int = 2026) -> DbSpec:
    return DbSpec(
        key=f"masters_{since}_{until}", label="Masters DB", endpoint="masters",
        params=tuple(sorted({"since": since, "until": until, "moves": 50, "topGames": 0}.items())),
    )


def lichess_spec(ratings: str = "2000,2200,2500", since: str = "2013-01", until: str = "2026-12",
                 speeds: str | None = None) -> DbSpec:
    p = {"variant": "standard", "ratings": ratings, "since": since, "until": until,
         "moves": 50, "topGames": 0, "recentGames": 0}
    if speeds:
        p["speeds"] = speeds
    tag = f"lichess_{ratings.replace(',', '-')}_{since}_{until}" + (f"_{speeds.replace(',', '-')}" if speeds else "")
    return DbSpec(key=tag, label="Lichess DB", endpoint="lichess", params=tuple(sorted(p.items())))


def fen_key(board: chess.Board) -> str:
    """FEN without move counters, so transpositions map to the same position."""
    return " ".join(board.fen().split()[:4])


class Cache:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path)
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS explorer (db TEXT, fen TEXT, body TEXT, PRIMARY KEY (db, fen));
            CREATE TABLE IF NOT EXISTS evals (fen TEXT, limit_key TEXT, cp REAL, engine TEXT,
                                              PRIMARY KEY (fen, limit_key));
            CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT);
            """
        )

    def get_explorer(self, db: str, fen: str):
        row = self.db.execute("SELECT body FROM explorer WHERE db=? AND fen=?", (db, fen)).fetchone()
        return json.loads(row[0]) if row else None

    def put_explorer(self, db: str, fen: str, body: dict):
        self.db.execute("INSERT OR REPLACE INTO explorer VALUES (?,?,?)", (db, fen, json.dumps(body)))
        self.db.commit()

    def get_eval(self, fen: str, limit_key: str):
        row = self.db.execute("SELECT cp FROM evals WHERE fen=? AND limit_key=?", (fen, limit_key)).fetchone()
        return row[0] if row else None

    def get_kv(self, k: str):
        row = self.db.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
        return row[0] if row else None

    def put_kv(self, k: str, v):
        self.db.execute("INSERT OR REPLACE INTO kv VALUES (?,?)", (k, str(v)))
        self.db.commit()

    def put_eval(self, fen: str, limit_key: str, cp: float, engine: str):
        self.db.execute("INSERT OR REPLACE INTO evals VALUES (?,?,?,?)", (fen, limit_key, cp, engine))
        self.db.commit()


class Explorer:
    def __init__(self, cache: Cache, token: str | None = None, min_interval: float = 0.6):
        self.cache = cache
        self.token = token or os.environ.get("LICHESS_TOKEN")
        self.base_interval = min_interval
        self.min_interval = min_interval   # adapted at runtime: grows after a 429, shrinks back slowly
        self._endpoint = None              # the learned interval is remembered per endpoint in the cache
        self._ok_streak = 0
        self.rate_limited = 0
        self._last = 0.0
        self.requests = 0
        self.ssl = _ssl_context()

    def fetch(self, spec: DbSpec, board: chess.Board) -> dict:
        key = fen_key(board)
        hit = self.cache.get_explorer(spec.key, key)
        if hit is not None:
            return hit
        if not self.token or "xxxx" in self.token:
            sys.exit("LICHESS_TOKEN is not set (or is still the placeholder). "
                     "Create a token at https://lichess.org/account/oauth/token/create")
        if spec.endpoint != self._endpoint:          # resume from the interval learned in earlier runs
            self._endpoint = spec.endpoint
            saved = self.cache.get_kv(f"interval_{spec.endpoint}")
            # nothing learned yet: the lichess endpoint is known to allow roughly one request per 2 s
            default = 2.0 if spec.endpoint == "lichess" else self.base_interval
            self.min_interval = max(self.base_interval, float(saved)) if saved else default
            if saved:
                print(f"  resuming at 1 request per {self.min_interval:.1f} s (learned earlier)", file=sys.stderr)
        url = spec.query(board.fen())
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.token}",
                                                   "User-Agent": "opening-tagger/1.0"})
        last_err = ""
        body = None
        attempt = 0
        net_fail = 0                                     # consecutive network failures (Wi-Fi drop, sleep, DNS)
        while True:
            if attempt >= 6:                              # 6 server errors in a row: give up on this request
                break
            attempt += 1
            wait = self.min_interval - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            try:
                with urllib.request.urlopen(req, timeout=30, context=self.ssl) as r:
                    body = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    self.rate_limited += 1
                    self._ok_streak = 0
                    self.min_interval = min(self.min_interval * 1.5, 15.0)
                    self.cache.put_kv(f"interval_{spec.endpoint}", self.min_interval)
                    print(f"  429 (rate limited) -> waiting 60 s, then 1 request per "
                          f"{self.min_interval:.1f} s", file=sys.stderr)
                    time.sleep(60)
                    attempt -= 1                          # rate limiting is not a failure of the request
                    continue
                if e.code in (401, 403):
                    sys.exit(f"{e.code}: the Lichess token was rejected (invalid, revoked or expired). "
                             "Create a new one at https://lichess.org/account/oauth/token/create")
                last_err = f"HTTP {e.code}"
                if 500 <= e.code < 600:
                    print(f"  {last_err} from the explorer, retrying ({attempt}/6)", file=sys.stderr)
                    time.sleep(5 * attempt)
                    continue
                raise
            except (urllib.error.URLError, TimeoutError, ssl.SSLError) as e:
                last_err = str(getattr(e, "reason", e))
                if "CERTIFICATE_VERIFY_FAILED" in last_err:
                    sys.exit("SSL certificate check failed. Run: python3 -m pip install certifi "
                             "(or, for python.org Python, open 'Install Certificates.command' in "
                             "/Applications/Python 3.x), then rerun.")
                # a dropped connection is not the server's fault: wait and keep trying instead of crashing
                attempt -= 1
                net_fail += 1
                wait_s = min(300, 5 * 2 ** min(net_fail, 6))
                print(f"  network error: {last_err}; retrying in {wait_s} s (attempt {net_fail})", file=sys.stderr)
                time.sleep(wait_s)
        if body is None:
            raise RuntimeError(f"Explorer request failed after 6 attempts ({last_err}): {url}")
        self.requests += 1
        self._ok_streak += 1
        if self._ok_streak >= 300 and self.min_interval > self.base_interval:
            # 300 clean requests in a row: try going a little faster again
            self.min_interval = max(self.base_interval, self.min_interval * 0.85)
            self._ok_streak = 0
            self.cache.put_kv(f"interval_{spec.endpoint}", self.min_interval)
        self.cache.put_explorer(spec.key, key, body)
        return body


class Engine:
    """Local Stockfish. Evals are always returned from White's point of view, in pawns."""

    def __init__(self, cache: Cache, path: str, depth: int = 22, threads: int = 4, hash_mb: int = 512,
                 clamp: float = 10.0):
        self.cache = cache
        self.depth = depth
        self.clamp = clamp
        self.limit_key = f"depth{depth}"
        self.engine = chess.engine.SimpleEngine.popen_uci(path)
        self.engine.configure({k: v for k, v in {"Threads": threads, "Hash": hash_mb}.items()
                               if k in self.engine.options})
        self.name = self.engine.id.get("name", "unknown")
        if "Stockfish 19" not in self.name:
            print(f"  [warning] engine is '{self.name}'; the reference engine is Stockfish 19.", file=sys.stderr)

    def eval_white(self, board: chess.Board) -> float:
        key = fen_key(board)
        hit = self.cache.get_eval(key, self.limit_key)
        if hit is not None:
            return hit
        if board.is_checkmate():
            cp = -self.clamp if board.turn == chess.WHITE else self.clamp
        elif board.is_game_over():
            cp = 0.0
        else:
            info = self.engine.analyse(board, chess.engine.Limit(depth=self.depth))
            cp = info["score"].white().score(mate_score=100_000) / 100
            cp = max(-self.clamp, min(self.clamp, cp))
        self.cache.put_eval(key, self.limit_key, cp, self.name)
        return cp

    def close(self):
        self.engine.quit()
