"""Who bowls the next over. PRD 8.6. The next batter is chosen in rules.py."""

from random import Random

from app.engine.rules import batting_order
from app.engine.types import BALLS_PER_OVER, InningsState, MatchState

MAX_BOWLER_OVERS = 4


def next_bowler(state: MatchState, rng: Random) -> int:
    """Player id of the next over's bowler. Changes nothing."""
    inn = state.innings[-1]
    team = batting_order(state, inn.bowling_team)

    # TODO: keep the players who can bowl now: bowl_style is not None,
    #       not inn.previous_over_bowler, and overs_left is more than 0
    # TODO: find the most overs any of them has left, and keep only the players
    #       with that many. This is what avoids the over-20 trap
    # TODO: pick one with rng.choices, using bowl_skill as the weights.
    #       It returns a list, so take [0]. Return the player's id
    raise NotImplementedError


def overs_left(inn: InningsState, player_id: int) -> int:
    """How many of the 4 overs this bowler still has."""
    card = inn.bowlers.get(player_id)
    bowled = card.legal_balls // BALLS_PER_OVER if card else 0
    return MAX_BOWLER_OVERS - bowled
