"""What the AI may spend in a day: ai/budget.py.

uv run pytest tests/unit/test_budget.py -q -k step1
"""

import asyncio
from datetime import date
from types import SimpleNamespace

import pytest

from app.ai import budget, client
from app.models import AiDay

TODAY = date(2026, 12, 28)


def day(text: str, dollars: float) -> AiDay:
    """A day that cost this much: only tokens in, 10 million for a dollar."""
    return AiDay(day=text, tokens_in=round(dollars * 10_000_000), tokens_out=0)


def test_step1_cost():
    assert budget.cost(540, 50) == pytest.approx(0.000079)
    assert budget.cost(1_000_000, 0) == pytest.approx(0.10)
    assert budget.cost(0, 1_000_000) == pytest.approx(0.50)


@pytest.mark.parametrize(
    "today, days",
    [
        (date(2026, 12, 26), 18),
        (TODAY, 16),
        (date(2027, 1, 12), 1),
        (date(2027, 1, 13), 1),
        (date(2027, 1, 31), 1),
    ],
)
def test_step2_todays_limit(today, days):
    assert budget.todays_limit(2.30, today) == pytest.approx(2.30 / days)


BEFORE = [("2026-12-26", 0.10), ("2026-12-27", 0.10)]  # leaves 2.30: 0.14375 for the 28th


@pytest.mark.parametrize(
    "spent, share, answer",
    [
        (0.05, 0.7, True),
        (0.10, 0.7, True),  # the limit for commentary is 0.1006
        (0.102, 0.7, False),
        (0.102, 1.0, True),  # Ask goes on
        (0.143, 1.0, True),  # fails if "spent" is also taken away from the money left
        (0.145, 1.0, False),
    ],
)
def test_step3_allowed(spent, share, answer):
    rows = [day(*one) for one in [*BEFORE, ("2026-12-28", spent)]]
    assert budget.allowed(rows, TODAY, share) is answer


def test_step3_first_day_and_no_money():
    assert budget.allowed([], TODAY, 0.7) is True
    assert budget.allowed([day("2026-12-26", 2.50)], TODAY, 1.0) is False
    assert budget.allowed([day("2026-12-26", 2.60)], TODAY, 1.0) is False


def test_the_voice_has_its_own_share():
    limit = 0.15 * 2.30 / 16
    seconds = limit / budget.PRICE_VOICE
    rows = [day(*one) for one in BEFORE]
    assert budget.allowed_voice(rows, TODAY) is True
    today = day("2026-12-28", 0.10)
    today.voice_ms = round(seconds * 1000) - 50
    assert budget.allowed_voice([*rows, today], TODAY) is True, "The texts don't count here"
    today.voice_ms += 100
    assert budget.allowed_voice([*rows, today], TODAY) is False
    assert budget.allowed([*rows, today], TODAY, 0.7) is True, "The voice doesn't count here"
    today.tokens_in = 1_300_000  # $0.13, and the voice $0.02: together more than $0.14375
    assert budget.allowed([*rows, today], TODAY, 1.0) is False
    # What the voice cost yesterday is gone today
    rows[0].voice_ms = 1_000_000  # $0.25
    assert budget.left_this_morning(rows, TODAY) == pytest.approx(2.05)


def test_step4_never_raises(monkeypatch):
    class Away:
        @staticmethod
        async def get_or_create(**_):
            raise ConnectionError("no database")

    monkeypatch.setattr(budget, "AiDay", Away)
    asyncio.run(budget.add(540, 50))
    asyncio.run(budget.add_voice(3.2))


def test_step5_may_spend(monkeypatch):
    class Table:
        @staticmethod
        async def all():
            return [day(*one) for one in [*BEFORE, ("2026-12-28", 0.12)]]

    monkeypatch.setattr(budget, "AiDay", Table)
    monkeypatch.setattr(budget, "today_in_india", lambda: TODAY)
    assert asyncio.run(budget.may_spend(budget.COMMENTARY)) is False
    assert asyncio.run(budget.may_spend(budget.EVERYTHING)) is True


def test_every_answer_is_counted(monkeypatch):
    counted = []

    async def create(**_):
        return SimpleNamespace(
            usage=SimpleNamespace(prompt_tokens=540, completion_tokens=50),
            choices=[SimpleNamespace(message="Hello!")],
        )

    async def add(tokens_in, tokens_out):
        counted.append((tokens_in, tokens_out))

    completions = SimpleNamespace(create=create)
    monkeypatch.setattr(client, "ai", SimpleNamespace(chat=SimpleNamespace(completions=completions)))
    monkeypatch.setattr(budget, "add", add)
    assert asyncio.run(client.ask([], 1)) == "Hello!"
    assert counted == [(540, 50)]
