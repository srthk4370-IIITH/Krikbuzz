"""Step 2: the script that counts in Redis. PRD 16.2.

    uv run pytest tests/contract/test_rate_limit.py -q

Needs the Redis of docker-compose.dev.yml. It only touches keys of made-up fans.
"""

import asyncio
import os
import time
from uuid import uuid4

import pytest
from redis import asyncio as redis

from app.chat import rate_limit

SERVER = os.environ.get("TEST_REDIS", "redis://127.0.0.1:6379")


def with_redis(test) -> None:
    """Run test(user_id) with a connection to Redis, and clean up after it."""

    async def run() -> None:
        user_id = f"test-{uuid4().hex}"
        rate_limit.client = redis.from_url(SERVER, socket_connect_timeout=2)
        try:
            await test(user_id)
        finally:
            await rate_limit.client.delete(f"rl:chat:{user_id}")
            await rate_limit.client.aclose()

    asyncio.run(run())


@pytest.fixture(autouse=True)
def put_client_back(monkeypatch):
    monkeypatch.setattr(rate_limit, "client", None)


def test_step2_five_are_allowed_and_the_sixth_waits():
    async def test(user_id):
        start = int(time.time() * 1000)
        for later in (0, 2000, 3000, 5000, 7000):
            assert await rate_limit.count_in_redis(user_id, start + later) == 0
        assert await rate_limit.count_in_redis(user_id, start + 8000) == 2000
        assert await rate_limit.count_in_redis(user_id, start + 9999) == 1
        assert await rate_limit.count_in_redis(user_id, start + 10_000) == 0

    with_redis(test)


def test_step2_twenty_at_the_same_moment():
    async def test(user_id):
        now = int(time.time() * 1000)
        answers = await asyncio.gather(
            *(rate_limit.count_in_redis(user_id, now) for _ in range(20))
        )
        assert answers.count(0) == 5

    with_redis(test)


def test_step2_redis_forgets_fans_who_left():
    async def test(user_id):
        await rate_limit.count_in_redis(user_id, int(time.time() * 1000))
        assert 0 < await rate_limit.client.pttl(f"rl:chat:{user_id}") <= 10_000

    with_redis(test)


def test_with_redis_away_each_backend_counts_itself():
    async def test() -> None:
        rate_limit.sent.clear()
        rate_limit.client = redis.from_url("redis://127.0.0.1:1")
        answers = [await rate_limit.seconds_to_wait("rohan", rate_limit.ASK) for _ in range(6)]
        assert answers[:5] == [0] * 5
        assert answers[5] > 0
        await rate_limit.client.aclose()

    asyncio.run(test())
