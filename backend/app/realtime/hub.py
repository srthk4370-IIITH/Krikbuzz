"""The fans connected to this backend. PRD 11.4.

IDEA: every fan has their own queue, like a letterbox. A new ball is dropped into every
letterbox, which is instant. A separate task per fan empties it over their connection, as
fast as their phone can take it. So one fan on a bad network never slows the others.

READ: this file knows nothing about Redis, Postgres or WebSockets.
"""

import asyncio
from dataclasses import dataclass, field

from app.config import settings


@dataclass(eq=False)  # READ: eq=False lets us keep clients in a set
class Client:
    # Room for the whole window, plus 500 live messages for a fan who is slow
    queue: asyncio.Queue[str] = field(
        default_factory=lambda: asyncio.Queue(maxsize=settings.replay_window + 500)
    )
    # Set when their letterbox is full. The /ws route sees it and hangs up
    too_slow: asyncio.Event = field(default_factory=asyncio.Event)
    # False while their tab is hidden, or nobody has touched it for 10 minutes. The website tells
    # us. It starts as True, so a program that never says anything counts as a fan who watches
    active: bool = True
    hinglish: bool = False  # they read the commentary in Hinglish. The website tells us that too
    sound: bool = False  # they have the commentator's voice on


class Hub:
    def __init__(self) -> None:
        self.clients: set[Client] = set()

    # READ: connect is "def", not "async def", and that is the cleverest part of the backend.
    #
    # Python runs one task at a time, and only switches to another at an await. There is no
    # await here, so nothing else can run between filling the letterbox and joining the
    # list. If a ball could arrive in that gap, this fan would miss it, and never know.
    #
    # That is why we need no lock. Add one await here, and the bug appears.
    def connect(self, snapshot: str, missed: list[str]) -> Client:
        c = Client()
        c.queue.put_nowait(snapshot)
        for m in missed:
            c.queue.put_nowait(m)
        self.clients.add(c)
        return c

    def broadcast(self, text: str) -> None:
        for c in list(self.clients):  # a copy, because disconnect changes the real one
            try:
                c.queue.put_nowait(text)
            except asyncio.QueueFull:
                c.too_slow.set()
                self.disconnect(c)

    def disconnect(self, client: Client) -> None:
        self.clients.discard(client)  # no error if they are already gone

    def watching(self) -> int:
        """How many fans really look at the page. The AI only works for them."""
        return sum(client.active for client in self.clients)

    def hinglish(self) -> int:
        """How many of those read Hinglish. Without them, the AI writes only English."""
        return sum(client.active and client.hinglish for client in self.clients)

    def listening(self) -> int:
        """How many have the sound on. Without them, the voice says nothing."""
        return sum(client.active and client.sound for client in self.clients)


hub = Hub()
