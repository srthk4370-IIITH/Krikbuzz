"""The last hour of balls, in memory. PRD 11.2.

A fan who lost signal gets the missed balls from here, without asking Postgres.
READ: there is no await anywhere in this file, on purpose. hub.py explains why.
"""

from collections import deque


class Window:
    def __init__(self, size: int) -> None:
        self._balls: deque[tuple[int, str]] = deque(maxlen=size)

    def add(self, seq: int, text: str) -> None:
        self._balls.append((seq, text))

    def after(self, since: int) -> tuple[list[str], bool]:
        """(the texts of every ball after since, whether some were already dropped)."""
        balls = [text for seq, text in self._balls if seq > since]
        too_old = False
        if since > 0 and self._balls:
            too_old = self._balls[0][0] > since + 1
        return balls, too_old

    @property
    def first_seq(self) -> int | None:
        """The oldest ball in here. None if there is none."""
        return self._balls[0][0] if self._balls else None
