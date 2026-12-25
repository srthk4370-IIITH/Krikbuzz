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
a missing answer, but a missing AI line still has its template line.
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

COMMENTARY = 0.7  # the share of a day for commentary, summaries and previews
EVERYTHING = 1.0  # the share for Ask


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
    before = 0.0
    spent = 0.0
    for row in rows:
        price = cost(row.tokens_in, row.tokens_out)
        if row.day == today.isoformat():
            spent += price
        else:
            before += price
    # Only "before" is taken away. With "spent" too, the limit would shrink with every answer
    left = TOTAL - before
    return spent < share * todays_limit(left, today)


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


async def may_spend(share: float) -> bool:
    """May this part of the AI still spend money today? may_spend(COMMENTARY)"""
    rows = await AiDay.all()  # one for each day, so never many
    return allowed(rows, today_in_india(), share)
