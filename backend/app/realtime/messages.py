"""Builds the JSON of every live message. PRD 11.5. The only place that does it.

READ: these are plain functions: a state goes in, a dict comes out. No database, Redis or
sockets here. The REST API will use ball_message too, so both always look the same.
"""

import json
from datetime import datetime

from app.ai.templates import HINGLISH, template_line
from app.engine.rules import events_for, is_legal
from app.engine.scorecard import batter_view, bowler_view, player_view, score_view
from app.engine.types import Ball, InningsState, MatchState

SHOTS = {1: "drive", 2: "cut", 3: "pull", 4: "sweep", 5: "flick", 6: "loft", 7: "defend",
         8: "edge"}
LOUD = {"four", "six", "wicket", "fifty", "hundred", "match_end"}  # events worth shouting about


def score_part(state: MatchState, inn: InningsState, short_names: dict[int, str]) -> dict:
    # READ: the scorecard uses full team names. Live messages use short ones, such as CTC
    return {**score_view(state, inn), "battingTeam": short_names[inn.batting_team]}


def ball_message(
    state: MatchState, ball: Ball, bowled_at: datetime, short_names: dict[int, str]
) -> dict:
    """Call it after apply_ball, with the state that already includes this ball."""
    # READ: the trap from PRD 8.3. After the last ball of innings 1, the newest innings is
    # innings 2, so take the innings this ball belongs to
    inn = state.innings[ball.innings - 1]
    events = events_for(state, ball)

    wicket = None
    if ball.wicket_type is not None:
        wicket = {
            "type": ball.wicket_type,
            "playerOut": player_view(state, ball.player_out_id),
            "fielder": player_view(state, ball.fielder_id) if ball.fielder_id else None,
        }

    return {
        "type": "ball",
        "seq": ball.seq,
        "matchId": "demo",
        "loopNo": ball.loop_no,
        "innings": ball.innings,
        "over": ball.over,
        "ball": ball.ball,
        "legal": is_legal(ball),
        "batter": player_view(state, ball.batter_id),
        "nonStriker": player_view(state, ball.non_striker_id),
        "bowler": player_view(state, ball.bowler_id),
        "runsBat": ball.runs_bat,
        "extras": ball.extras,
        "extraType": ball.extra_type,
        "wicket": wicket,
        "shot": SHOTS.get(ball.shot),
        "zone": ball.zone,
        "score": score_part(state, inn, short_names),
        "commentary": {
            "text": template_line(state, ball),
            "hinglish": template_line(state, ball, HINGLISH),  # the fan picks one of the two
            "source": "template",
            "voice": "loud" if LOUD.intersection(events) else "calm",
        },
        "events": events,
        "at": bowled_at.isoformat(),
    }


def snapshot_message(
    state: MatchState | None,
    short_names: dict[int, str],
    latest_seq: int,
    status: str,
    missed: int,
    truncated: bool,
) -> dict:
    """The first message on every connection: the score right now."""
    message = {
        "type": "snapshot",
        "matchId": "demo",
        "loopNo": None,
        "latestSeq": latest_seq,
        "status": status,
        "missed": missed,  # how many missed balls follow this message
        "truncated": truncated,  # True: some missed balls are too old for the window
        "score": None,
        "batters": [],
        "bowler": None,
        "nextPrediction": None,
    }
    if state is None:  # READ: only before the very first ball of all
        return message

    inn = state.innings[-1]  # here we do want the newest innings
    bowler = inn.bowlers.get(inn.current_bowler or inn.previous_over_bowler)
    open_over = state.next_prediction
    return message | {
        "loopNo": state.loop_no,
        "score": score_part(state, inn, short_names),
        "batters": [
            batter_view(state, inn, inn.batters[player_id])
            for player_id in (inn.striker, inn.non_striker)
        ],
        "bowler": bowler_view(state, bowler) if bowler else None,
        "nextPrediction": (
            {"innings": open_over[0], "over": open_over[1]} if open_over else None
        ),
    }


def heartbeat_text(latest_seq: int) -> str:
    """Sent to a fan when there was nothing else to send. It means "still here".

    READ: latestSeq is a safety net. If a phone's newest ball is older than this, it missed
    something, so it should reconnect with since=...
    """
    return json.dumps({"type": "heartbeat", "latestSeq": latest_seq})
