import pytest

from app.engine.rules import apply_ball, batting_order, events_for, start_innings
from app.engine.types import Ball, InningsState, MatchState, Player

# Team 1 has players 1 to 11, team 2 has players 21 to 31. The last six of each can bowl.


def make_team(team_id: int, first_id: int, letter: str) -> dict[int, Player]:
    return {
        first_id + i: Player(
            id=first_id + i,
            name=f"{letter}{i + 1}",
            team_id=team_id,
            role="bowler" if i >= 5 else "keeper" if i == 4 else "batter",
            batting_order=i + 1,
            bat_hand="right",
            bowl_style="medium" if i >= 5 else None,
            bat_skill=50,
            bowl_skill=50,
            quirk="",
        )
        for i in range(11)
    }


def make_state() -> MatchState:
    """A match with both teams and no innings started."""
    return MatchState(
        loop_no=1,
        teams={1: "Team A", 2: "Team B"},
        players=make_team(1, 1, "A") | make_team(2, 21, "B"),
    )


def make_ball(**changes) -> Ball:
    """A dot ball from player 31 to player 1. Pass only what is different."""
    values = {
        "seq": 1, "loop_no": 1, "innings": 1, "over": 1, "ball": 1,
        "batter_id": 1, "non_striker_id": 2, "bowler_id": 31,
        "runs_bat": 0, "extras": 0, "extra_type": None,
        "wicket_type": None, "player_out_id": None, "fielder_id": None,
        "shot": None, "zone": None,
    }
    return Ball(**(values | changes))


WIDE = {"extras": 1, "extra_type": "wide"}
NO_BALL = {"extras": 1, "extra_type": "noball"}


def first_innings(**changes) -> tuple[MatchState, InningsState]:
    """Team 1 batting first. Pass values to jump ahead, such as legal_balls=5."""
    state = make_state()
    start_innings(state, 1, 1, 2)
    return state, set_values(state.innings[0], changes)


def chase(target: int, **changes) -> tuple[MatchState, InningsState]:
    """Team 1 batting second, chasing target."""
    state = make_state()
    start_innings(state, 1, 2, 1)
    start_innings(state, 2, 1, 2, target)
    return state, set_values(state.innings[1], changes)


def set_values(inn: InningsState, changes: dict) -> InningsState:
    for name, value in changes.items():
        setattr(inn, name, value)
    return inn


def play(state: MatchState, **changes) -> Ball:
    """Bowl one ball to whoever is on strike now, and apply it."""
    inn = state.innings[-1]
    ball = make_ball(**({
        "seq": state.last_seq + 1,
        "innings": inn.number,
        "over": inn.current_over,
        "ball": inn.legal_balls % 6 + 1,
        "batter_id": inn.striker,
        "non_striker_id": inn.non_striker,
    } | changes))
    apply_ball(state, ball)
    return ball


# ---------- Starting an innings ----------


def test_batting_order_is_sorted_and_one_team_only():
    state = make_state()
    state.players = dict(reversed(state.players.items()))
    assert [p.id for p in batting_order(state, 2)] == list(range(21, 32))


def test_start_innings_puts_openers_in():
    _, inn = first_innings()
    assert (inn.batting_team, inn.bowling_team) == (1, 2)
    assert (inn.striker, inn.non_striker) == (1, 2)
    assert set(inn.batters) == {1, 2}
    assert inn.target is None


# ---------- Every row of PRD 8.3 ----------


@pytest.mark.parametrize("runs", range(7))
def test_runs_off_the_bat(runs):
    state, inn = first_innings()
    play(state, runs_bat=runs)
    batter, bowler = inn.batters[1], inn.bowlers[31]
    assert (inn.runs, inn.legal_balls) == (runs, 1)
    assert (batter.runs, batter.balls) == (runs, 1)
    assert (batter.fours, batter.sixes) == (int(runs == 4), int(runs == 6))
    assert (bowler.runs, bowler.legal_balls, bowler.dots) == (runs, 1, int(runs == 0))


def test_wide():
    state, inn = first_innings()
    play(state, **WIDE)
    batter, bowler = inn.batters[1], inn.bowlers[31]
    assert (inn.runs, inn.legal_balls, inn.wides) == (1, 0, 1)
    assert (batter.runs, batter.balls) == (0, 0)
    assert (bowler.runs, bowler.legal_balls, bowler.wides, bowler.dots) == (1, 0, 1, 0)
    assert inn.striker == 1


@pytest.mark.parametrize("runs", [0, 1, 4, 6])
def test_no_ball(runs):
    state, inn = first_innings()
    play(state, runs_bat=runs, **NO_BALL)
    batter, bowler = inn.batters[1], inn.bowlers[31]
    assert (inn.runs, inn.legal_balls, inn.noballs) == (runs + 1, 0, 1)
    assert (batter.runs, batter.balls) == (runs, 1)
    assert (bowler.runs, bowler.legal_balls, bowler.noballs, bowler.dots) == (runs + 1, 0, 1, 0)


@pytest.mark.parametrize(
    ("wicket_type", "how_out"),
    [
        ("bowled", "b B11"),
        ("caught", "c B5 b B11"),
        ("lbw", "lbw b B11"),
        ("stumped", "st B5 b B11"),
    ],
)
def test_wicket_for_the_bowler(wicket_type, how_out):
    state, inn = first_innings()
    play(state, wicket_type=wicket_type, player_out_id=1, fielder_id=25)
    assert (inn.runs, inn.wickets, inn.legal_balls) == (0, 1, 1)
    assert (inn.batters[1].out, inn.batters[1].how_out) == (True, how_out)
    assert inn.batters[1].balls == 1
    assert inn.bowlers[31].wickets == 1
    assert (inn.striker, inn.non_striker) == (3, 2)
    assert inn.fall_of_wickets == [(1, 0, 1)]


