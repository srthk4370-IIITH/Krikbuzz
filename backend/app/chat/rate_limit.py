"""How often a fan may do something. PRD 16.2.

    CHAT    5 messages in any 10 seconds
    ASK     5 questions in any 60 seconds, because every question costs us money

It is used like this:

    wait = await seconds_to_wait("rohan")         chat. 0: he may send it. 2: wait 2 seconds
    wait = await seconds_to_wait("rohan", ASK)    the same for a question

Both have their own list, so five chat messages don't use up his questions.

We remember WHEN each fan sent their last messages, in milliseconds. Rohan's list:

    [1000, 3000, 4000, 6000, 8000]              five messages

    now 9000     drop everything from 10 seconds ago or older: nothing. Still five: refused.
                 The oldest is from 1000 and drops out at 11000, so he waits 2000 ms
    now 11000    1000 is exactly 10 seconds ago: dropped. Four are left, so he may send,
                 and the list becomes [3000, 4000, 6000, 8000, 11000]

The logic is here twice:
    count_in_memory   in Python, with a normal list. Used when Redis is away, and in tests
    count_in_redis    the same steps for Redis. We have two backends, and they must share one
                      list. Otherwise a fan gets 5 messages from each
"""

import asyncio
import logging
import math
import time
from secrets import token_hex
from typing import NamedTuple

from redis import asyncio as redis
from redis.exceptions import RedisError

from app.config import settings

log = logging.getLogger(__name__)


class Limit(NamedTuple):
    name: str  # keeps the lists of chat and Ask apart
    most: int  # this many
    window: int  # in this many milliseconds


CHAT = Limit("chat", 5, 10_000)
ASK = Limit("ask", 5, 60_000)

client = redis.from_url(settings.redis_url) if settings.redis_url else None
sent: dict[str, list[int]] = {}  # only for count_in_memory: {"rl:chat:rohan": [1000, 3000]}


def count_in_memory(user_id: str, now: int, limit: Limit = CHAT) -> int:
    """0 if he may do it now, else the milliseconds to wait."""
    key = f"rl:{limit.name}:{user_id}"
    times = [t for t in sent.get(key, []) if t > now - limit.window]
    sent[key] = times
    if len(times) >= limit.most:
        return times[0] + limit.window - now  # until the oldest one drops out
    # Only now: if refused messages counted too, a fan who keeps clicking would never get in again
    times.append(now)
    return 0


# Why not simply ask Redis three questions from Python: "how many?", then "add one"? Rohan clicks
# twice, and the clicks go to backend 1 and backend 2. Both ask "how many?", both hear 4, and
# both add one: 6 messages. Redis runs a script in one go, and nobody else gets in between.
#
# The language is Lua. The list is a "sorted set": members with a number each, always sorted by the
# number. Our number is the time, and the member a unique text, because a set keeps equal ones
# only once. PEXPIRE: Redis forgets a fan who hasn't written anything for 10 seconds
SCRIPT = """
local key = KEYS[1]
local now, window, limit, member = tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3]), ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
if redis.call('ZCARD', key) >= limit then
  local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')[2]
  return oldest + window - now
end
redis.call('ZADD', key, now, member)
redis.call('PEXPIRE', key, window)
return 0
"""


async def count_in_redis(user_id: str, now: int, limit: Limit = CHAT) -> int:
    """The same as count_in_memory, but both backends share the count."""
    # Two messages in the same millisecond need different members, so we add
    # some random letters: "1766534400000-9f3a21bc"
    member = f"{now}-{token_hex(4)}"
    key = f"rl:{limit.name}:{user_id}"
    # The script reads these by position, so their order matters
    return await client.eval(SCRIPT, 1, key, now, limit.window, limit.most, member)


async def seconds_to_wait(user_id: str, limit: Limit = CHAT) -> int:
    """0 if this fan may do it now. Counts it, too."""
    now = int(time.time() * 1000)
    if client is None:
        wait = count_in_memory(user_id, now, limit)
    else:
        # Redis is away: each backend counts for itself. A fan with a connection to both could
        # get twice as many, but nobody is refused by mistake, and nobody is without a limit
        try:
            async with asyncio.timeout(1):
                wait = await count_in_redis(user_id, now, limit)
        except (RedisError, OSError, TimeoutError) as error:
            log.warning("Counting in memory, Redis is away", extra={"why": repr(error)})
            wait = count_in_memory(user_id, now, limit)
    return math.ceil(wait / 1000)  # rounded up: 1.2 seconds is "wait 2"


async def close() -> None:
    """Call once when the process stops."""
    if client is not None:
        await client.aclose()
