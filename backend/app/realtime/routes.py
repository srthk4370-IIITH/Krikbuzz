"""The WebSocket: /ws?matchId=demo&since=812. PRD 11.3.

A normal request gets one answer, and is over. A WebSocket stays open, and both sides can
send at any time. That is how a ball reaches a phone without the phone asking.
"""

import asyncio
import json

from fastapi import (
    APIRouter,
    WebSocket,
    WebSocketDisconnect,
    WebSocketException,
    status,
)

from app.chat.socket import answer
from app.realtime.hub import Client, hub
from app.realtime.messages import heartbeat_text
from app.realtime.state import live

router = APIRouter()

HEARTBEAT_SECONDS = 4  # the website reconnects after 10 seconds of silence


@router.websocket("/ws")
async def ws(socket: WebSocket) -> None:
    # READ: refuse before accept(), so a bad address never becomes a connection
    since = read_since(socket)
    if not live.loaded:  # we just started, and don't know the score yet
        raise WebSocketException(status.WS_1013_TRY_AGAIN_LATER)
    await socket.accept()

    # READ: no await in these three lines, for the reason in hub.py: no ball can arrive
    # between reading the window and joining the list of fans
    missed, truncated = live.window.after(since) if since is not None else ([], False)
    snapshot = live.snapshot(len(missed), truncated)
    client = hub.connect(snapshot, missed)

    # READ: three things run at the same time for this fan:
    #   send_all         sends them everything in their queue
    #   receive_all      handles their chat messages, and ends when they leave. send_all alone
    #                    would only notice that at the next message, when sending fails
    #   too_slow.wait()  ends when broadcast finds their queue full
    # Whichever ends first, this fan is finished, so we stop the other two
    tasks = [
        asyncio.create_task(send_all(socket, client)),
        asyncio.create_task(receive_all(socket, client)),
        asyncio.create_task(client.too_slow.wait()),
    ]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        # READ: finally runs after an error too. Without it, fans who left would stay in the
        # list, and their queues would fill up with balls nobody reads
        hub.disconnect(client)
        for task in tasks:
            task.cancel()
        # READ: cancel only asks a task to stop. This waits until all three really have.
        # return_exceptions: a failed send to a closed phone is normal, not an error for us
        await asyncio.gather(*tasks, return_exceptions=True)

    # READ: 1013 means "try again later". The website reconnects with since=..., and gets
    # everything it missed from the window
    if client.too_slow.is_set():
        await socket.close(code=status.WS_1013_TRY_AGAIN_LATER)


def read_since(socket: WebSocket) -> int | None:
    """The last ball this fan has, or None if they only want live balls."""
    # READ: an unknown match, or a since that isn't a number, is refused. 1008 means
    # "your request breaks the rules"
    if socket.query_params.get("matchId") != "demo":
        raise WebSocketException(status.WS_1008_POLICY_VIOLATION, "Unknown match")
    text = socket.query_params.get("since")
    if text is None:
        return None
    try:
        return int(text)
    except ValueError as error:
        raise WebSocketException(status.WS_1008_POLICY_VIOLATION, "Bad since") from error


async def send_all(socket: WebSocket, client: Client) -> None:
    """Empty the fan's letterbox over their connection, forever."""
    while True:
        # READ: wait for the next text, but at most 4 seconds. Balls come every 2.5 seconds,
        # so the time only runs out when the match is paused. Then we send a heartbeat, or
        # the website would think the connection is dead and reconnect again and again.
        # If a ball arrives just as the time runs out, it stays in the queue for next time
        try:
            async with asyncio.timeout(HEARTBEAT_SECONDS):
                text = await client.queue.get()
        except TimeoutError:
            text = heartbeat_text(live.last_seq)

        # READ: on a bad network this waits. Only this fan's task waits, nobody else's
        await socket.send_text(text)


def read_watching(text: str) -> tuple[bool, bool, bool] | None:
    """(on, hinglish, sound) if this is {"type": "watching", "on": ...}. None if it is anything else."""
    if len(text) > 100:  # a chat message, with its long token. No need to read it twice
        return None
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or data.get("type") != "watching":
        return None
    on = data.get("on")
    if not isinstance(on, bool):
        return None
    return on, data.get("hinglish") is True, data.get("sound") is True


async def receive_all(socket: WebSocket, client: Client) -> None:
    """Handle what the fan sends: chat, and "nobody is looking". Ends when the fan leaves."""
    # READ: reading is also how we find out that the connection is closed: receive_text then
    # raises WebSocketDisconnect.
    #
    # One message at a time: the next one is only read when this one is done. So a fan who sends
    # a thousand at once waits for themselves, and nobody else notices.
    #
    # The answer goes into the fan's own letterbox, because only send_all may write to the
    # socket. Everyone else gets the message through Redis, like every live message
    try:
        while True:
            text = await socket.receive_text()
            watching = read_watching(text)
            if watching is not None:
                client.active, client.hinglish, client.sound = watching
                continue
            reply = await answer(text)
            client.queue.put_nowait(json.dumps(reply))
    except WebSocketDisconnect:
        return
    except (asyncio.QueueFull, KeyError):
        # Their letterbox is full, or they sent bytes in place of text: hang up. They reconnect
        return
