"""Picks the three highlights of an innings. PRD 17.4. No AI here: only our own numbers.

At work, for an innings that ended at 164/7:

    highlights(state, inn, balls)
      best_over(inn)      18              over 18 gave 19 runs, more than any other
      top_knock(inn)      Rawat's card    61 runs off 38 balls
      best_spell(inn)     Iyer's card     3 wickets for 24 runs
      -> [{"kind": "best_over", "over": 18, "runs": 19, ...}, {...}, {...}]

The AI gets this list and writes about it (summary.py). It never chooses: it could choose wrong.

All three use max() with a key. max() alone finds the biggest thing. key= tells it what to compare:

    max(["Iyer", "Venkatesan"], key=len)        "Venkatesan": compared by length, 4 and 10
    max(cards, key=lambda card: card.runs)      the card with the most runs, not the number of runs

lambda is a small function without a name: "for a card, give card.runs".
"""

from app.engine.scorecard import batter_view, bowler_view
from app.engine.types import BatterCard, BowlerCard, InningsState, MatchState


def best_over(inn: InningsState) -> int:
    """The number of the over with the most runs. If two are equal, the earlier one."""
    # max() keeps the first one it meets, and the overs are in the order they were bowled
    return max(inn.over_runs, key=inn.over_runs.get)


def top_knock(inn: InningsState) -> BatterCard:
    """The card of the batter with the most runs. If two are equal, the one with fewer balls."""
    # Fewer balls is better, but max() wants the biggest: -38 is bigger than -45
    return max(inn.batters.values(), key=lambda card: (card.runs, -card.balls))


def best_spell(inn: InningsState) -> BowlerCard:
    """The card of the bowler with the most wickets. If two are equal, the one who gave less."""
    return max(inn.bowlers.values(), key=lambda card: (card.wickets, -card.runs))


def highlights(state: MatchState, inn: InningsState, balls: list) -> list[dict]:
    """The three highlights, with what the story cards on the website need to draw them.

    balls are this innings' balls, oldest first: rows from the database, or engine balls.
    """
    over = best_over(inn)
    batter = batter_view(state, inn, top_knock(inn))
    bowler = bowler_view(state, best_spell(inn))
    over_balls = [ball for ball in balls if ball.over == over]
    return [
        {
            "kind": "best_over",
            "over": over,
            "runs": inn.over_runs[over],
            "bowler": state.players[over_balls[0].bowler_id].name,
            "balls": [ball.runs_bat + ball.extras for ball in over_balls],
        },
        {
            "kind": "top_knock",
            **{key: batter[key] for key in ("id", "name", "runs", "balls", "fours", "sixes")},
            "out": batter["out"],
            # As in the wagon wheel: where each scoring shot went
            "shots": [
                {"zone": ball.zone, "runs": ball.runs_bat}
                for ball in balls
                if ball.batter_id == batter["id"] and ball.runs_bat and ball.zone is not None
            ],
        },
        {
            "kind": "best_spell",
            **{key: bowler[key] for key in ("id", "name", "overs", "wickets", "runs", "economy")},
            # A run out doesn't count for the bowler, as on his card
            "victims": [
                state.players[ball.player_out_id].name
                for ball in balls
                if ball.bowler_id == bowler["id"] and ball.wicket_type not in (None, "runout")
            ],
        },
    ]
