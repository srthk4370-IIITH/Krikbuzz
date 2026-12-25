"""Remembers answers that cost the database work. PRD 18.

When an over ends, every open website asks for the graphs in the same moment:

    fan 1    remember(("graphs", 57, 8120), load)    nothing saved: starts load(), and waits
    fan 2    remember(("graphs", 57, 8120), load)    load() is running already: waits for the same
    ...
    fan 100                                          the same
             load() is done                          all 100 get it. Postgres was asked once

The trick: we save the TASK, not its answer. A task is there from the first moment, the answer only
later. If we saved the answer, fans 2 to 100 would find nothing yet, and all would ask Postgres.

Each backend has its own memory. Not in Redis: two reads instead of one is fine, and a trip to
Redis would cost more than it saves.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

MOST = 200  # answers. The graphs of one T20 are about 15 KB, so this is 3 MB at most


@dataclass
class Saved:
    task: asyncio.Task  # running, or done with the answer in it
    until: float  # time.monotonic() after which it is too old


saved: dict[tuple, Saved] = {}  # Python's dicts keep their order, so the oldest is the first


async def remember(key: tuple, load: Callable[[], Awaitable[Any]], seconds: float) -> Any:
    """The answer of load(), from memory if we have it. Don't change what you get: others have it too.

    key says exactly what is asked: ("season", 9). load is the function, without ()."""
    now = time.monotonic()
    found = saved.get(key)
    if found and found.until > now:
        # READ: shield, because if a fan closes the website while they wait, only their waiting
        # is cancelled, not the task that the others wait for
        return await asyncio.shield(found.task)

    task = asyncio.create_task(load())
    saved.pop(key, None)  # so that the new one goes to the end, and the oldest stays first
    saved[key] = Saved(task, now + seconds)
    if len(saved) > MOST:
        saved.pop(next(iter(saved)))

    try:
        return await asyncio.shield(task)
    except Exception:
        saved.pop(key, None)  # an error must not stay: the next fan tries again
        raise
