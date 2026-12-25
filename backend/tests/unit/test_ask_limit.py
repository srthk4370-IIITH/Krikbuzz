"""5 questions a minute for each fan: chat/rate_limit.py and ai/routes.py."""

import asyncio
from types import SimpleNamespace

import pytest

from app.ai import routes
from app.chat import rate_limit
from app.chat.rate_limit import ASK, CHAT
from app.errors import AppError


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    """No Redis, and nobody has asked anything yet."""
    monkeypatch.setattr(rate_limit, "client", None)
    rate_limit.sent.clear()
    yield
    rate_limit.sent.clear()


class FakeRedis:
    """Remembers what it was asked, and says: wait 20 seconds."""

    async def eval(self, script, keys, *values):
        self.values = values
        return 20_000


def test_step1_five_questions_a_minute():
    for now in (1000, 2000, 3000, 4000, 5000):
        assert rate_limit.count_in_memory("rohan", now, ASK) == 0
    assert rate_limit.count_in_memory("rohan", 41_000, ASK) == 20_000
    assert rate_limit.count_in_memory("rohan", 60_999, ASK) == 1
    assert rate_limit.count_in_memory("rohan", 61_000, ASK) == 0


def test_step1_chat_and_ask_have_their_own_list():
    for _ in range(5):
        rate_limit.count_in_memory("rohan", 1000, CHAT)
    assert rate_limit.count_in_memory("rohan", 1000, CHAT) == 10_000
    assert rate_limit.count_in_memory("rohan", 1000, ASK) == 0


@pytest.mark.parametrize("limit, key", [(ASK, "rl:ask:rohan"), (CHAT, "rl:chat:rohan")])
def test_step2_redis_gets_the_right_numbers(monkeypatch, limit, key):
    redis = FakeRedis()
    monkeypatch.setattr(rate_limit, "client", redis)
    assert asyncio.run(rate_limit.count_in_redis("rohan", 1000, limit)) == 20_000
    assert redis.values[:4] == (key, 1000, limit.window, limit.most)


def test_step3_without_redis():
    async def ask_six_times():
        return [await rate_limit.seconds_to_wait("rohan", ASK) for _ in range(6)]

    *first_five, sixth = asyncio.run(ask_six_times())
    assert first_five == [0] * 5
    assert 50 < sixth <= 60


def test_step3_with_redis(monkeypatch):
    redis = FakeRedis()
    monkeypatch.setattr(rate_limit, "client", redis)
    assert asyncio.run(rate_limit.seconds_to_wait("rohan", ASK)) == 20
    assert redis.values[0] == "rl:ask:rohan"


def test_with_redis_away_we_count_in_memory(monkeypatch):
    class Away:
        async def eval(self, *_):
            raise ConnectionError("no Redis")

    monkeypatch.setattr(rate_limit, "client", Away())

    async def ask_six_times():
        return [await rate_limit.seconds_to_wait("rohan", ASK) for _ in range(6)]

    *first_five, sixth = asyncio.run(ask_six_times())
    assert first_five == [0] * 5
    assert 50 < sixth <= 60


def test_step4_the_sixth_question_never_reaches_the_ai(monkeypatch):
    asked = []

    async def answer(question):
        asked.append(question)
        return {"answer": "Rawat"}

    monkeypatch.setattr(routes.agent, "answer", answer)
    monkeypatch.setattr(routes, "check_ready", lambda: None)
    monkeypatch.setattr(routes.live, "state", object())

    async def ask(user_id):
        body = routes.AskBody(question="Who is batting?")
        return await routes.ask("demo", body, SimpleNamespace(id=user_id))

    async def play():
        for _ in range(5):
            await ask("rohan")
        with pytest.raises(AppError) as caught:
            await ask("rohan")
        await ask("asha")  # another fan can still ask
        return caught.value

    error = asyncio.run(play())
    assert (error.status, error.code) == (429, "TOO_FAST")
    assert 50 < int(error.headers["Retry-After"]) <= 60
    assert len(asked) == 6  # five from Rohan, one from Asha
