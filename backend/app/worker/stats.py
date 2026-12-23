"""Keeps innings_stats and player_match_stats up to date. PRD 12.3, job 1.

The problem this file solves: the worker may process the same ball twice, if it dies just
before it moves its bookmark. So we never write "4 more". We write the total:

    runs = runs + 4    done twice: 51, wrong
    runs = 47          done twice: 47, right

The totals are ready in the state: apply_ball has counted this ball already. So this file does
no cricket. It copies numbers from the state into two tables.
"""

from app.engine.types import Ball, InningsState, MatchState
from app.models import InningsStats, PlayerMatchStats


async def save_stats(loop_id: int, state: MatchState, ball: Ball) -> None:
    """Called by loop.py after each ball. state is AFTER this ball."""
    # READ: the ball's own innings, not innings[-1]: the same trap as in ball_body
    inn = state.innings[ball.innings - 1]
    await save_innings(loop_id, inn, ball.seq)
    for player_id in players_to_save(inn, ball):
        await save_player(loop_id, state, player_id, ball.seq)


def players_to_save(inn: InningsState, ball: Ball) -> set[int]:
    """The ids of everyone whose numbers this ball may have changed."""
    # After a wicket, the batter who is out is only in the ball, and the new one only in inn.
    # Usually both pairs are the same people, and a set keeps each id once
    return {ball.batter_id, ball.non_striker_id, ball.bowler_id, inn.striker, inn.non_striker}


def player_values(state: MatchState, player_id: int) -> dict:
    """This player's columns in player_match_stats: batting, bowling or both."""
    # One row per player per T20, but an all-rounder bats in one innings and bowls in the
    # other. So we look in both, and with two separate ifs
    values = {}
    for inn in state.innings:
        if player_id in inn.batters:
            card = inn.batters[player_id]
            values |= {
                "batted": True,
                "runs": card.runs,
                "balls_faced": card.balls,
                "fours": card.fours,
                "sixes": card.sixes,
                "is_out": card.out,
                "how_out": card.how_out,
            }
        if player_id in inn.bowlers:
            card = inn.bowlers[player_id]
            values |= {
                "legal_balls_bowled": card.legal_balls,
                "runs_conceded": card.runs,
                "wickets": card.wickets,
                "wides": card.wides,
                "noballs": card.noballs,
                "dots": card.dots,
            }
    return values


async def save_innings(loop_id: int, inn: InningsState, seq: int) -> None:
    """Write this innings' totals. Doing it twice changes nothing."""
    # READ: complete, because save_player below has the same two steps.
    #   1. Make sure the row exists. defaults are only used if it has to be created.
    #   2. Update it, but only if the row is older than this ball: last_seq__lt means
    #      "last_seq less than". A repeat finds no such row, and changes nothing
    await InningsStats.get_or_create(
        loop_id=loop_id, innings=inn.number, defaults={"batting_team_id": inn.batting_team}
    )
    await InningsStats.filter(loop_id=loop_id, innings=inn.number, last_seq__lt=seq).update(
        runs=inn.runs,
        wickets=inn.wickets,
        legal_balls=inn.legal_balls,
        wides=inn.wides,
        noballs=inn.noballs,
        target=inn.target,
        last_seq=seq,
    )


async def save_player(loop_id: int, state: MatchState, player_id: int, seq: int) -> None:
    """Write one player's totals. Doing it twice changes nothing."""
    await PlayerMatchStats.get_or_create(
        loop_id=loop_id,
        player_id=player_id,
        defaults={"team_id": state.players[player_id].team_id},
    )
    # last_seq=seq arms the guard: the next time, last_seq__lt=seq finds nothing
    await PlayerMatchStats.filter(
        loop_id=loop_id, player_id=player_id, last_seq__lt=seq
    ).update(**player_values(state, player_id), last_seq=seq)
