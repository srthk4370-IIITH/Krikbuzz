"""Plays 20 full matches and checks that no rule is ever broken."""

import json
from random import Random
from statistics import mean

import pytest

from app.engine.bowl import bowl
from app.engine.rules import apply_ball, start_innings
from app.engine.scorecard import scorecard
from app.engine.types import Ball, MatchState
from scripts.play_match import load_state

MATCHES = 20


def play(seed: int) -> tuple[MatchState, list[Ball]]:
    """One full match, and every ball bowled in it."""
    rng, state, balls = Random(seed), load_state(), []
    start_innings(state, 1, 1, 2)
    while not state.finished:
        ball = bowl(state, rng)
        balls.append(ball)
        apply_ball(state, ball)
    return state, balls


@pytest.fixture(scope="module")
def matches() -> list[tuple[MatchState, list[Ball]]]:
    return [play(seed) for seed in range(MATCHES)]


def test_innings_limits(matches):
    for state, _ in matches:
        assert len(state.innings) == 2
        for inn in state.innings:
            assert inn.complete
            assert inn.wickets <= 10
            assert inn.legal_balls <= 120


def test_totals_agree(matches):
    for state, _ in matches:
        for inn in state.innings:
            extras = inn.wides + inn.noballs
            assert inn.runs == sum(b.runs for b in inn.batters.values()) + extras
            assert inn.runs == sum(b.runs for b in inn.bowlers.values())
            assert inn.runs == sum(inn.over_runs.values())
            assert inn.wickets == sum(b.out for b in inn.batters.values())


def test_bowler_limits(matches):
    for state, balls in matches:
        for inn in state.innings:
            assert all(b.legal_balls <= 24 for b in inn.bowlers.values())
            overs = {}
            for ball in balls:
                if ball.innings == inn.number:
                    overs.setdefault(ball.over, set()).add(ball.bowler_id)
            assert all(len(bowlers) == 1 for bowlers in overs.values())
            assert all(overs[n] != overs[n + 1] for n in range(1, len(overs)))


def test_average_score_is_realistic(matches):
    assert 140 <= mean(state.innings[0].runs for state, _ in matches) <= 175


def test_same_seed_gives_the_same_match(matches):
    assert play(0) == matches[0]


def test_state_can_be_rebuilt_from_the_balls(matches):
    """What the backends and worker do after a restart."""
    for state, balls in matches:
        rebuilt = load_state()
        start_innings(rebuilt, 1, 1, 2)
        for ball in balls:
            apply_ball(rebuilt, ball)
        assert rebuilt == state


def test_scorecard_agrees_and_is_json(matches):
    for state, _ in matches:
        card = scorecard(state)
        assert json.loads(json.dumps(card)) == card
        assert card["result"] == state.result
        for view, inn in zip(card["innings"], state.innings, strict=True):
            assert (view["score"]["runs"], view["score"]["wickets"]) == (inn.runs, inn.wickets)
            assert len(view["batting"]) + len(view["yetToBat"]) == 11
            assert len(view["fallOfWickets"]) == inn.wickets
