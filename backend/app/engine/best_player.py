"""Player of the match: the one with the most impact, by a formula. No AI, so it's never a surprise.

    Rawat made 60 off 35                    60 + half of (60 - 1.3 x 35)              = 67.25
    Bose took 3 for 20 in 4 overs           3 x 22 + (1.3 x 24 - 20)                  = 77.2
    An all-rounder gets both added up

1.3 is what an average ball costs here (about 156 in 120 balls). So runs count for themselves, and
fast ones count more; a bowler gets something for each wicket and each run fewer than usual.
"""

from app.engine.types import BatterCard, BowlerCard, MatchState

PER_BALL = 1.3
PER_WICKET = 22


def impact(batter: BatterCard | None, bowler: BowlerCard | None) -> float:
    """The points of one player. None: they didn't bat, or didn't bowl."""
    points = 0.0
    if batter:
        points += batter.runs + 0.5 * (batter.runs - PER_BALL * batter.balls)
    if bowler:
        points += PER_WICKET * bowler.wickets + PER_BALL * bowler.legal_balls - bowler.runs
    return points


def best_player(state: MatchState) -> dict | None:
    """The player of a finished T20, ready for the scorecard. None while it's still going on."""
    if not state.finished:
        return None
    batters, bowlers = {}, {}  # player id -> their card. Everybody bats and bowls in one innings
    for inn in state.innings:
        batters |= inn.batters
        bowlers |= inn.bowlers

    everyone = batters.keys() | bowlers.keys()
    # .get gives None for who never bowled, or never batted. Equal points: the lower id, so that
    # it is always the same one
    best = max(
        everyone, key=lambda one: (impact(batters.get(one), bowlers.get(one)), -one)
    )
    bat, bowl = batters.get(best), bowlers.get(best)
    return {
        "id": best,
        "name": state.players[best].name,
        "team": state.teams[state.players[best].team_id],
        "batting": f"{bat.runs}{'' if bat.out else '*'} ({bat.balls})" if bat else None,
        "bowling": f"{bowl.wickets}/{bowl.runs}" if bowl else None,
    }
