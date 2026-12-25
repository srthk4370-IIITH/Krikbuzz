"""One answer for many fans: app/cache.py.

uv run pytest tests/unit/test_cache.py -q -k step1
"""

import asyncio
from types import SimpleNamespace

import pytest

from app import cache

KEY = ("graphs", 57)


@pytest.fixture
def shop(monkeypatch):
    """shop.load is the slow database. shop.time is the clock."""
    shop = SimpleNamespace(loads=0, time=100.0, error=None)

    async def load():
        shop.loads += 1
        mine = shop.loads
        await asyncio.sleep(0.01)
        if shop.error:
            raise shop.error
        return f"answer {mine}"

    shop.load = load
    monkeypatch.setattr(cache, "saved", {})
    monkeypatch.setattr(cache, "time", SimpleNamespace(monotonic=lambda: shop.time))
    return shop


def test_step1_the_first_fan_gets_the_answer(shop):
    assert asyncio.run(cache.remember(KEY, shop.load, 5)) == "answer 1"
    assert list(cache.saved) == [KEY]
    assert cache.saved[KEY].until == 105


def test_step2_a_hundred_fans_one_load(shop):
    async def go():
        return await asyncio.gather(*(cache.remember(KEY, shop.load, 5) for _ in range(100)))

    assert set(asyncio.run(go())) == {"answer 1"}
    assert shop.loads == 1


def test_step2_too_old_and_other_keys(shop):
    async def go():
        first = await cache.remember(KEY, shop.load, 5)
        shop.time += 4
        again = await cache.remember(KEY, shop.load, 5)
        other = await cache.remember(("graphs", 58), shop.load, 5)
        shop.time += 2
        return first, again, other, await cache.remember(KEY, shop.load, 5)

    assert asyncio.run(go()) == ("answer 1", "answer 1", "answer 2", "answer 3")


def test_step2_one_fan_leaves_the_others_get_it(shop):
    async def go():
        fans = [asyncio.create_task(cache.remember(KEY, shop.load, 5)) for _ in range(3)]
        await asyncio.sleep(0)
        fans[0].cancel()
        fans[1].cancel()
        return await fans[2]

    assert asyncio.run(go()) == "answer 1"


def test_step3_never_more_than_most(shop, monkeypatch):
    monkeypatch.setattr(cache, "MOST", 3)

    async def go():
        for number in range(5):
            await cache.remember(("graphs", number), shop.load, 5)

    asyncio.run(go())
    assert list(cache.saved) == [("graphs", 2), ("graphs", 3), ("graphs", 4)], "The oldest go"


def test_step4_an_error_is_not_remembered(shop):
    async def go():
        shop.error = OSError("the database is away")
        with pytest.raises(OSError):
            await cache.remember(KEY, shop.load, 5)
        shop.error = None
        return await cache.remember(KEY, shop.load, 5)

    assert asyncio.run(go()) == "answer 2"