@pytest.mark.parametrize("runs", [0, 1])
def test_run_out_is_not_the_bowlers(runs):
    state, inn = first_innings()
    play(state, runs_bat=runs, wicket_type="runout", player_out_id=1, fielder_id=25)
    assert (inn.runs, inn.wickets, inn.legal_balls) == (runs, 1, 1)
    assert (inn.batters[1].runs, inn.batters[1].balls) == (runs, 1)
    assert (inn.bowlers[31].runs, inn.bowlers[31].wickets) == (runs, 0)
    assert inn.batters[1].how_out == "run out (B5)"


def test_over_runs_and_last_seq():
    state, inn = first_innings(legal_balls=6)
    play(state, seq=8, **WIDE)
    play(state, seq=9, runs_bat=4)
    assert inn.over_runs == {2: 5}
    assert state.last_seq == 9


# ---------- Strike and end of over ----------


def test_single_swaps_strike():
    state, inn = first_innings()
    play(state, runs_bat=1)
    assert (inn.striker, inn.non_striker) == (2, 1)


def test_single_off_last_ball_keeps_strike():
    state, inn = first_innings(legal_balls=5)
    play(state, runs_bat=1)
    assert inn.striker == 1


def test_end_of_over_swaps_strike_and_clears_the_bowler():
    state, inn = first_innings(legal_balls=5)
    play(state)
    assert inn.striker == 2
    assert (inn.previous_over_bowler, inn.current_bowler) == (31, None)


def test_wide_at_start_of_over_does_not_end_the_over():
    state, inn = first_innings(legal_balls=6)
    play(state, **WIDE)
    assert (inn.striker, inn.current_bowler) == (1, 31)


def test_wide_mid_over_does_not_count():
    state, inn = first_innings(legal_balls=45, runs=50, wickets=2)
    play(state, **WIDE)
    assert (inn.runs, inn.wickets, inn.overs_text, inn.current_over) == (51, 2, "7.3", 8)


def test_non_striker_run_out_after_a_single():
    """The new batter comes in at the other end, then the ends swap."""
    state, inn = first_innings()
    play(state, runs_bat=1, wicket_type="runout", player_out_id=2, fielder_id=25)
    assert (inn.striker, inn.non_striker) == (3, 1)


# ---------- End of innings and match ----------


def test_all_out_opens_innings_two():
    state, inn = first_innings()
    play(state, runs_bat=4)
    for _ in range(9):
        play(state, wicket_type="bowled", player_out_id=inn.striker)
    assert 11 in (inn.striker, inn.non_striker)  # the last batter is in
    assert not inn.complete
    play(state, wicket_type="bowled", player_out_id=inn.striker)
    assert (inn.wickets, inn.complete, len(inn.batters)) == (10, True, 11)
    second = state.innings[1]
    assert (second.batting_team, second.bowling_team, second.target) == (2, 1, 5)
    assert (second.striker, second.non_striker) == (21, 22)
    assert not state.finished


def test_twenty_overs_ends_the_innings():
    state, inn = first_innings(legal_balls=119)
    play(state, **WIDE)
    assert not inn.complete
    play(state)
    assert inn.complete
    assert len(state.innings) == 2


def test_chase_goes_on_when_nothing_has_ended_it():
    state, inn = chase(100, runs=90, legal_balls=50)
    play(state)
    assert (inn.complete, state.finished, state.result) == (False, False, None)


@pytest.mark.parametrize(
    ("before", "ball", "result"),
    [
        ({"runs": 97, "legal_balls": 50, "wickets": 3}, {"runs_bat": 4}, "Team A won by 7 wickets"),
        ({"runs": 99, "legal_balls": 50, "wickets": 9}, WIDE, "Team A won by 1 wicket"),
        ({"runs": 98, "legal_balls": 119}, {"runs_bat": 1}, "Match tied"),
        ({"runs": 90, "legal_balls": 119}, {}, "Team B won by 9 runs"),
        ({"runs": 98, "legal_balls": 119}, {}, "Team B won by 1 run"),
    ],
    ids=["target reached mid-over", "win on a wide", "tie", "lost by 9", "lost by 1"],
)
def test_result(before, ball, result):
    state, inn = chase(100, **before)
    play(state, **ball)
    assert (state.result, state.finished, inn.complete) == (result, True, True)


# ---------- Events ----------


@pytest.mark.parametrize(
    ("runs_before", "runs", "events"),
    [
        (10, 4, ["four"]),
        (10, 6, ["six"]),
        (10, 2, []),
        (49, 1, ["fifty"]),
        (46, 4, ["four", "fifty"]),
        (50, 1, []),
        (99, 1, ["hundred"]),
    ],
)
def test_run_events(runs_before, runs, events):
    state, inn = first_innings(legal_balls=2)
    inn.batters[1].runs = runs_before
    assert events_for(state, play(state, runs_bat=runs)) == events


def test_new_loop_only_on_the_first_ball():
    state, _ = first_innings()
    assert events_for(state, play(state, **WIDE)) == ["new_loop"]
    assert events_for(state, play(state)) == []


def test_events_of_the_last_ball_of_innings_one():
    """The state already points at innings 2 here."""
    state, inn = first_innings(legal_balls=119, wickets=4)
    ball = play(state, wicket_type="bowled", player_out_id=inn.striker)
    assert events_for(state, ball) == ["wicket", "over_end", "innings_end"]


def test_events_of_the_last_ball_of_the_match():
    state, _ = chase(100, runs=98, legal_balls=50)
    assert events_for(state, play(state, runs_bat=4)) == ["four", "innings_end", "match_end"]
