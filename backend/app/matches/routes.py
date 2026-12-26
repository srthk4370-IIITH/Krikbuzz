"""What anyone can ask about a match, without logging in. PRD 13.2.

    GET /api/matches                        which match is on, and the score now
    GET /api/matches/demo/balls?since=800   every ball after 800
    GET /api/matches/demo                   the same, with batters, bowler and the open over
    GET /api/matches/demo/scorecard?loop=3  the full scorecard. Without loop: the T20 now
    GET /api/matches/demo/graphs?innings=1  runs per over, running total, wagon wheel
    GET /api/matches/demo/summary?innings=1  what the AI wrote when an innings ended
    GET /api/matches/demo/win-chance?loop=3  who will win, after each over
    GET /api/matches/demo/voice/17          a shout of the commentator, mp3
    GET /api/matches/demo/history           finished T20s, newest first
    GET /api/season?season=2                points table and best players

The WebSocket tells fans what happens. Here they ask, and get one answer. The live match comes
from the same place for both: this backend's memory (live, in realtime/state.py). So no database,
and no await. Old T20s, the graphs and the season come from the database, in service.py, and
remember() keeps them for a while, so many fans cost one read (cache.py).
"""

import json
from typing import Annotated

from fastapi import APIRouter, Path, Query, Response

from app.cache import remember
from app.engine.fixtures import fixture
from app.engine.scorecard import scorecard
from app.errors import AppError
from app.matches import service
from app.realtime import viewers
from app.realtime.messages import score_part, snapshot_message
from app.realtime.state import live

# READ: every address here starts with /api/matches
router = APIRouter(prefix="/api/matches")
season_router = APIRouter()  # /api/season has another beginning

Positive = Annotated[int | None, Query(ge=1, le=1_000_000)]

MATCH_NAME = "Krikbuzz Gully League"

HOUR = 3600  # seconds
FOREVER = {"Cache-Control": "private, max-age=86400"}  # a finished T20: the browser keeps it a day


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


@router.get("/{match_id}")
async def get_match(match_id: str):
    check_match(match_id)
    check_ready()
    match = (await get_matches())["matches"][0]
    now = snapshot_message(live.state, live.short_names, live.last_seq, live.status, 0, False)
    return match | {
        "batters": now["batters"],
        "bowler": now["bowler"],
        "nextPrediction": now["nextPrediction"],
        "historyFromSeq": live.window.first_seq,  # the oldest ball /balls can still give
        "viewers": await viewers.total(),  # over both backends
    }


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


@router.get("/{match_id}/scorecard")
async def get_scorecard(match_id: str, response: Response, loop: Positive = None):
    check_match(match_id)
    check_ready()
    if live.state is None:  # before the very first ball
        return {"loopNo": None, "finished": False, "result": None, "innings": []}
    if loop is None or loop == live.state.loop_no:
        return scorecard(live.state)

    async def load():
        old = await service.find_loop(loop)
        if old is None or old.scorecard is None:
            raise no_such_loop(loop)
        return old.scorecard  # saved once, when it ended

    card = await remember(("scorecard", loop), load, HOUR)
    response.headers.update(FOREVER)
    return card


@router.get("/{match_id}/graphs")
async def get_graphs(
    match_id: str,
    response: Response,
    innings: Annotated[int | None, Query(ge=1, le=2)] = None,
    loop: Positive = None,
):
    check_match(match_id)
    check_ready()
    if loop is None:
        if live.state is None:
            return {"loopNo": None, "innings": []}
        loop = live.state.loop_no

    async def load():
        row = await service.find_loop(loop)
        if row is None:
            raise no_such_loop(loop)
        return await service.graphs(row, None)

    # The live T20 has the newest ball in its key. So the next ball makes a new key, and nobody
    # gets graphs without it. A finished T20 never changes
    if live.state and loop < live.state.loop_no:
        data = await remember(("graphs", loop), load, HOUR)
        response.headers.update(FOREVER)
    else:
        data = await remember(("graphs", loop, live.last_seq), load, 10)
    if innings is None:
        return data
    return data | {"innings": [part for part in data["innings"] if part["innings"] == innings]}


@router.get("/{match_id}/summary")
async def get_summary(
    match_id: str, innings: Annotated[int | None, Query(ge=1, le=2)] = None, loop: Positive = None
):
    check_match(match_id)
    check_ready()
    if loop is None:
        if live.state is None:
            return {"loopNo": None, "preview": None, "summaries": []}
        loop = live.state.loop_no
    row = await service.find_loop(loop)
    if row is None:
        raise no_such_loop(loop)
    return await service.summaries(row, innings)


@router.get("/{match_id}/win-chance")
async def get_win_chance(match_id: str, loop: Positive = None):
    check_match(match_id)
    check_ready()
    if loop is None:
        if live.state is None:
            return {"loopNo": None, "teams": [], "points": []}
        loop = live.state.loop_no

    async def load():
        row = await service.find_loop(loop)
        if row is None:
            raise no_such_loop(loop)
        return await service.win_chances(row)

    # Short: the website asks once, and then gets every new point through the WebSocket
    return await remember(("win-chance", loop), load, 2)


@router.get("/{match_id}/voice/{clip_id}")
async def get_voice(match_id: str, clip_id: Annotated[int, Path(ge=1, le=1_000_000)]):
    check_match(match_id)
    # Everybody who listens asks in the same second
    audio = await remember(("voice", clip_id), lambda: service.voice_clip(clip_id), 60)
    if audio is None:
        raise AppError(404, "NOT_FOUND", "There is no such recording.")
    return Response(audio, media_type="audio/mpeg", headers=FOREVER)


@router.get("/{match_id}/history")
async def get_history(
    match_id: str, before: Positive = None, limit: Annotated[int, Query(ge=1, le=50)] = 10
):
    check_match(match_id)
    return await service.history(before, limit)


@season_router.get("/api/season")
async def get_season(season: Positive = None):
    check_ready()
    now = fixture(live.state.loop_no).season_no if live.state else 1
    if season is not None and season > now:
        raise AppError(404, "NOT_FOUND", f"Season {season} hasn't started yet.")
    number = season or now
    # Not by ball, as the graphs: the worker saves its numbers a moment after the ball
    return await remember(("season", number), lambda: service.season(number), 5)


def no_such_loop(loop: int) -> AppError:
    return AppError(404, "NOT_FOUND", f"There is no match number {loop}.")
