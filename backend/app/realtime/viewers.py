"""How many fans are watching, over both backends. PRD 11.7.

Why we need it: the AI costs money, so the worker only asks it while someone is watching. But
the fans are connected to the backends, and the worker is another process. So each backend
writes its own count into Redis every 3 seconds:

    viewers:api1    "14"    disappears by itself after 10 seconds
    viewers:api2    "9"

    await total()           23
    await hinglish()        5      the same way, with the keys hinglish:api1 and hinglish:api2
    await listening()       2      the same way: who has the sound on

A fan with a hidden or forgotten tab doesn't count: hub.watching().

If api2 crashes, nobody has to clean up: its line is gone after 10 seconds.
"""

import asyncio
import logging

from redis import asyncio as redis
from redis.exceptions import RedisError

from app.config import settings
from app.realtime.hub import hub

log = logging.getLogger(__name__)

EVERY = 3  # seconds
KEEP = 10  # seconds

client = redis.from_url(settings.redis_url, decode_responses=True) if settings.redis_url else None


async def report() -> None:
    """Runs in every backend for as long as it is up."""
    while client is not None:
        try:
            async with asyncio.timeout(1):
                for name, count in (
                    ("viewers", hub.watching()),
                    ("hinglish", hub.hinglish()),
                    ("listening", hub.listening()),
                ):
                    await client.set(f"{name}:{settings.backend_id}", count, ex=KEEP)
        except (RedisError, OSError, TimeoutError) as error:
            log.warning("Viewers not reported", extra={"why": repr(error)})
        await asyncio.sleep(EVERY)


async def total() -> int:
    """All fans of all backends. Never raises: without Redis it is this process's own fans."""
    return await add_up("viewers", hub.watching())


async def hinglish() -> int:
    """How many of them read the commentary in Hinglish."""
    return await add_up("hinglish", hub.hinglish())


async def listening() -> int:
    """How many of them have the commentator's voice on."""
    return await add_up("listening", hub.listening())


async def add_up(name: str, own: int) -> int:
    """The counts of all backends together. own: this process's count, if there is no Redis."""
    if client is None:
        return own
    try:
        async with asyncio.timeout(1):
            keys = [key async for key in client.scan_iter(match=f"{name}:*")]
            counts = await client.mget(keys) if keys else []
    except (RedisError, OSError, TimeoutError) as error:
        log.warning("Viewers not counted", extra={"why": repr(error)})
        return own
    # A key can disappear between the two questions. Then its count is None
    return sum(int(count) for count in counts if count is not None)


async def close() -> None:
    """Call once when the process stops."""
    if client is not None:
        await client.aclose()
