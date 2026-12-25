"""Turns a MatchState into plain dicts, ready for JSON. PRD 8.7.

The only place this is done, so every screen, message and Ask tool agrees.
Field names are camelCase, like the socket messages in PRD 11.5.
"""

from app.engine.best_player import best_player
from app.engine.rules import batting_order
from app.engine.types import (
    BALLS_PER_OVER,
    BatterCard,
    BowlerCard,
    InningsState,
    MatchState,
)


def scorecard(state: MatchState) -> dict:
    """The full scorecard: every innings started so far."""
    return {
        "loopNo": state.loop_no,
        "finished": state.finished,
        "result": state.result,
        "playerOfTheMatch": best_player(state),
        "innings": [innings_view(state, inn) for inn in state.innings],
    }


def innings_view(state: MatchState, inn: InningsState) -> dict:
    return {
        "number": inn.number,
        "bowlingTeam": state.teams[inn.bowling_team],
        "complete": inn.complete,
        "score": score_view(state, inn),
        "batting": [batter_view(state, inn, card) for card in inn.batters.values()],
        "yetToBat": [
            player_view(state, p.id)
            for p in batting_order(state, inn.batting_team)
            if p.id not in inn.batters
        ],
        "bowling": [bowler_view(state, card) for card in inn.bowlers.values()],
        "extras": {
            "wides": inn.wides,
            "noballs": inn.noballs,
            "total": inn.wides + inn.noballs,
        },
        "fallOfWickets": [
            {"wicket": wicket, "runs": runs, "overs": overs_text(balls)}
            for wicket, runs, balls in inn.fall_of_wickets
        ],
    }


def score_view(state: MatchState, inn: InningsState) -> dict:
    """The short score, as in the "score" part of a ball message."""
    return {
        "battingTeam": state.teams[inn.batting_team],
        "runs": inn.runs,
        "wickets": inn.wickets,
        "overs": inn.overs_text,
        "runRate": round(inn.run_rate, 2),
        "target": inn.target,
        "requiredRate": None if inn.required_rate is None else round(inn.required_rate, 2),
    }


def batter_view(state: MatchState, inn: InningsState, card: BatterCard) -> dict:
    return {
        **player_view(state, card.player_id),
        "runs": card.runs,
        "balls": card.balls,
        "fours": card.fours,
        "sixes": card.sixes,
        "strikeRate": round(card.runs * 100 / card.balls, 2) if card.balls else 0.0,
        "out": card.out,
        "howOut": card.how_out or "not out",
        "onStrike": card.player_id == inn.striker and not inn.complete,
    }


def bowler_view(state: MatchState, card: BowlerCard) -> dict:
    economy = card.runs * BALLS_PER_OVER / card.legal_balls if card.legal_balls else 0.0
    return {
        **player_view(state, card.player_id),
        "overs": overs_text(card.legal_balls),
        "runs": card.runs,
        "wickets": card.wickets,
        "economy": round(economy, 2),
        "dots": card.dots,
        "wides": card.wides,
        "noballs": card.noballs,
    }


def player_view(state: MatchState, player_id: int) -> dict:
    return {"id": player_id, "name": state.players[player_id].name}


def overs_text(legal_balls: int) -> str:
    return f"{legal_balls // BALLS_PER_OVER}.{legal_balls % BALLS_PER_OVER}"
