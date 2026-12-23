"""What anyone can ask about a match, without logging in. PRD 13.2.

    GET /api/matches                        which match is on, and the score now
    GET /api/matches/demo/balls?since=800   every ball after 800

The WebSocket tells fans what happens. Here they ask, and get one answer. Both come from the
same place: this backend's memory (live, in realtime/state.py). So no database, and no await.
"""

import json
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.errors import AppError
from app.realtime.messages import score_part
from app.realtime.state import live

# READ: every address here starts with /api/matches
router = APIRouter(prefix="/api/matches")

MATCH_NAME = "Krikbuzz Gully League"


def check_ready() -> None:
    """Call it first: right after a start, we don't know the score yet."""
    if not live.loaded:
        raise AppError(503, "MATCH_PAUSED", "The match is loading. Please try again.")


def check_match(match_id: str) -> None:
    """There is only one match."""
    if match_id != "demo":
        raise AppError(404, "MATCH_NOT_FOUND", "There is no such match.")


@router.get("")
async def get_matches():
    check_ready()
    state = live.state
    match = {
        "id": "demo",
        "name": MATCH_NAME,
        "status": live.status,
        "loopNo": None,
        "teams": [],
        "latestSeq": live.last_seq,
        "score": None,
    }
    if state is not None:  # None only before the very first ball
        first = state.innings[0]
        match["loopNo"] = state.loop_no
        match["teams"] = [
            {"short": live.short_names[team_id], "name": state.teams[team_id]}
            for team_id in (first.batting_team, first.bowling_team)
        ]
        # The newest innings: here we want the score right now
        match["score"] = score_part(state, state.innings[-1], live.short_names)
    return {"matches": [match]}


@router.get("/{match_id}/balls")
async def get_balls(match_id: str, since: Annotated[int, Query(ge=0)] = 0):
    # READ: FastAPI takes match_id from the address, and since from after the "?". Not a
    # number, or below 0 (ge means "greater or equal"): it answers 400 before we even start
    check_match(match_id)
    check_ready()
    texts, truncated = live.window.after(since)
    # Every ball is JSON text already, so we only join them. Turning 1,500 balls into dicts and
    # back into text would take a while, and no fan would get a live ball during it
    balls = ",".join(texts)
    text = (
        f'{{"balls": [{balls}], "latestSeq": {live.last_seq}, '
        f'"truncated": {json.dumps(truncated)}}}'  # true, not Python's True
    )
    return Response(text, media_type="application/json")
