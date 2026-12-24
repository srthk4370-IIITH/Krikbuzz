"""Sending a chat message, and reading old ones. PRD 16.

What happens when Rohan sends "  What a shot! ":

    send(rohan, "  What a shot! ")
      a. is he banned?                        no
      b. tidy(...)                            "What a shot!", 12 characters: fine
      c. rate_limit.seconds_to_wait("x7Kp")   0: he may
      d. moderation.check("What a shot!")     allowed
      e. saved in chat_messages, as number 991
      f. every fan gets {"type": "chat", "id": 991, "user": "Rohan", ...}
"""

import unicodedata

from app.bus import tell_fans
from app.chat import moderation, rate_limit
from app.errors import AppError
from app.models import ChatMessage, User

MATCH_ID = "demo"
LONGEST = 300
# They reverse the direction of the text after them, also in other people's messages
DIRECTION = set("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")


def tidy(text: str) -> str:
    """One line, without invisible control characters and without spaces around it."""
    # A new line or a tab is a control character too (category Cc), but it stands for a space
    text = " ".join(text.split())
    return "".join(
        letter for letter in text if unicodedata.category(letter) != "Cc" and letter not in DIRECTION
    ).strip()


def message_part(row: ChatMessage) -> dict:
    """A message, as the website gets it."""
    return {
        "id": row.id,
        "user": row.user_name,
        "text": row.text,
        "at": row.created_at.isoformat(),
    }


async def send(user: User, text: str) -> dict:
    """Check a message, save it, and show it to every fan."""
    if user.chat_banned_at is not None:
        raise AppError(403, "CHAT_BANNED", "You can't chat any more.")

    text = tidy(text)  # first, or five spaces would count as five characters
    if not 1 <= len(text) <= LONGEST:
        raise AppError(400, "INVALID_INPUT", "Write 1 to 300 characters.")

    wait = await rate_limit.seconds_to_wait(user.id)
    if wait > 0:
        raise AppError(
            429, "TOO_FAST", f"Slow down. Try again in {wait} seconds.", {"Retry-After": str(wait)}
        )

    # After the limit: a spammer must not make us call OpenAI hundreds of times
    verdict = await moderation.check(text)
    if not verdict.allowed:
        raise AppError(422, "ABUSIVE_CONTENT", "Please keep the chat friendly.")

    row = await ChatMessage.create(
        match_id=MATCH_ID,
        user_id=user.id,
        user_name=user.name,  # the name at this moment
        text=text,
        checked_by=verdict.checked_by,
    )
    # Saved first. A message that fans saw, but we lost, would be gone after a reload
    message = message_part(row)
    await tell_fans({"type": "chat"} | message)
    return message


async def history(before: int | None, limit: int) -> dict:
    """Messages older than the one with id before, newest first."""
    # READ: we page by id, not by page number. While you read page 1, new messages push the
    # others along, and page 2 would repeat some of them. "Older than 991" always stays the same
    query = ChatMessage.filter(match_id=MATCH_ID, status="visible")
    if before is not None:
        query = query.filter(id__lt=before)
    rows = await query.order_by("-id").limit(limit + 1)  # one extra: are there more?
    page = rows[:limit]
    return {
        "messages": [message_part(row) for row in page],
        "nextBefore": page[-1].id if len(rows) > limit else None,
    }
