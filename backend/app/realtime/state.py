"""This backend's own copy of the live match. PRD 11.1.

READ: both backends keep a copy, and both apply the same balls with the same apply_ball, so
their scores always agree. Only listener.py changes it; everyone else just reads it.
"""

import json
from datetime import UTC, datetime, timedelta

from app import models
from app.config import settings
from app.engine.rules import apply_ball, start_innings
from app.engine.types import Ball, MatchState, Player
from app.matches.service import to_engine_ball
from app.realtime.messages import ball_message, snapshot_message
from app.realtime.window import Window

PAUSED_AFTER = timedelta(seconds=6)  # no ball for this long: the match is paused


class LiveMatch:
    def __init__(self) -> None:
        self._reset()
        self.loaded = False  # True once the first load from Postgres is done

    def _reset(self) -> None:
        self.state: MatchState | None = None  # None until there is a ball
        self.last_seq = 0
        self.last_ball_at: datetime | None = None
        self.window = Window(settings.replay_window)

    async def load(self) -> None:
        """Rebuild everything from Postgres, by replaying the saved balls."""
        self.loaded = False  # READ: until we finish, /ws asks new fans to try again
        teams = await models.Team.all()
        self._names = {team.id: team.name for team in teams}
        self.short_names = {team.id: team.short_name for team in teams}
        self._players = {
            row["id"]: Player(**row) for row in await models.Player.all().values()
        }
        match = await models.Match.get(id="demo")

        # READ: the window holds the last 1,500 balls, but its oldest ball is usually in the
        # middle of a T20. A score can only be built from a T20's first ball. So we start at
        # the first ball of the loop that the oldest one belongs to.
        oldest = max(match.last_seq - settings.replay_window + 1, 1)
        loop = (
            await models.Loop.filter(match_id="demo", first_seq__lte=oldest)
            .order_by("-first_seq")
            .first()
        )
        self._reset()
        if loop is not None:
            self.last_seq = loop.first_seq - 1
            for ball, bowled_at in await self.balls_after(self.last_seq):
                await self.add(ball, bowled_at)
            await self._add_ai_lines()
        self.loaded = True

    async def _add_ai_lines(self) -> None:
        """The window was filled with template lines. Put the saved AI lines in."""
        first = self.window.first_seq
        if first is None:
            return
        for row in await models.Commentary.filter(match_id="demo", seq__gte=first):
            line = {"text": row.text, "source": "ai", "voice": row.voice}
            if row.hinglish:  # only if somebody read Hinglish at that moment
                line |= {"hinglish": row.hinglish, "hinglishSource": "ai"}
            self.window.replace_commentary(row.seq, line)

    async def balls_after(self, seq: int) -> list[tuple[Ball, datetime]]:
        """Every saved ball after seq, oldest first, each with its time."""
        rows = await models.Ball.filter(match_id="demo", seq__gt=seq).order_by("seq")
        loop_ids = {row.loop_id for row in rows}
        loop_nos = {loop.id: loop.loop_no for loop in await models.Loop.filter(id__in=loop_ids)}
        return [(to_engine_ball(row, loop_nos[row.loop_id]), row.bowled_at) for row in rows]

    async def add(self, ball: Ball, bowled_at: datetime) -> str:
        """Apply the next ball. Returns its message as JSON text, ready to send."""
        if self.state is None or ball.loop_no != self.state.loop_no:
            await self._start_loop(ball)

        # READ: no await from here to the end. So nobody can ever see the new score without
        # the ball in the window, or the other way round
        apply_ball(self.state, ball)
        message = ball_message(self.state, ball, bowled_at, self.short_names)
        text = json.dumps(message)
        self.window.add(ball.seq, text)
        self.last_seq = ball.seq
        self.last_ball_at = bowled_at
        return text

    async def _start_loop(self, ball: Ball) -> None:
        """A new T20 begins: a fresh score, with the right teams."""
        loop = await models.Loop.get(match_id="demo", loop_no=ball.loop_no)
        first = loop.batting_first_id
        second = loop.team_b_id if first == loop.team_a_id else loop.team_a_id
        self.state = MatchState(
            loop_no=loop.loop_no,
            teams=self._names,
            players=self._players,
            last_seq=ball.seq - 1,
        )
        start_innings(self.state, 1, first, second)

    def agrees_with(self, ball: Ball, check_score: dict) -> bool:
        """Is our score after this ball the same as the simulator's?"""
        inn = self.state.innings[ball.innings - 1]
        return {"runs": inn.runs, "wickets": inn.wickets} == check_score

    @property
    def status(self) -> str:
        """READ: worked out from the time of the last ball, never saved. PRD 11.5."""
        if self.last_ball_at is None or datetime.now(UTC) - self.last_ball_at > PAUSED_AFTER:
            return "paused"
        return "live"

    def snapshot(self, missed: int, truncated: bool) -> str:
        """The current score as JSON text: the first thing every fan receives."""
        return json.dumps(
            snapshot_message(
                self.state, self.short_names, self.last_seq, self.status, missed, truncated
            )
        )


live = LiveMatch()
