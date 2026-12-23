"""Carries messages between processes. PRD 11.8.

Redis Pub/Sub works like a radio station: whoever is listening now hears the message,
and nobody can hear it later. That is why every ball is saved in Postgres first.

    await bus.publish(MATCH_CHANNEL, {"type": "ball", ...})

    async with bus.subscribe(MATCH_CHANNEL) as messages:
        async for message in messages:
            ...
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from redis import asyncio as redis
from redis.exceptions import RedisError

from app.config import settings

log = logging.getLogger(__name__)

MATCH_CHANNEL = "match:demo"  # everything for fans, in order


class MemoryBus:
    """Used in tests, when REDIS_URL is empty. Works inside one process only.

    Read this one first: RedisBus has the same three functions.
    """

    def __init__(self) -> None:
        self._queues: dict[str, list[asyncio.Queue]] = {}  # channel -> one queue per listener

    async def publish(self, channel: str, message: dict) -> None:
        for queue in self._queues.get(channel, []):
            queue.put_nowait(json.dumps(message))

    @asynccontextmanager
    async def subscribe(self, channel: str) -> AsyncIterator[AsyncIterator[dict]]:
        queue = asyncio.Queue()
        self._queues.setdefault(channel, []).append(queue)
        try:
            yield self._read(queue)
        finally:  # runs when the listener leaves, even after an error
            self._queues[channel].remove(queue)

    async def _read(self, queue: asyncio.Queue) -> AsyncIterator[dict]:
        while True:
            yield json.loads(await queue.get())

    async def close(self) -> None:
        pass


class RedisBus:
    """The real one."""

    def __init__(self, url: str) -> None:
        # decode_responses: give us text, not bytes
        self._redis = redis.from_url(url, decode_responses=True, socket_connect_timeout=2)

    async def publish(self, channel: str, message: dict) -> None:
        await self._redis.publish(channel, json.dumps(message))

    @asynccontextmanager
    async def subscribe(self, channel: str) -> AsyncIterator[AsyncIterator[dict]]:
        async with self._redis.pubsub() as pubsub:
            await pubsub.subscribe(channel)
            # Redis answers "subscribed". Wait for it: from here on, nothing is missed
            await pubsub.get_message(timeout=5)
            yield self._read(pubsub)

    async def _read(self, pubsub) -> AsyncIterator[dict]:
        async for item in pubsub.listen():
            if item["type"] == "message":  # any other type is Redis talking to us
                yield json.loads(item["data"])

    async def close(self) -> None:
        await self._redis.aclose()


bus = RedisBus(settings.redis_url) if settings.redis_url else MemoryBus()


async def tell_fans(message: dict) -> None:
    """Publish something that is nice to have, such as the leaderboard. Never raises.

    In the worker a TimeoutError would look like "the database is away", and it would do the
    same ball again and again until Redis is back.
    """
    try:
        async with asyncio.timeout(1):
            await bus.publish(MATCH_CHANNEL, message)
    except (RedisError, OSError, TimeoutError) as error:
        log.warning("Not published", extra={"kind": message["type"], "why": repr(error)})
