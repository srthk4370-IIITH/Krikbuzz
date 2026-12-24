"""Chat messages that arrive through the WebSocket. The website sends them this way. PRD 16.5.

    the fan sends    {"type": "chat", "ref": 1, "token": "eyJhbGciOi...", "text": "What a shot!"}
    only they get    {"type": "chat_sent", "ref": 1, "message": {"id": 991, "user": "Rohan", ...}}
    or               {"type": "chat_error", "ref": 1, "status": 429, "code": "TOO_FAST", ...}

Everything else is the same as POST /chat: both call service.send, so the checks, the order and
the shared count in Redis can never differ.

READ: a request has an answer by itself. A WebSocket doesn't, so we need "ref": the website
gives every message a number, and we send it back with the answer. The token comes with each
message, because the socket was opened without a login: guests watch the match too.
"""

import json
import logging

from tortoise.exceptions import DBConnectionError

from app.auth import firebase
from app.auth.deps import find_user
from app.chat import service
from app.errors import AppError

log = logging.getLogger(__name__)

LONGEST = 20_000  # characters in one incoming message, the token included


async def answer(raw: str) -> dict:
    """Handle one message from a fan, and return what to send back to them. Never raises."""
    ref = None
    try:
        data = read(raw)
        ref = data["ref"]
        claims = await firebase.read_token(data["token"])
        user = await find_user(claims)
        message = await service.send(user, data["text"])
        return {"type": "chat_sent", "ref": ref, "message": message}
    except AppError as error:
        return problem(ref, error)
    except (DBConnectionError, OSError, TimeoutError) as error:
        log.error("Database not reachable", extra={"why": repr(error)})
        return problem(
            ref, AppError(503, "MATCH_PAUSED", "Something is down. Please try again soon.")
        )
    except Exception:
        # One bad message must not end the connection: the fan would stop getting balls
        log.exception("Chat message failed")
        return problem(
            ref, AppError(500, "INTERNAL_ERROR", "Something went wrong. Please try again.")
        )


def read(raw: str) -> dict:
    """The message as a dict with ref, token and text. 400 if it is anything else."""
    bad = AppError(400, "INVALID_INPUT", "This message can't be read.")
    if len(raw) > LONGEST:
        raise bad
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        raise bad from None
    if not isinstance(data, dict) or data.get("type") != "chat":
        raise bad
    if type(data.get("ref")) is not int:
        raise bad
    if not isinstance(data.get("token"), str) or not isinstance(data.get("text"), str):
        raise bad
    return data


def problem(ref: int | None, error: AppError) -> dict:
    return {
        "type": "chat_error",
        "ref": ref,
        "status": error.status,
        "code": error.code,
        "message": error.message,
    }
