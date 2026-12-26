"""The viewer count over two backends, with a real Redis. PRD 11.7.

    uv run pytest tests/contract/test_viewers.py -q
"""

import asyncio
import os

import pytest
from redis import asyncio as redis

from app.realtime import viewers
from app.realtime.hub import Client

# Database 9 of Redis: a match you are running at the same time uses number 0
SERVER = os.environ.get("TEST_REDIS", "redis://127.0.0.1:6379") + "/9"


@pytest.fixture(autouse=True)
def put_client_back(monkeypatch):
    monkeypatch.setattr(viewers, "client", None)


def with_redis(test) -> None:
    async def run() -> None:
        viewers.client = redis.from_url(SERVER, decode_responses=True, socket_connect_timeout=2)
        try:
            await test()
        finally:
            await viewers.client.delete("viewers:api1", "viewers:api2", "hinglish:api1", "listening:api1")
            await viewers.client.aclose()

    asyncio.run(run())


def test_total_adds_up_both_backends():
    async def test():
        assert await viewers.total() == 0  # nobody has reported yet
        await viewers.client.set("viewers:api1", 14)
        await viewers.client.set("viewers:api2", 9)
        assert await viewers.total() == 23

    with_redis(test)


def test_a_backend_reports_its_fans_and_is_forgotten_later(monkeypatch):
    monkeypatch.setattr(viewers.hub, "clients", {Client(), Client(hinglish=True), Client(active=False)})
    monkeypatch.setattr(viewers.settings, "backend_id", "api1")

    async def test():
        reporter = asyncio.create_task(viewers.report())
        await asyncio.sleep(0.3)
        reporter.cancel()
        assert await viewers.total() == 2
        assert await viewers.hinglish() == 1
        assert 0 < await viewers.client.ttl("viewers:api1") <= viewers.KEEP

    with_redis(test)


def test_without_redis_it_counts_its_own_fans(monkeypatch):
    monkeypatch.setattr(viewers.hub, "clients", {Client()})

    async def run():
        # Nobody listens on port 1
        viewers.client = redis.from_url("redis://127.0.0.1:1", socket_connect_timeout=1)
        return await viewers.total()

    assert asyncio.run(run()) == 1
