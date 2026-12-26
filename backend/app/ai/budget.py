"""How much the AI may spend today. PRD 27.1.

We have about $2.50, and it must last until 12 January. So every day gets its share:

    today's limit = money left this morning / days until 12 January, today included

The finished file at work, on 28 December. 26 and 27 December cost $0.10 each:

    await add(540, 50)            the AI answered: 540 tokens in, 50 out. Saved in ai_days
    await may_spend(0.7)          may commentary go on?
      rows from ai_days             26 Dec, 27 Dec, 28 Dec
      allowed(rows, today, 0.7)
        cost(...)                   before today: $0.20. Today so far: $0.05
        todays_limit(2.30, today)   2.30 / 16 days = $0.14375
        0.05 < 0.7 * 0.14375        0.05 < 0.1006, so the answer is True

What isn't spent today is still there tomorrow, so tomorrow's limit grows by itself.

Commentary may use 70% of the day (COMMENTARY). The rest is kept for Ask, because a fan notices
a missing answer, but a missing AI line still has its template line. The voice (ai/voice.py) has 15%
of its own, counted apart: it can't take anything from the commentary, nor the other way round.
"""

import logging
from datetime import date, datetime, timedelta, timezone

from tortoise.expressions import F

from app.models import AiDay

log = logging.getLogger(__name__)

TOTAL = 2.50  # dollars, about what was left on 25 December
LAST_DAY = date(2027, 1, 12)
IST = timezone(timedelta(hours=5, minutes=30))  # a day begins at midnight in India

# Dollars for ONE token. OpenAI's prices are for a million: $0.10 in, $0.50 out
PRICE_IN = 0.10 / 1_000_000
PRICE_OUT = 0.50 / 1_000_000
# For one second of voice: about $0.015 a minute. An estimate, look at it on OpenAI's usage page
PRICE_VOICE = 0.015 / 60

COMMENTARY = 0.7  # the share of a day for commentary, summaries and previews
EVERYTHING = 1.0  # the share for Ask
VOICE = 0.15


def today_in_india() -> date:
    """READ: the server's clock is UTC. There, 1 AM in India is still yesterday."""
    return datetime.now(IST).date()


def cost(tokens_in: int, tokens_out: int) -> float:
    """What these tokens cost, in dollars."""
    return tokens_in * PRICE_IN + tokens_out * PRICE_OUT


def todays_limit(left: float, today: date) -> float:
    """The dollars for the whole of today. left: what we had this morning."""
    # At least 1: after 12 January the days would be 0 or less
    days = max((LAST_DAY - today).days + 1, 1)
    return left / days


def allowed(rows: list[AiDay], today: date, share: float) -> bool:
    """Is there money left in this share of today? No database here, so it's easy to test."""
    limit = todays_limit(left_this_morning(rows, today), today)
    row = next((row for row in rows if row.day == today.isoformat()), AiDay())
    spent = cost(row.tokens_in, row.tokens_out)
    if share == EVERYTHING:  # the rest look only at what the texts have cost
        spent += voice_cost(row)
    return spent < share * limit


def allowed_voice(rows: list[AiDay], today: date) -> bool:
    """The same for the voice, with its own share."""
    limit = todays_limit(left_this_morning(rows, today), today)
    row = next((row for row in rows if row.day == today.isoformat()), AiDay())
    return voice_cost(row) < VOICE * limit


def voice_cost(row: AiDay) -> float:
    return row.voice_ms / 1000 * PRICE_VOICE


def left_this_morning(rows: list[AiDay], today: date) -> float:
    """TOTAL without the days before today."""
    before = sum(
        cost(row.tokens_in, row.tokens_out) + voice_cost(row)
        for row in rows
        if row.day != today.isoformat()
    )
    # Without today: else the limit would shrink with every answer
    return TOTAL - before


async def add(tokens_in: int, tokens_out: int) -> None:
    """Remember what one answer used. Never raises: the answer itself is fine."""
    day = today_in_india().isoformat()
    try:
        await AiDay.get_or_create(day=day)
        # READ: F() adds inside Postgres. Two backends and the worker all call this. If each read
        # the number, added, and saved it, two at the same moment would lose one answer
        await AiDay.filter(day=day).update(
            tokens_in=F("tokens_in") + tokens_in, tokens_out=F("tokens_out") + tokens_out
        )
    except Exception:
        log.exception("AI cost not saved")


async def add_voice(seconds: float) -> None:
    """Remember how long the voice has spoken. Never raises. READ: the same as add()."""
    day = today_in_india().isoformat()
    try:
        await AiDay.get_or_create(day=day)
        await AiDay.filter(day=day).update(voice_ms=F("voice_ms") + round(seconds * 1000))
    except Exception:
        log.exception("Voice cost not saved")


async def may_spend_on_voice() -> bool:
    """May the voice say something new today?"""
    return allowed_voice(await AiDay.all(), today_in_india())


async def may_spend(share: float) -> bool:
    """May this part of the AI still spend money today? may_spend(COMMENTARY)"""
    rows = await AiDay.all()  # one for each day, so never many
    return allowed(rows, today_in_india(), share)
