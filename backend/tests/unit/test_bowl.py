"""Tests for odds.py, selection.py and bowl.py."""

from copy import deepcopy
from random import Random

import pytest

from app.engine.bowl import SHOT_ZONES, SPIN, bowl
from app.engine.odds import BASE_WEIGHTS, outcome_weights
from app.engine.rules import start_innings
from app.engine.selection import next_bowler
from app.engine.types import BowlerCard, MatchState
from scripts.play_match import load_state


def new_match() -> MatchState:
    state = load_state()
    start_innings(state, 1, 1, 2)
    return state


def forced_balls(outcome: str, count: int = 300):
    """The same outcome bowled many times, each with a different seed."""
    state = new_match()
    return state, [bowl(state, Random(seed), outcome) for seed in range(count)]


# ---------- Odds ----------


def test_odds_multiply_skill_phase_and_chase():
    players = load_state().players
    batter, bowler = players[1], players[10]  # skills 84 and 83
    edge = 0.01
    weights = outcome_weights(batter, bowler, over=18, required_rate=16)
    assert weights["six"] == pytest.approx(5 * (1 + 0.6 * edge) * 1.8 * 1.8)
    assert weights["wicket"] == pytest.approx(4.5 * (1 - 0.6 * edge) * 1.5 * 1.15 * 1.8)
    assert weights["dot"] == pytest.approx(33 * (1 - 0.25 * edge) * 0.85)


@pytest.mark.parametrize(("over", "one"), [(6, 36), (7, 39.6), (15, 39.6), (16, 36)])
def test_middle_overs_start_and_end(over, one):
    players = load_state().players
    weights = outcome_weights(players[1], players[10], over, None)
    assert weights["one"] == pytest.approx(one)
    assert BASE_WEIGHTS["one"] == 36  # the base numbers never change


# ---------- Next bowler ----------


def test_next_bowler_skips_the_last_bowler_and_anyone_finished():
    state = new_match()
    inn = state.innings[0]
    bowlers = [
        p.id for p in state.players.values()
        if p.team_id == 2 and p.role in ("bowler", "allrounder")
    ]
    last, finished, *free = bowlers
    inn.previous_over_bowler = last
    inn.bowlers[finished] = BowlerCard(player_id=finished, legal_balls=24)
    assert {next_bowler(state, Random(seed)) for seed in range(300)} == set(free)


# ---------- One ball ----------


def test_bowl_changes_nothing():
    state = new_match()
    before = deepcopy(state)
    bowl(state, Random(1))
    assert state == before


@pytest.mark.parametrize(
    ("outcome", "runs"),
    [("dot", 0), ("one", 1), ("two", 2), ("three", 3), ("four", 4), ("six", 6)],
)
def test_forced_runs(outcome, runs):
    _, balls = forced_balls(outcome, 20)
    assert all((b.runs_bat, b.extras, b.wicket_type) == (runs, 0, None) for b in balls)


def test_forced_extras():
    _, wides = forced_balls("wide", 20)
    assert all((b.runs_bat, b.extras, b.extra_type) == (0, 1, "wide") for b in wides)
    _, noballs = forced_balls("noball")
    assert all((b.extras, b.extra_type) == (1, "noball") for b in noballs)
    assert {b.runs_bat for b in noballs} == {0, 1, 4, 6}


def test_wickets():
    state, balls = forced_balls("wicket", 1000)
    assert {b.wicket_type for b in balls} == {"caught", "bowled", "lbw", "runout", "stumped"}
    for b in balls:
        fielder = state.players.get(b.fielder_id)
        if b.wicket_type in ("bowled", "lbw"):
            assert fielder is None
        else:
            assert fielder.team_id == 2
            assert fielder.id != b.bowler_id
        if b.wicket_type == "stumped":
            assert fielder.role == "keeper"
            assert state.players[b.bowler_id].bowl_style in SPIN
        if b.wicket_type != "runout":
            assert (b.player_out_id, b.runs_bat) == (b.batter_id, 0)
    run_outs = [b for b in balls if b.wicket_type == "runout"]
    assert {b.player_out_id for b in run_outs} == {1, 2}
    assert {b.runs_bat for b in run_outs} == {0, 1}


@pytest.mark.parametrize("outcome", ["dot", "wide", "one", "six"])
def test_zone_fits_the_shot(outcome):
    _, balls = forced_balls(outcome, 50)
    for b in balls:
        if outcome in ("dot", "wide"):
            assert b.zone is None
        else:
            assert b.zone in SHOT_ZONES[b.shot]
