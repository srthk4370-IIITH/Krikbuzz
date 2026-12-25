"""Points and winners. PRD 15.4.  uv run pytest tests/unit/test_predictions.py -q"""

import asyncio
import os
from types import SimpleNamespace

import pytest

# app.config needs these two. They are never used here, and never replace real ones
os.environ.setdefault("DATABASE_URL", "postgres://unused")
os.environ.setdefault("INTERNAL_KEY", "unused")

from app.errors import AppError
from app.predictions import routes
from app.worker import scoring
from app.worker.finish import winner_id
from app.worker.scoring import bucket_for, points_for


@pytest.mark.parametrize(
    ("runs", "bucket"),
    [(0, "0-5"), (5, "0-5"), (6, "6-10"), (10, "6-10"), (11, "11+"), (36, "11+")],
)
def test_bucket_for(runs, bucket):
    assert bucket_for(runs) == bucket


@pytest.mark.parametrize(
    ("guess", "actual", "points"),
    [
        ("0-5", "0-5", 10),
        ("6-10", "6-10", 10),
        ("11+", "11+", 10),
        ("0-5", "6-10", 3),
        ("11+", "6-10", 3),
        ("6-10", "0-5", 3),
        ("6-10", "11+", 3),
        ("0-5", "11+", 0),
        ("11+", "0-5", 0),
    ],
)
def test_points_for(guess, actual, points):
    assert points_for(guess, actual) == points


def test_score_over_tells_the_fans_the_result(monkeypatch):
    """The website finds its fan's own points in this message."""
    updates, sent = {}, []

    class Rows:
        def __init__(self, **which):
            assert which["status"] == "pending"
            self.guess = which["bucket"]

        async def update(self, **values):
            updates[self.guess] = values["points"]

    async def leaderboard(loop_id, limit):
        return [{"rank": 1, "user_id": "x7Kp", "name": "Asha", "points": 10, "exact": 1}]

    async def tell(message):
        sent.append(message)

    monkeypatch.setattr(scoring.Prediction, "filter", Rows)
    monkeypatch.setattr(scoring, "leaderboard", leaderboard)
    monkeypatch.setattr(scoring, "tell_fans", tell)
    inn = SimpleNamespace(current_bowler=None, complete=False, over_runs={12: 8})
    state = SimpleNamespace(innings=[inn], loop_no=57)
    asyncio.run(scoring.score_over(9, state, SimpleNamespace(innings=1, over=12)))

    points = {"0-5": 3, "6-10": 10, "11+": 3}
    assert updates == points
    assert sent[0] | {"top": None} == {
        "type": "leaderboard", "loopNo": 57, "innings": 1, "over": 12,
        "runs": 8, "points": points, "top": None,
    }


@pytest.mark.parametrize(
    ("runs", "winner"), [(161, 2), (165, 2), (160, None), (159, 1), (80, 1)]
)
def test_winner(runs, winner):
    # Team 1 made 160, so team 2 needs 161
    second = SimpleNamespace(runs=runs, target=161, batting_team=2, bowling_team=1)
    assert winner_id(SimpleNamespace(innings=[None, second])) == winner


def test_no_guesses_while_the_match_is_paused(monkeypatch):
    monkeypatch.setattr(routes, "live", SimpleNamespace(status="paused"))
    body = routes.PredictionBody(innings=1, over=5, bucket="0-5")
    with pytest.raises(AppError) as caught:
        asyncio.run(routes.predict("demo", body, SimpleNamespace(id="x7Kp")))
    assert (caught.value.status, caught.value.code) == (503, "MATCH_PAUSED")
