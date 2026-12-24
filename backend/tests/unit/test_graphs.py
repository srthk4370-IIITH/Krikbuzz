"""innings_graphs and innings_total. PRD 13.3.  uv run pytest tests/unit/test_graphs.py -q"""

import os
from types import SimpleNamespace

# app.config needs these two. They are never used here, and never replace real ones
os.environ.setdefault("DATABASE_URL", "postgres://unused")
os.environ.setdefault("INTERNAL_KEY", "unused")

from app.engine.fixtures import InningsTotal
from app.matches.service import innings_graphs, innings_total


def ball(over, runs_bat=0, extras=0, wicket_type=None, zone=None):
    return SimpleNamespace(
        over=over, runs_bat=runs_bat, extras=extras, wicket_type=wicket_type, zone=zone, batter_id=4
    )


def test_manhattan_and_worm():
    balls = [
        ball(1, runs_bat=4),
        ball(1, extras=1),  # a wide counts for the over
        ball(1, wicket_type="bowled"),
        ball(2, wicket_type="lbw"),
        ball(3, runs_bat=6),
        ball(3, runs_bat=2, wicket_type="runout"),
    ]
    graphs = innings_graphs(balls)
    assert graphs["manhattan"] == [
        {"over": 1, "runs": 5, "wickets": 1},
        {"over": 2, "runs": 0, "wickets": 1},  # an over without runs is there too
        {"over": 3, "runs": 8, "wickets": 1},
    ]
    assert graphs["worm"] == [
        {"over": 1, "total": 5},
        {"over": 2, "total": 5},
        {"over": 3, "total": 13},
    ]


def test_wagon_wheel_only_has_shots_that_scored():
    balls = [ball(1, runs_bat=4, zone=3), ball(1, zone=5), ball(1, extras=1)]
    assert innings_graphs(balls)["wagonWheel"] == [{"batterId": 4, "zone": 3, "runs": 4}]


def test_innings_total():
    first = SimpleNamespace(batting_team_id=1, runs=160, wickets=7, legal_balls=120)
    second = SimpleNamespace(batting_team_id=2, runs=161, wickets=3, legal_balls=110)
    assert innings_total(second, first) == InningsTotal(
        batting_team=2, bowling_team=1, runs=161, wickets=3, legal_balls=110
    )
