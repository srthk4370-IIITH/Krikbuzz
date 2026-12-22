from random import Random

import pytest

from app.engine.fixtures import Fixture, InningsTotal, fixture, points_table, toss


@pytest.mark.parametrize(
    ("loop_no", "expected"),
    [
        (1, Fixture(season_no=1, match_no=1, team_a=1, team_b=2)),
        (6, Fixture(season_no=1, match_no=6, team_a=1, team_b=3)),
        (7, Fixture(season_no=2, match_no=1, team_a=1, team_b=2)),
    ],
)
def test_fixture(loop_no, expected):
    assert fixture(loop_no) == expected


def test_each_pair_plays_twice_in_a_season():
    pairs = [frozenset((fixture(n).team_a, fixture(n).team_b)) for n in range(1, 7)]
    assert all(pairs.count(pair) == 2 for pair in pairs)


def test_toss_can_go_both_ways():
    rng = Random(1)
    assert {toss(fixture(1), rng) for _ in range(50)} == {(1, 2), (2, 1)}


def test_win_points_and_all_out_counts_as_20_overs():
    # Team 1 is all out for 120 in 15 overs; team 2 gets 121 in 12.3
    match = (InningsTotal(1, 2, 120, 10, 90), InningsTotal(2, 1, 121, 3, 75))
    first, _, last = points_table([match])
    assert (first.team_id, first.won, first.points) == (2, 1, 2)
    assert (last.team_id, last.lost, last.points) == (1, 1, 0)
    assert first.net_run_rate == pytest.approx(121 / 12.5 - 120 / 20)
    assert last.net_run_rate == pytest.approx(-first.net_run_rate)


def test_tie_gives_one_point_each():
    match = (InningsTotal(1, 2, 150, 5, 120), InningsTotal(2, 1, 150, 8, 120))
    points = {row.team_id: (row.tied, row.points) for row in points_table([match])}
    assert points == {1: (1, 1), 2: (1, 1), 3: (0, 0)}


def test_level_points_are_split_by_net_run_rate():
    # Every team wins once; team 3 wins by the most and team 1 by the least
    matches = [
        (InningsTotal(1, 2, 151, 5, 120), InningsTotal(2, 1, 150, 5, 120)),
        (InningsTotal(2, 3, 160, 5, 120), InningsTotal(3, 2, 150, 5, 120)),
        (InningsTotal(3, 1, 200, 5, 120), InningsTotal(1, 3, 150, 5, 120)),
    ]
    table = points_table(matches)
    assert [row.points for row in table] == [2, 2, 2]
    assert [row.team_id for row in table] == [3, 2, 1]


def test_table_before_any_match():
    assert [row.net_run_rate for row in points_table([])] == [0, 0, 0]
