"""The 27-tag opening taxonomy.

All three axes are measured from the point of view of the side making the move (the mover):
  - White to move: "mover win" = White win, "opponent win" = Black win
  - Black to move: "mover win" = Black win, "opponent win" = White win
so the same tag means the same thing for White's and Black's moves.

Axis 1. Pick rate : H high (>= 66%, consensus move) / M medium (15-66%, real alternative) / L low (< 15%, sideline)
                    The low cut was 33% originally; it was lowered to 15% because 37% of positions have no
                    consensus move, and 33% pushed main alternatives (1...e5, 1...d5, French 3.Nd2) into 'low'.
Axis 2. Eval      : U up (> +0.10) / S stable (within ±0.10) / D down (< -0.10), mover POV, pawns
Axis 3. Result    : W mover win / R draw / L opponent win
                    default (relative mode): the outcome whose share rose the most vs. the parent position
                    absolute mode: the outcome with the largest share
"""
from __future__ import annotations

from dataclasses import dataclass

PICK_HIGH = 0.66
PICK_LOW = 0.15
EVAL_BAND = 0.10

PICK_LABEL = {"H": "High pick rate", "M": "Medium pick rate", "L": "Low pick rate"}
EVAL_LABEL = {"U": "Eval up", "S": "Eval stable", "D": "Eval down"}
RESULT_LABEL = {"W": "Mover wins", "R": "Draws", "L": "Opponent wins"}


@dataclass(frozen=True)
class Tag:
    code: str      # e.g. "LDW"
    name: str      # short annotation shown next to the move
    desc: str      # one-sentence explanation

    @property
    def axes(self) -> str:
        p, e, r = self.code
        return f"{PICK_LABEL[p]} · {EVAL_LABEL[e]} · {RESULT_LABEL[r]}"


_T = [
    # ── High pick rate: main lines ───────────────────────
    ("HUW", "Royal Road", "Everyone plays it, the engine likes it, and it scores. The main line done right."),
    ("HUR", "Initiative Draw Weapon", "Seizes the initiative while steering the game toward a draw."),
    ("HUL", "Engine-Only Highway", "Better on paper, but the opponent scores more in practice; precise follow-up needed."),
    ("HSW", "Proven Workhorse", "Keeps the evaluation and scores well. The standard move."),
    ("HSR", "Solid Main Line", "Holds the balance and heads for a draw. Textbook theory."),
    ("HSL", "Tricky Main Line", "Sound, but the opponent scores better in practice. Risky without preparation."),
    ("HDW", "Practical Favorite", "The engine is lukewarm, yet the crowd plays it and wins. Practice beats theory."),
    ("HDR", "Habitual Choice", "Concedes a little eval but is played out of habit; drifts toward a draw."),
    ("HDL", "Popular Mistake", "Widely played, yet both eval and results suffer. First thing to fix in a repertoire."),
    # ── Medium pick rate: main alternatives ──────────────
    ("MUW", "Rising Alternative", "A serious rival to the main line, good in both eval and results."),
    ("MUR", "Sturdy Alternative", "Improves the eval and makes it easy to close out a draw."),
    ("MUL", "Precision-Demanding Alternative", "Theoretically better but practically worse. Know the follow-up."),
    ("MSW", "Proven Alternative", "No eval cost and good practical results."),
    ("MSR", "Balanced Alternative", "Neutral in both eval and results. A safe choice."),
    ("MSL", "Difficult Alternative", "Sound, but hard to handle over the board."),
    ("MDW", "Practical Gamble", "Gives up some theory and is repaid in practical results."),
    ("MDR", "Holding Alternative", "Concedes eval but holds the draw."),
    ("MDL", "Not Recommended", "Worse in both eval and results."),
    # ── Low pick rate: sidelines ─────────────────────────
    ("LUW", "Hidden Gem", "Rarely played, yet the engine and the results both like it. A novelty candidate."),
    ("LUR", "Hidden Draw Weapon", "Rare, but improves the eval while securing a draw."),
    ("LUL", "Theory-Only Sideline", "The engine likes it, the results do not. Check sample size and difficulty."),
    ("LSW", "Sound Offbeat Try", "Leads the opponent off the beaten path at no eval cost, and wins."),
    ("LSR", "Quiet Sideline", "A rare, sound choice that heads for a draw."),
    ("LSL", "Pointless Sideline", "Sound, but the results give no reason to play it."),
    ("LDW", "Surprise Weapon", "Accepts a theoretical concession or sets a trap; deadly if the opponent is unprepared."),
    ("LDR", "Escape Sideline", "A rare move that gives up eval to steer toward a draw."),
    ("LDL", "Dubious (?!)", "Rare, worse by the engine, and worse in practice."),
]

TAGS: dict[str, Tag] = {c: Tag(c, n, d) for c, n, d in _T}
assert len(TAGS) == 27


def pick_bucket(rate: float, high: float = PICK_HIGH, low: float = PICK_LOW) -> str:
    if rate >= high:
        return "H"
    if rate < low:
        return "L"
    return "M"


def eval_bucket(delta: float, band: float = EVAL_BAND) -> str:
    if delta > band:
        return "U"
    if delta < -band:
        return "D"
    return "S"


def result_bucket(mine: float, draw: float, theirs: float) -> str:
    """Largest value wins. Ties are broken conservatively: draw > opponent win > mover win.
    Works for both shares (absolute mode) and lifts vs. the parent (relative mode)."""
    best = max(mine, draw, theirs)
    if draw == best:
        return "R"
    if theirs == best:
        return "L"
    return "W"


def classify(pick_rate: float, eval_delta: float, mine: float, draw: float, theirs: float,
             band: float = EVAL_BAND, low: float = PICK_LOW) -> Tag:
    return TAGS[pick_bucket(pick_rate, low=low) + eval_bucket(eval_delta, band) + result_bucket(mine, draw, theirs)]
