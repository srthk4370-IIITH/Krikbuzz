"""Wicket alerts: a browser signs up for them, or leaves. PRD 19.14.

    GET    /api/push/key              everyone   { key }        our public key, null if push is off
    POST   /api/push/subscriptions    a fan      { endpoint, keys: { p256dh, auth } }    201 { loopNo }
    DELETE /api/push/subscriptions    a fan      { endpoint }                            200

The way of one alert:

    1. The fan taps the bell. The browser asks Google (Chrome), Mozilla or Apple for an address:
       the endpoint. Our public key goes with it, so only we can send there
    2. The website sends us the endpoint. We save it here
    3. A wicket: the worker sends a text to every endpoint, signed with our private key (service.py)
    4. Google passes it on to the phone. It wakes up frontend/public/push.js, even if our website
       is closed, and that shows the notification
"""

from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter
from pydantic import BaseModel, StringConstraints

from app.auth.deps import CurrentUser
from app.config import settings
from app.errors import AppError
from app.models import PushSubscription
from app.realtime.state import live

router = APIRouter(prefix="/api/push")

# Chrome, Edge and Android; Firefox; Windows; Safari. A dot in front: any name that ends like this
PUSH_SERVICES = (
    "fcm.googleapis.com",
    ".push.services.mozilla.com",
    ".notify.windows.com",
    ".push.apple.com",
)
MOST = 5  # browsers for one fan


class Keys(BaseModel):
    p256dh: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{87}=?$")]
    auth: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{22}(==)?$")]


class Subscription(BaseModel):
    endpoint: Annotated[str, StringConstraints(max_length=1000)]
    keys: Keys


class Leaving(BaseModel):
    endpoint: Annotated[str, StringConstraints(max_length=1000)]


def is_push_service(endpoint: str) -> bool:
    """READ: our server calls this address later. Without the check, somebody could give us any
    address, such as one inside our own network, and we would knock there for them."""
    try:
        parts = urlsplit(endpoint)
        host, port = parts.hostname or "", parts.port
    except ValueError:
        return False
    known = any(host == name or (name[0] == "." and host.endswith(name)) for name in PUSH_SERVICES)
    return parts.scheme == "https" and port is None and parts.username is None and known


@router.get("/key")
async def key():
    return {"key": settings.vapid_public_key or None}


@router.post("/subscriptions", status_code=201)
async def subscribe(body: Subscription, user: CurrentUser):
    if not is_push_service(body.endpoint):
        raise AppError(400, "INVALID_INPUT", "This browser can't get alerts from us.")
    # READ: alerts are for one T20. Our matches never stop, and nobody wants a wicket every 7 minutes
    # for the rest of the week. Between two T20s it is for the next one
    state = live.state
    loop_no = 1 if state is None else state.loop_no + state.finished
    # Not create: a second tap comes with the same endpoint, and that is unique
    await PushSubscription.update_or_create(
        endpoint=body.endpoint,
        defaults={
            "user_id": user.id,
            "p256dh": body.keys.p256dh,
            "auth": body.keys.auth,
            "loop_no": loop_no,
        },
    )
    # Only the newest 5 stay, so nobody can make us send thousands
    old = await PushSubscription.filter(user_id=user.id).order_by("-id").offset(MOST)
    await PushSubscription.filter(id__in=[row.id for row in old]).delete()
    return {"loopNo": loop_no}


@router.delete("/subscriptions")
async def unsubscribe(body: Leaving, user: CurrentUser):
    # user_id too: nobody can switch off the alerts of somebody else
    await PushSubscription.filter(endpoint=body.endpoint, user_id=user.id).delete()
    return {}
