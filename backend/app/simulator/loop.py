"""Bowls one ball every 2.5 seconds, forever. PRD 9.2 and 9.3.

The problem this file solves: "bowl, then sleep 2.5 seconds" is too slow. If bowling and
saving take 0.1 seconds, every gap is 2.6, and a slow save pushes all later balls back. So we
don't sleep for a length of time. We aim at a clock time:

    next_at = 100.0   bowl, takes 0.1   next_at = 102.5   wait only 2.4
    next_at = 102.5   bowl, takes 0.4   next_at = 105.0   wait only 2.1

It knows nothing about fans, Redis or the database. It only talks to client.py.

READ: start at the bottom and go up. Each function calls the ones above it:

    run_simulator     never ends. After any error, it calls play() again
      play            bowls ball after ball
        load_match    where were we? Or start a new T20
          build_state   replays the saved balls to get the score
        wait_for_turn   waits for the clock, or for an admin
"""

import asyncio
import logging
from random import Random
from time import monotonic

import httpx

from app.config import settings
from app.engine.bowl import bowl
from app.engine.rules import apply_ball, start_innings
from app.engine.types import Ball, MatchState, Player
from app.simulator.client import (
    OutOfStep,
    create_loop,
    get_state,
    send_until_saved,
    watchdog,
)

log = logging.getLogger(__name__)

# READ: extra balls asked for by an admin. control.py puts them in, wait_for_turn takes them
# out. Each one is an outcome such as "six", or None for a random ball
admin_events: asyncio.Queue[str | None] = asyncio.Queue()


def build_state(data: dict) -> MatchState:
    """The match so far, from a get_state() reply whose loop is not None."""
    # READ: we were just started and our memory is empty. Nobody saves the score itself, only
    # the balls. So we begin at 0/0 and replay every ball, and end up at the same score.
    loop, balls = data["loop"], data["balls"]
    first = loop["battingFirst"]
    second = loop["teamB"] if first == loop["teamA"] else loop["teamA"]

    # READ: last_seq is the number of the ball BEFORE this T20. If its first ball is 222, we
    # start from 221. A new T20 has no balls yet; then it is the last ball of the old one.
    last_seq = balls[0]["seq"] - 1 if balls else data["lastSeq"]

    state = MatchState(
        loop_no=loop["loopNo"],
        teams={team["id"]: team["name"] for team in data["teams"]},
        players={player["id"]: Player(**player) for player in data["players"]},
        last_seq=last_seq,
    )
    start_innings(state, 1, first, second)
    for ball in balls:
        apply_ball(state, Ball(**ball))  # Ball(**ball): the dict's keys become the fields
    return state


async def load_match() -> tuple[MatchState, Random]:
    """The match to continue, or a new loop if there is none or it is finished."""
    # READ: three cases.
    #   1. In the middle of a T20       build it from its balls, and go on
    #   2. The very first start ever    there is no loop: create loop 1
    #   3. The T20 is finished          create the next loop
    data = await get_state()
    state = build_state(data) if data["loop"] else None

    if state is None or state.finished:
        loop_no = state.loop_no + 1 if state else 1
        data["loop"] = await create_loop(loop_no)
        data["balls"] = []  # the old T20's balls don't belong to the new one
        state = build_state(data)

    log.info("Match loaded", extra={"loop_no": state.loop_no, "last_seq": state.last_seq})

    # READ: the same seed always gives the same "random" numbers. With rng_seed alone, every
    # restart would bring back the luck of over 1. With last_seq in it, each start is new
    return state, Random(f"{data['loop']['rngSeed']}:{state.last_seq}")


async def wait_for_turn(next_at: float) -> tuple[bool, str | None]:
    """Wait for next_at, or for an admin. Returns (is it an extra ball?, its event)."""
    # READ: like waiting at a door with an alarm clock. Somebody knocks (an admin), or the
    # alarm rings (time for the next ball). Whichever is first ends the wait.
    #   admin_events.get()   waits until something is in the queue
    #   wait_for(..., timeout)   but gives up after this long, with a TimeoutError
    # So here a TimeoutError is not a problem. It is the normal case: time to bowl.
    # If we are late, the timeout is negative, and it gives up at once
    try:
        event = await asyncio.wait_for(admin_events.get(), timeout=next_at - monotonic())
        return True, event
    except TimeoutError:
        return False, None


async def play() -> None:
    """Load the match and bowl until something goes wrong."""
    interval = settings.ball_interval_seconds
    state, rng = await load_match()
    next_at = monotonic()  # the clock time of the next normal ball: the first one is now

    while True:
        extra, event = await wait_for_turn(next_at)

        # READ: bowl decides, apply_ball counts, send saves. Apply comes before send, because
        # we send the score after the ball along with it. If send raises OutOfStep, our score
        # is wrong, but that is fine: we leave play(), and start again from Postgres
        ball = bowl(state, rng, event)
        apply_ball(state, ball)
        await send_until_saved(ball, state)

        # READ: "+=", not "= monotonic() + interval". That way the time we spent bowling and
        # saving comes out of the next wait, and isn't added to the gap.
        # After an admin's ball, wait a full interval from now, so that a forced six isn't
        # followed by another ball 0.1 seconds later
        if not extra:
            next_at += interval
        else:
            next_at = monotonic() + interval

        # READ: send may have waited 60 seconds for Postgres. Then next_at is 60 seconds ago,
        # and we would bowl 24 balls at once to catch up. Forget them, and start a new rhythm.
        # Being a few ms late is normal, so only when more than one interval behind
        if next_at < monotonic() - interval:
            next_at = monotonic() + interval

        if state.finished:
            state, rng = await load_match()  # case 3: starts the next T20


async def run_simulator() -> None:
    """Runs for as long as the process does. control.py starts it."""
    # READ: play() only ends with an error. We don't repair anything here: play() begins by
    # loading the match from Postgres, so calling it again is the repair. The try is inside
    # the while, as in run_listener. Around it, the first error would end the simulator
    watchdog.start()
    while True:
        watchdog.beat()
        try:
            await play()
        except OutOfStep as error:
            log.warning("Out of step, loading the match again", extra={"why": str(error)})
        except httpx.HTTPError as error:  # no backend yet, or it answered with an error
            log.warning("No backend, trying again", extra={"why": repr(error)})
        except Exception:  # a bug: log the full trace, and try again
            log.exception("Simulator failed, starting again")
        await asyncio.sleep(1)
