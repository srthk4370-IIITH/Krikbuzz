"""Takes every message from Redis and passes it to this backend's fans. PRD 11.1.

The problem this file solves: Redis forgets. If we are cut off for 5 seconds, the balls
sent in that time are gone from Redis. But each ball has a number, so we notice the hole
(816 arrives, and our last was 814) and get the missing one from Postgres.

Ready for you to use:
  live.load()            rebuild everything from Postgres             (needs await)
  live.balls_after(seq)  the saved balls after seq: [(ball, time)]    (needs await)
  live.add(ball, time)   apply the next ball, returns its JSON text   (needs await)
  live.last_seq          the newest ball we have
  live.agrees_with(ball, check_score)    True or False
  hub.broadcast(text)    give a text to every fan                     (no await)
"""

import asyncio
import json
import logging
from datetime import datetime

from app.bus import MATCH_CHANNEL, bus
from app.engine.types import Ball
from app.realtime.hub import hub
from app.realtime.state import live

log = logging.getLogger(__name__)


async def run_listener() -> None:
    """Runs for as long as the backend does."""
    # The try is inside the loop: after a failure we wait a second and start again. If this
    # function ever ended, our fans would stop getting balls and nobody would notice
    while True:
        try:
            # Subscribe first, then read Postgres. The other way round, a ball saved in
            # between would be in neither
            async with bus.subscribe(MATCH_CHANNEL) as messages:
                if not live.loaded:
                    await live.load()
                else:
                    await fill_gap()  # we were cut off: send fans what they missed
                async for msg in messages:
                    await handle(msg)
        except Exception:
            log.exception("Listener failed, starting again")
            await asyncio.sleep(1)


async def handle(message: dict) -> None:
    """One message from Redis."""
    # Chat, commentary and the leaderboard are complete already: pass them on
    if message["type"] != "ball":
        if message["type"] == "commentary":
            # For fans who connect later: they get the ball from the window
            parts = ("text", "hinglish", "hinglishSource", "source", "voice")
            line = {key: message[key] for key in parts if key in message}
            live.window.replace_commentary(message["seq"], line)
        hub.broadcast(json.dumps(message))
        return

    ball = Ball(**message["ball"])
    bowled_at = datetime.fromisoformat(message["bowledAt"])

    # A repeat. Applying it again would count its runs twice
    if ball.seq <= live.last_seq:
        return

    # A hole before this ball. It is in Postgres too, so fill_gap brings it along
    if ball.seq > live.last_seq + 1:
        await fill_gap()
        return

    # Keep these two lines together. With an await between them, a fan connecting at that
    # moment would get this ball twice: from the window, and from the broadcast
    text = await live.add(ball, bowled_at)
    hub.broadcast(text)

    # Should never happen. If it does, Postgres has the truth
    if not live.agrees_with(ball, message["checkScore"]):
        log.error("Our score is wrong, rebuilding", extra={"seq": ball.seq})
        await live.load()


async def fill_gap() -> None:
    """Get the balls we missed from Postgres, and send them to the fans, in order."""
    missed = await live.balls_after(live.last_seq)
    for ball, bowled_at in missed:
        text = await live.add(ball, bowled_at)
        hub.broadcast(text)
    if missed:
        log.warning("Gap filled", extra={"count": len(missed)})


async def watch_status() -> None:
    """Tell our fans when the match pauses, and when it goes on."""
    # READ: complete. This is the one message that doesn't travel through Redis, because
    # Redis may be the thing that is down. Each backend works it out for its own fans
    before = live.status
    while True:
        await asyncio.sleep(1)
        now = live.status
        if now != before:
            hub.broadcast(json.dumps({"type": "status", "status": now}))
            before = now
