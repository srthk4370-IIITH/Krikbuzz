"""Saves each ball, then announces it. PRD 10.

The two rules of this file:
  1. Save first, then publish. A ball fans saw but we didn't save would be a lie.
  2. The simulator may send the same ball twice, because our reply can get lost.
     The second time must change nothing.
"""

import asyncio
import logging
from dataclasses import asdict
from datetime import UTC, datetime
from random import Random, getrandbits

from redis.exceptions import RedisError
from tortoise.transactions import in_transaction

from app import models
from app.bus import MATCH_CHANNEL, bus
from app.engine.fixtures import fixture, toss
from app.errors import AppError
from app.ingest.schemas import BallIn, LoopIn
from app.matches.service import to_engine_ball

log = logging.getLogger(__name__)


class WrongSeq(Exception):
    """The simulator sent a ball out of order. It must reload the match."""

    def __init__(self, expected: int) -> None:
        super().__init__(f"Expected seq {expected}")
        self.expected = expected


# ---------- 1. One ball ----------


async def save_ball(data: BallIn) -> str:
    """Save one ball and publish it. Returns "saved" or "duplicate"."""
    status, row = await _store(data)
    await _publish(data, row)  # a duplicate too: we may have crashed before publishing it
    return status


async def _store(data: BallIn) -> tuple[str, models.Ball]:
    """Returns ("saved", the new row) or ("duplicate", the row we already had)."""
    ball = data.ball

    # Everything in here is saved together, or not at all. The lock makes a second copy of
    # the same ball wait until the first one is finished
    async with in_transaction():
        match = await models.Match.select_for_update().get(id=data.match_id)

        # Already saved: our earlier reply got lost, so the simulator sent it again
        if ball.seq <= match.last_seq:
            old = await models.Ball.get_or_none(match_id=match.id, seq=ball.seq)
            if old:
                return "duplicate", old

        # A missing ball would make every score after it wrong
        if ball.seq != match.last_seq + 1:
            raise WrongSeq(match.last_seq + 1)

        # The table needs the loop's id, but the ball only knows its loop_no
        loop = await models.Loop.get(match_id=match.id, loop_no=ball.loop_no)
        values = asdict(ball)
        values.pop("loop_no")
        row = await models.Ball.create(
            match_id=match.id, loop_id=loop.id, bowled_at=datetime.now(UTC), **values
        )

        # Move the match forward: the next ball is compared with this last_seq
        match.last_seq = ball.seq
        match.next_innings = data.next_innings
        match.next_over = data.next_over
        await match.save()

        # The loop's first ball. Its balls are later found as "everything from first_seq on"
        if loop.first_seq is None:
            loop.first_seq = ball.seq
            await loop.save()

    return "saved", row


async def _publish(data: BallIn, row: models.Ball) -> None:
    """Tell every backend and the worker about a saved ball."""
    message = {
        "type": "ball",
        "ball": asdict(to_engine_ball(row, data.ball.loop_no)),  # what we saved, not what came
        "bowledAt": row.bowled_at.isoformat(),
        "checkScore": data.check_score.model_dump(),
    }
    # The ball is already safe in Postgres, so a Redis problem must not stop us. The
    # backends will notice the missing seq and load the ball from there
    try:
        async with asyncio.timeout(1):
            await bus.publish(MATCH_CHANNEL, message)
    except (RedisError, OSError, TimeoutError) as error:
        log.warning("Ball saved but not published", extra={"seq": row.seq}, exc_info=error)


# ---------- 2. For the simulator's start ----------


async def get_state(match_id: str) -> dict:
    """Everything the simulator needs to continue the match. It can't read the database."""
    match = await models.Match.get_or_none(id=match_id)
    if match is None:
        raise AppError(404, "MATCH_NOT_FOUND", "There is no such match.")

    teams = await models.Team.all().order_by("id").values("id", "name")
    players = await models.Player.all().order_by("id").values()
    loop = await models.Loop.get_or_none(id=match.current_loop_id)

    balls = []
    if loop and loop.first_seq is not None:  # a new loop has no balls yet
        # By seq, not by loop_id: only (match_id, seq) has an index
        rows = await models.Ball.filter(
            match_id=match.id, seq__gte=loop.first_seq
        ).order_by("seq")
        balls = [asdict(to_engine_ball(row, loop.loop_no)) for row in rows]

    return {
        "lastSeq": match.last_seq,
        "teams": teams,
        "players": players,
        "loop": loop_view(loop) if loop else None,
        "balls": balls,
    }


async def create_loop(data: LoopIn) -> dict:
    """Start loop loop_no and make it the current one. Safe to call twice."""
    match = await models.Match.get_or_none(id=data.match_id)
    if match is None:
        raise AppError(404, "MATCH_NOT_FOUND", "There is no such match.")

    # Who plays, and who won the toss. The seed is saved, so this loop can be replayed
    game = fixture(data.loop_no)
    rng_seed = getrandbits(62)
    batting_first, _ = toss(game, Random(rng_seed))

    # If the simulator asks twice, the second time finds the same loop and ignores defaults
    loop, _ = await models.Loop.get_or_create(
        match_id=match.id,
        loop_no=data.loop_no,
        defaults={
            "season_no": game.season_no,
            "match_in_season": game.match_no,
            "team_a_id": game.team_a,
            "team_b_id": game.team_b,
            "batting_first_id": batting_first,
            "rng_seed": rng_seed,
        },
    )
    match.current_loop_id = loop.id
    await match.save(update_fields=["current_loop_id"])  # only this, so last_seq is safe
    return loop_view(loop)


def loop_view(loop: models.Loop) -> dict:
    return {
        "loopNo": loop.loop_no,
        "teamA": loop.team_a_id,
        "teamB": loop.team_b_id,
        "battingFirst": loop.batting_first_id,
        "rngSeed": loop.rng_seed,
    }
