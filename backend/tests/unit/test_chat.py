"""The chat: the count in Python (step1) and send (step3).

The script for Redis (step2) is tested in tests/contract/test_rate_limit.py.
"""

import asyncio
import os
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

# app.config needs these two. They are never used here, and never replace real ones
os.environ.setdefault("DATABASE_URL", "postgres://unused")
os.environ.setdefault("INTERNAL_KEY", "unused")

from app.chat import rate_limit, service
from app.chat.moderation import Verdict
from app.errors import AppError

# ---------- Step 1: count_in_memory ----------


@pytest.fixture(autouse=True)
def nobody_has_sent_anything():
    rate_limit.sent.clear()


def test_step1_five_are_allowed_and_the_sixth_waits():
    answers = [rate_limit.count_in_memory("rohan", now) for now in (1000, 3000, 4000, 6000, 8000)]
    assert answers == [0, 0, 0, 0, 0]
    # The first one was at 1000, so at 11000 it is too old to count
    assert rate_limit.count_in_memory("rohan", 9000) == 2000
    assert rate_limit.count_in_memory("rohan", 10_999) == 1
    assert rate_limit.count_in_memory("rohan", 11_000) == 0


def test_step1_a_refused_message_is_not_counted():
    for now in (1000, 1000, 1000, 1000, 1000, 2000, 3000, 4000):
        rate_limit.count_in_memory("rohan", now)
    assert rate_limit.sent["rl:chat:rohan"] == [1000] * 5


def test_step1_every_fan_has_their_own_count():
    for _ in range(5):
        rate_limit.count_in_memory("rohan", 1000)
    assert rate_limit.count_in_memory("rohan", 1000) > 0
    assert rate_limit.count_in_memory("asha", 1000) == 0


# ---------- Step 3: send, with stand-ins that write down who was called ----------


@pytest.fixture
def calls(monkeypatch):
    """Everything send() did, in order. Change calls.wait or calls.allowed for another answer."""
    calls = SimpleNamespace(names=[], wait=0, allowed=True, saved=None, told=None)

    async def seconds_to_wait(user_id):
        assert user_id == "x7Kp"
        calls.names.append("rate limit")
        return calls.wait

    async def check(text):
        calls.names.append("moderation")
        return Verdict(allowed=calls.allowed, checked_by="ai")

    async def create(**values):
        calls.names.append("save")
        calls.saved = values
        return SimpleNamespace(id=991, created_at=datetime(2026, 12, 24, tzinfo=UTC), **values)

    async def tell_fans(message):
        calls.names.append("tell fans")
        calls.told = message

    monkeypatch.setattr(service.rate_limit, "seconds_to_wait", seconds_to_wait)
    monkeypatch.setattr(service.moderation, "check", check)
    monkeypatch.setattr(service, "ChatMessage", SimpleNamespace(create=create))
    monkeypatch.setattr(service, "tell_fans", tell_fans)
    return calls


ROHAN = SimpleNamespace(id="x7Kp", name="Rohan", chat_banned_at=None)


def refused(user, text) -> AppError:
    with pytest.raises(AppError) as caught:
        asyncio.run(service.send(user, text))
    return caught.value


def test_step3_a_good_message(calls):
    message = asyncio.run(service.send(ROHAN, "  What a shot!\n"))
    assert calls.names == ["rate limit", "moderation", "save", "tell fans"]
    assert calls.saved == {
        "match_id": "demo",
        "user_id": "x7Kp",
        "user_name": "Rohan",
        "text": "What a shot!",
        "checked_by": "ai",
    }
    assert message == {
        "id": 991,
        "user": "Rohan",
        "text": "What a shot!",
        "at": "2026-12-24T00:00:00+00:00",
    }
    assert calls.told == {"type": "chat"} | message


def test_step3_banned(calls):
    banned = SimpleNamespace(id="x7Kp", name="Rohan", chat_banned_at=datetime.now(UTC))
    error = refused(banned, "Hello")
    assert (error.status, error.code) == (403, "CHAT_BANNED")
    assert calls.names == []


@pytest.mark.parametrize("text", ["", "   ", "\n\t", "\x00", "x" * 301])
def test_step3_wrong_length(calls, text):
    error = refused(ROHAN, text)
    assert (error.status, error.code) == (400, "INVALID_INPUT")
    assert calls.names == []


def test_step3_300_characters_are_fine(calls):
    assert len(asyncio.run(service.send(ROHAN, "x" * 300 + "  "))["text"]) == 300


def test_step3_too_fast(calls):
    calls.wait = 7
    error = refused(ROHAN, "Hello")
    assert (error.status, error.code) == (429, "TOO_FAST")
    assert error.headers == {"Retry-After": "7"}
    assert calls.names == ["rate limit"]  # OpenAI was not asked


def test_step3_abusive(calls):
    calls.allowed = False
    error = refused(ROHAN, "you 1d10t")
    assert (error.status, error.code) == (422, "ABUSIVE_CONTENT")
    assert calls.names == ["rate limit", "moderation"]  # not saved, and nobody saw it


def test_tidy():
    assert service.tidy("a\n\n b\tc") == "a b c"
    assert service.tidy("a\x07b") == "ab"
    assert service.tidy("\u202eabc") == "abc"
    assert service.tidy("क्या शॉट है 👨‍👩‍👧") == "क्या शॉट है 👨‍👩‍👧"
