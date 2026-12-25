"""Players: player of the match, partnerships, career numbers, and what the crowd guessed.

uv run pytest tests/unit/test_players.py -q -k step1
"""

from random import Random
from types import SimpleNamespace

import pytest

from app.engine import best_player as best
from app.engine.bowl import bowl
from app.engine.rules import apply_ball, start_innings
from app.engine.scorecard import scorecard
from app.engine.types import BatterCard, BowlerCard
from app.matches.service import partnerships
from app.players.service import batting, bowling, career
from app.predictions.service import percentages
from tests.unit.test_commentary import load_state


@pytest.mark.parametrize(
    ("batter", "bowler", "points"),
    [
        (BatterCard(1, runs=60, balls=35), None, 67.25),
        (None, BowlerCard(1, wickets=3, runs=20, legal_balls=24), 77.2),
        (BatterCard(1, runs=10, balls=10), BowlerCard(1, wickets=1, runs=26, legal_balls=20), 30.5),
        (BatterCard(1), None, 0),
        (None, None, 0),
    ],
)
def test_step1_impact(batter, bowler, points):
    assert best.impact(batter, bowler) == pytest.approx(points)


def whole_match(seed: int):
    state, rng = load_state(), Random(seed)
    start_innings(state, 1, 1, 2)
    while not state.finished:
        apply_ball(state, bowl(state, rng))
    return state


@pytest.mark.parametrize("seed", range(5))
def test_step2_the_best_one_is_found(seed):
    state = whole_match(seed)
    points = {}
    for player_id in state.players:
        bat = next((inn.batters[player_id] for inn in state.innings if player_id in inn.batters), None)
        ball = next((inn.bowlers[player_id] for inn in state.innings if player_id in inn.bowlers), None)
        if bat or ball:
            points[player_id] = best.impact(bat, ball)
    found = scorecard(state)["playerOfTheMatch"]
    assert points[found["id"]] == max(points.values())
    assert found["name"] == state.players[found["id"]].name
    assert found["batting"] or found["bowling"]


def test_step2_nobody_while_it_is_going_on():
    state = load_state()
    start_innings(state, 1, 1, 2)
    assert scorecard(state)["playerOfTheMatch"] is None


def ball(batter, other, runs=0, extras=0, extra=None, out=None):
    return SimpleNamespace(
        batter_id=batter, non_striker_id=other, runs_bat=runs, extras=extras, extra_type=extra,
        wicket_type=out,
    )


def test_step3_partnerships():
    balls = [
        ball(1, 2, runs=1),
        ball(2, 1, runs=4),  # they changed ends: still the same pair
        ball(2, 1, extras=1, extra="wide"),  # a run, but not a ball
        ball(2, 1, out="bowled"),
        ball(3, 1, runs=6),
    ]
    assert partnerships(balls) == [
        {"batterIds": [1, 2], "runs": 6, "balls": 3, "out": True},
        {"batterIds": [3, 1], "runs": 6, "balls": 1, "out": False},
    ]
    assert partnerships([]) == []


def row(**values):
    empty = dict.fromkeys(
        ("runs", "balls_faced", "fours", "sixes", "legal_balls_bowled", "runs_conceded",
         "wickets", "dots"), 0,
    )
    return SimpleNamespace(**empty | {"batted": False, "is_out": False} | values)


BATTED = [
    row(batted=True, runs=50, balls_faced=30, fours=4, sixes=2, is_out=True),
    row(batted=True, runs=22, balls_faced=20, fours=1, is_out=False),
    row(),  # he was in the team, but never came in: this must not count as an innings
]


def test_step4_batting():
    assert batting(BATTED) == {
        "innings": 2, "runs": 72, "highest": 50, "average": 72.0, "strikeRate": 144.0,
        "fours": 5, "sixes": 2, "fifties": 1,
    }


def test_step4_nothing_to_divide_by():
    never_out = batting([row(batted=True, runs=5, balls_faced=4)])
    assert (never_out["average"], never_out["strikeRate"]) == (None, 125.0)
    no_ball = batting([row(batted=True)])  # run out before he faced one
    assert (no_ball["strikeRate"], no_ball["runs"]) == (0.0, 0)
    assert batting([row()]) is None
    assert career([]) == {"batting": None, "bowling": None}


def test_bowling():
    rows = [
        row(legal_balls_bowled=24, runs_conceded=20, wickets=3, dots=10),
        row(legal_balls_bowled=20, runs_conceded=18, wickets=3, dots=8),
        row(),
    ]
    assert bowling(rows) == {
        "innings": 2, "overs": "7.2", "wickets": 6, "economy": 5.18, "best": "3/18", "dots": 18,
    }


def test_step6_percentages():
    assert percentages({"0-5": 1, "6-10": 3}) == {"0-5": 25, "6-10": 75, "11+": 0}
    assert percentages({"11+": 3}) == {"0-5": 0, "6-10": 0, "11+": 100}
    assert percentages({"0-5": 1, "6-10": 1}) is None, "Only 2 guesses: too few"
    assert percentages({}) is None
