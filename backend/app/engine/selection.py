"""Who bowls the next over. PRD 8.6. The next batter is chosen in rules.py."""

from random import Random

from app.engine.rules import batting_order
from app.engine.types import BALLS_PER_OVER, InningsState, MatchState

MAX_BOWLER_OVERS = 4


def next_bowler(state: MatchState, rng: Random) -> int:
    """Player id of the next over's bowler. Changes nothing."""
    inn = state.innings[-1]
    team = batting_order(state, inn.bowling_team)
    bowlers = [
        p
        for p in team
        if p.role in ("bowler", "allrounder")
        and p.id != inn.previous_over_bowler
        and overs_left(inn, p.id) > 0
    ]
    weights = [p.bowl_skill * overs_left(inn, p.id) for p in bowlers]
    return rng.choices(bowlers, weights=weights)[0].id


def overs_left(inn: InningsState, player_id: int) -> int:
    """How many of the 4 overs this bowler still has."""
    card = inn.bowlers.get(player_id)
    bowled = card.legal_balls // BALLS_PER_OVER if card else 0
    return MAX_BOWLER_OVERS - bowled
