"""Sends a wicket to every browser that asked for it. PRD 19.14. The worker calls start_push.

    start_push(loop_id, state, ball)     a wicket? Then make the text, and start a task
      wicket_message(state, ball)          {"title": "WICKET! Arjun Rawat 45 (30)", "body": ...}
      send_to_all(57, message)             the task: every browser that wants match 57, 50 at once
        send_one(subscription, text)         one browser. Gone for good? Then delete it

How it reaches the phone: push/routes.py, at the top.
"""

import asyncio
import json
import logging

from pywebpush import WebPushException, webpush_async

from app import models
from app.config import settings
from app.engine.scorecard import batter_view, score_view
from app.engine.types import Ball, MatchState

log = logging.getLogger(__name__)

SECONDS = 10  # for one browser
AT_ONCE = 50
TOO_LATE = 4  # balls. After a break the worker catches up, and nobody wants 7 old wickets
KEEP = 60  # seconds the push service keeps it for a phone that is off. Later it is old news
GONE = (404, 410)  # the fan removed the permission, or the browser
CONTACT = "https://krikbuzz.saarthaksingh0403.workers.dev"  # who we are, for the push services
tasks: set[asyncio.Task] = set()  # the alerts being sent right now


def wicket_message(state: MatchState, ball: Ball) -> dict:
    """What the notification says."""
    inn = state.innings[ball.innings - 1]
    out = batter_view(state, inn, inn.batters[ball.player_out_id])
    score = score_view(state, inn)
    # Phones cut long titles, so the most important words come first
    return {
        "title": f"WICKET! {out['name']} {out['runs']} ({out['balls']})",
        "body": f"{out['howOut']}. {score['battingTeam']} {score['runs']}/{score['wickets']} "
        f"after {score['overs']} overs",
    }


async def send_one(subscription: models.PushSubscription, text: str) -> None:
    """One browser. Never raises: the others must still get theirs."""
    try:
        async with asyncio.timeout(SECONDS):
            await webpush_async(
                subscription_info={
                    "endpoint": subscription.endpoint,
                    "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
                },
                data=text,
                vapid_private_key=settings.vapid_private_key,
                # READ: a new dict every time. webpush writes the address of the push service into
                # it, so a shared one would be wrong for the next browser
                vapid_claims={"sub": CONTACT},
                ttl=KEEP,
            )
    except WebPushException as error:
        status = getattr(error.response, "status", None)
        # Only the ones that are gone for good. 429 and 500 mean "busy": deleting then would lose
        # all our fans in one bad minute at Google
        if status in GONE:
            await subscription.delete()
        else:
            log.warning("Alert not sent", extra={"status": status})
    except Exception as error:  # noqa: BLE001 - whatever it is, only this browser has it
        log.warning("Alert not sent", extra={"why": repr(error)})


async def send_to_all(loop_no: int, message: dict) -> None:
    """Runs on its own, next to the worker."""
    try:
        text = json.dumps(message)
        some = asyncio.Semaphore(AT_ONCE)

        async def one(subscription):
            async with some:
                await send_one(subscription, text)

        subscriptions = await models.PushSubscription.filter(loop_no=loop_no)
        await asyncio.gather(*(one(subscription) for subscription in subscriptions))
        log.info("Wicket alerts sent", extra={"browsers": len(subscriptions)})
    except Exception:
        log.exception("Wicket alerts failed")


async def start_push(loop_id: int, state: MatchState, ball: Ball) -> None:
    """The worker's job: at a wicket, start sending."""
    if ball.wicket_type is None or not settings.vapid_private_key:
        return
    match = await models.Match.get(id="demo")
    if match.last_seq - ball.seq > TOO_LATE:
        return
    # The text now, not in the task: state changes with the next ball.
    # READ: create_task, not await: one slow phone would hold up the points and the commentary
    task = asyncio.create_task(send_to_all(state.loop_no, wicket_message(state, ball)))
    tasks.add(task)
    task.add_done_callback(tasks.discard)
