"""Reads every saved ball in order, and runs the slow jobs for it. PRD 12.

Two ideas:
  1. A bookmark. Like a reader going through a long book, we save the number of the last ball
     we finished (worker_state.last_seq, here called the cursor). After a crash we open the
     book at the bookmark. No ball is skipped.
  2. Redis is only the doorbell. It says "there is a new ball". The ball itself we always read
     from Postgres. If we miss the bell, we look every 3 seconds anyway.

Start at the bottom and go up. Each function calls the ones above it:

    run_worker        never ends. After any error, it calls work() again
      work            read new balls, process them, wait for the bell
        load_progress   where is the bookmark? What was the score there?
        process         one ball: count it, run the jobs, move the bookmark
          run_jobs        stats, points, end of innings and match, voice, preview, commentary, summary
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime

import asyncpg
from tortoise.exceptions import DBConnectionError, IntegrityError, OperationalError

from app import models
from app.ai.commentary import start_commentary
from app.ai.preview import start_preview
from app.ai.summary import start_summary
from app.ai.voice import start_voice
from app.ai.win_chance import start_win_chance
from app.bus import MATCH_CHANNEL, bus
from app.engine.rules import apply_ball, start_innings
from app.engine.types import Ball, MatchState, Player
from app.matches.service import to_engine_ball
from app.push.service import start_push
from app.watchdog import Watchdog
from app.worker.finish import finish
from app.worker.scoring import score_over
from app.worker.stats import save_stats

log = logging.getLogger(__name__)

MATCH_ID = "demo"
LOOK_EVERY = 3  # seconds, if the doorbell doesn't ring

# READ: Postgres is away, or the connection broke. Trying again later can help
DATABASE_ERRORS = (
    OSError,
    TimeoutError,
    DBConnectionError,
    OperationalError,
    asyncpg.PostgresError,
    asyncpg.InterfaceError,
)

# READ: a list of functions, run in this order for every ball
JOBS = [
    save_stats,
    score_over,
    finish,
    start_push,
    start_voice,
    start_preview,
    start_commentary,
    start_win_chance,
    start_summary,
]

watchdog = Watchdog("worker")
doorbell = asyncio.Event()  # READ: a flag to wait for. listen() raises it, work() lowers it


@dataclass
class Progress:
    """Where the worker is."""

    cursor: int  # the bookmark: the last ball we finished
    loop_id: int | None = None  # the T20 that ball belongs to. None before the first one
    state: MatchState | None = None  # the score after that ball


# ---------- Helpers ----------


async def new_state(loop: models.Loop) -> MatchState:
    """A T20 at 0/0, with the right team batting. The loop must have a first ball."""
    first = loop.batting_first_id
    second = loop.team_b_id if first == loop.team_a_id else loop.team_a_id
    state = MatchState(
        loop_no=loop.loop_no,
        teams={team.id: team.name for team in await models.Team.all()},
        players={row["id"]: Player(**row) for row in await models.Player.all().values()},
        last_seq=loop.first_seq - 1,
    )
    start_innings(state, 1, first, second)
    return state


async def listen() -> None:
    """Rings the doorbell for every new ball. Runs next to work(), as its own task."""
    # READ: its own task, so that Redis being down can't stop work(). Then nobody rings, and
    # work() still looks every 3 seconds
    while True:
        try:
            async with bus.subscribe(MATCH_CHANNEL) as messages:
                async for message in messages:
                    if message["type"] == "ball":
                        doorbell.set()
        except Exception as error:  # noqa: BLE001 - whatever it is, there is no doorbell
            log.warning("No doorbell, looking every 3 seconds", extra={"why": repr(error)})
        await asyncio.sleep(1)


# ---------- The worker ----------


async def load_progress() -> Progress:
    """Open the book at the bookmark, with the score at that point."""
    # The very first time there is no row yet. It is created with last_seq 0
    row, _ = await models.WorkerState.get_or_create(name="main")

    # The T20 the bookmark is in: the newest one that began at or before it
    loop = (
        await models.Loop.filter(match_id=MATCH_ID, first_seq__lte=row.last_seq)
        .order_by("-first_seq")
        .first()
    )
    if not loop:
        return Progress(cursor=row.last_seq)  # nothing done yet, so there is no score

    # READ: a score can only be built from a T20's first ball. So we replay from there, and
    # stop AT the bookmark. The balls after it are for work(): they still need their jobs
    state = await new_state(loop)
    rows = await models.Ball.filter(
        match_id=MATCH_ID, seq__gte=loop.first_seq, seq__lte=row.last_seq
    ).order_by("seq")
    for ball in rows:
        apply_ball(state, to_engine_ball(ball, loop.loop_no))

    log.info("Worker loaded", extra={"last_seq": row.last_seq})
    return Progress(cursor=row.last_seq, loop_id=loop.id, state=state)


async def run_jobs(progress: Progress, ball: Ball) -> None:
    """Run every job for this ball. Raises only if the database is the problem."""
    # READ: complete. Two kinds of failure, and they need opposite answers:
    #   The database is away    raise. The bookmark must not move: we do this ball again
    #   A bug in our own code   log it and go on. It would fail every time, and one bad ball
    #                           must not block the worker forever
    # IntegrityError is a database error too, but it means "we sent something wrong": a bug.
    # It has to come first: Python takes the first except that fits
    for job in JOBS:
        try:
            await job(progress.loop_id, progress.state, ball)
        except IntegrityError:
            log.exception("Job failed", extra={"job": job.__name__, "seq": ball.seq})
        except DATABASE_ERRORS:
            raise
        except Exception:
            log.exception("Job failed", extra={"job": job.__name__, "seq": ball.seq})


async def process(progress: Progress, row: models.Ball) -> None:
    """One ball, from the balls table: count it, run its jobs, move the bookmark."""
    # 1. A new T20 began: start again at 0/0
    if row.loop_id != progress.loop_id:
        loop = await models.Loop.get(id=row.loop_id)
        progress.loop_id = loop.id
        progress.state = await new_state(loop)

    # 2. Count the ball. loop_no (1, 2, 3...) and loop_id (the table's key) are two numbers
    ball = to_engine_ball(row, progress.state.loop_no)
    apply_ball(progress.state, ball)

    # 3. The jobs. They need the score after the ball
    await run_jobs(progress, ball)

    # 4. READ: the bookmark is last. If we die before this line, the ball is done again, which
    #    is harmless. If we moved it first and then died, its jobs would never run
    await models.WorkerState.filter(name="main").update(
        last_seq=ball.seq, updated_at=datetime.now(UTC)
    )
    progress.cursor = ball.seq


async def work() -> None:
    """Process new balls until something goes wrong."""
    progress = await load_progress()
    while True:
        # READ: clear the bell BEFORE reading. If a ball arrives while we read, the bell stays
        # rung, and we look again at once. Cleared after reading, we would miss that ring
        doorbell.clear()
        rows = (
            await models.Ball.filter(match_id=MATCH_ID, seq__gt=progress.cursor)
            .order_by("seq")
            .limit(200)  # after a long break there may be thousands
        )
        for row in rows:
            await process(progress, row)
            watchdog.beat()
        watchdog.beat()  # also when there was nothing to do

        # READ: there were rows, so there may be more: look again at once. None: wait for the
        # bell, but not forever, because Redis may be down. The same trick as wait_for_turn
        if not rows:
            try:
                await asyncio.wait_for(doorbell.wait(), timeout=LOOK_EVERY)
            except TimeoutError:
                pass


async def run_worker() -> None:
    """Runs for as long as the process does. run.py starts it."""
    # READ: complete. The same shape as run_simulator: work() starts by loading the progress
    # from Postgres, so calling it again is the repair
    watchdog.start()
    listener = asyncio.create_task(listen())
    try:
        while True:
            watchdog.beat()
            try:
                await work()
            except DATABASE_ERRORS as error:
                log.warning("Database problem, starting again", extra={"why": repr(error)})
            except Exception:
                log.exception("Worker failed, starting again")
            await asyncio.sleep(1)
    finally:
        listener.cancel()  # we are being stopped: stop the listener too
