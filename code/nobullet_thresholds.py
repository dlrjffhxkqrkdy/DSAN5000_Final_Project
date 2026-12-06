"""One explorer request: Lichess 2000+ root game count for the given speeds, and thresholds scaled to Masters
(min_games = 100 x Lichess/Masters games, min_move_games = min_games / 10).
Writes out/lichess_nobullet_thresholds.json and prints "min_games min_move_games"."""
import json
import sys

import chess

from opening_tagger.sources import Cache, Explorer, lichess_spec, masters_spec

speeds = sys.argv[1] if len(sys.argv) > 1 else "blitz,rapid,classical"
c = Cache("cache.sqlite")
d = Explorer(c).fetch(lichess_spec(speeds=speeds), chess.Board())
m = c.get_explorer(masters_spec().key, " ".join(chess.Board().fen().split()[:4]))
n = d["white"] + d["draws"] + d["black"]
nm = m["white"] + m["draws"] + m["black"]
mg = int(round(100 * n / nm, -2))
mm = mg // 10
out = dict(games=n, masters_games=nm, ratio=n / nm, min_games=mg, min_move_games=mm, speeds=speeds)
with open("out/lichess_nobullet_thresholds.json", "w") as f:
    json.dump(out, f, indent=1)
print(f"Lichess 2000+ ({speeds}): {n:,} games = {n / nm:.0f}x Masters -> positions >= {mg:,}, moves >= {mm:,}",
      file=sys.stderr)
print(mg, mm)
