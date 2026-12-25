"""Plays 9,000 matches with our own engine, and works out the formulas for app/ai/win_chance.py.
Writes app/ai/win_formulas.json. From backend/, about a minute:

    uv run python -m scripts.fit_win_chance

Run it again when engine/odds.py or the players change: then other scores are normal.
"""

import json
import math
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from random import Random

from app.engine.bowl import bowl
from app.engine.rules import apply_ball, start_innings
from scripts.play_match import load_state

MATCHES = 9000
PAIRS = [(1, 2), (2, 3), (3, 1), (2, 1), (3, 2), (1, 3)]
FILE = Path(__file__).parents[1] / "app" / "ai" / "win_formulas.json"


def play(number: int) -> tuple[list, float]:
    """(where the match stood after every over, 1 if the team that batted first won, 0.5: tie)."""
    # Here, not above: win_chance reads our file when it starts, and the first time there is none
    from app.ai.win_chance import position

    state, rng, seen = load_state(), Random(number), []
    start_innings(state, 1, *PAIRS[number % 6])
    while not state.finished:
        ball = bowl(state, rng)
        apply_ball(state, ball)
        inn = state.innings[ball.innings - 1]
        if not state.finished and (inn.current_bowler is None or inn.complete):
            seen.append(position(state))
    chase = state.innings[1]
    if chase.runs >= chase.target:
        return seen, 0
    return seen, 0.5 if chase.runs == chase.target - 1 else 1


def solve(rows: list[list[float]]) -> list[float]:
    """Three equations with three unknowns. Each row: three factors, then the result."""
    for i in range(3):
        best = max(range(i, 3), key=lambda row: abs(rows[row][i]))
        rows[i], rows[best] = rows[best], rows[i]
        rows[i] = [value / rows[i][i] for value in rows[i]]
        for other in range(3):
            if other != i:
                factor = rows[other][i]
                rows[other] = [a - factor * b for a, b in zip(rows[other], rows[i], strict=True)]
    return [row[3] for row in rows]


def fit(data: list[tuple[float, int, float]]) -> list[float]:
    """The three numbers that fit best: logistic regression, with Newton's method."""
    numbers = [0.0, 0.0, 0.0]
    for _ in range(12):  # each round comes closer. After 8 nothing changes any more
        # The tiny start value keeps it solvable if one column is always the same
        rows = [[1e-3 * (a == b) for b in range(3)] + [0.0] for a in range(3)]
        for rate, wickets, won in data:
            x = (1.0, rate, wickets)
            guess = 1 / (1 + math.exp(-sum(n * v for n, v in zip(numbers, x, strict=True))))
            weight = guess * (1 - guess)
            for a in range(3):
                rows[a][3] += (won - guess) * x[a]
                for b in range(3):
                    rows[a][b] += weight * x[a] * x[b]
        numbers = [n + step for n, step in zip(numbers, solve(rows), strict=True)]
    return [round(n, 3) for n in numbers]


def main() -> None:
    overs = defaultdict(list)
    with ProcessPoolExecutor(4) as processes:
        for seen, won in processes.map(play, range(MATCHES), chunksize=50):
            for over, rate, wickets in seen:
                overs[over].append((rate, wickets, won))
    in_order = sorted(overs, key=lambda over: [int(part) for part in over.split("-")])
    formulas = {over: fit(overs[over]) for over in in_order}
    lines = ",\n".join(f"  {json.dumps(over)}: {numbers}" for over, numbers in formulas.items())
    FILE.write_text(f"{{\n{lines}\n}}\n", encoding="utf-8", newline="\n")
    print(f"{len(formulas)} overs, into {FILE.name}")


if __name__ == "__main__":
    main()
