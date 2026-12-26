"""Before a match: app/ai/preview.py.

uv run pytest tests/unit/test_preview.py -q -k step1
"""

import asyncio
import json
from types import SimpleNamespace

import pytest

from app.ai import preview

FACTS = {
    "season": {"number": 7, "thisMatch": "match 5 of 6"},
    "teams": [
        {"name": "Chai Tapri Chargers", "playerToWatch": {"id": 14, "name": "Arjun Rawat", "runs": 141}},
        {"name": "Terrace Tigers", "playerToWatch": {"id": 27, "name": "Dev Menon", "wickets": 9}},
    ],
}
GOOD = {"text": "Match 5 of 6.", "players": [
    {"id": 14, "name": "Arjun Rawat", "team": "Chai Tapri Chargers", "why": "He has 141 runs."},
    {"id": 27, "name": "Dev Menon", "team": "Terrace Tigers", "why": "Watch the slower ball."},
]}  # fmt: skip


def row(player_id, runs=0, wickets=0):
    return SimpleNamespace(player_id=player_id, runs=runs, wickets=wickets)


def reply(text="Match 5 of 6.", players=("He has 141 runs.", "Watch the slower ball.")) -> str:
    return json.dumps({"preview": text, "players": list(players)})


def test_step1_a_wicket_is_worth_20_runs():
    assert preview.worth([row(1, 30, 1), row(1, 12)]) == 62
    assert preview.worth([]) == 0


def test_step2_the_star():
    rows = [row(1, 50), row(2, 5, 2), row(1, 10), row(2, 0, 2), row(3, 70)]
    assert preview.star(rows) == 2  # 85, before 70 and 60


def test_no_star_without_runs_or_wickets():
    assert preview.star([]) is None
    assert preview.star([row(1), row(2)]) is None


def test_step3_saved_then_sent(monkeypatch):
    done = []

    class Rows:
        async def update(self, **values):
            done.append(("saved", values))

    async def tell_fans(message):
        done.append(("sent", message))

    monkeypatch.setattr(preview.models.Loop, "filter", lambda **which: done.append(which) or Rows())
    monkeypatch.setattr(preview, "tell_fans", tell_fans)
    asyncio.run(preview.save_and_tell(9, 57, GOOD))
    assert done == [
        {"id": 9},
        ("saved", {"preview": GOOD}),
        ("sent", {"type": "match_preview", "loopNo": 57, **GOOD}),
    ]


def test_a_good_reply():
    assert preview.accept(reply(), FACTS) == GOOD


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "Welcome!",
        "[]",
        reply(""),
        reply(players=["Only one."]),
        reply(players=["", "Watch the slower ball."]),
        reply("x" * 800),
        reply("They have 77 points."),  # a made-up number
        reply("Player 14 is ready."),  # an id is not a fact
    ],
)
def test_a_bad_reply(bad):
    assert preview.accept(bad, FACTS) is None


def test_the_ai_never_sees_an_id():
    assert '"id"' not in preview.messages_for(FACTS)[1]["content"]
    assert FACTS["teams"][0]["playerToWatch"]["id"] == 14  # ours still has it


def test_once_a_match_and_only_if_somebody_watches(monkeypatch):
    fans, asked = [0], []

    async def give(value):
        return value

    async def write(loop_id, loop_no, facts):
        asked.append((loop_id, facts))

    monkeypatch.setattr(preview, "tried", set())
    monkeypatch.setattr(preview.client, "ai", object())
    monkeypatch.setattr(preview, "settings", SimpleNamespace(ai_commentary=True))
    monkeypatch.setattr(preview.viewers, "total", lambda: give(fans[0]))
    monkeypatch.setattr(preview.budget, "may_spend", lambda part: give(True))
    match = SimpleNamespace(last_seq=60)
    loop = SimpleNamespace(preview=None, team_a_id=1, team_b_id=2)
    monkeypatch.setattr(preview.models.Match, "get", lambda **which: give(match))
    monkeypatch.setattr(preview.models.Loop, "get", lambda **which: give(loop))
    monkeypatch.setattr(preview, "team_facts", lambda state, loop, team: give({"name": team}))
    season = {"number": 7, "tableIncludesThisMatch": False, "mostRuns": [], "mostWickets": []}
    monkeypatch.setattr(preview, "season_facts", lambda loop: give(dict(season)))
    monkeypatch.setattr(preview, "write_preview", write)

    async def play():
        ball = SimpleNamespace(innings=2, seq=60)
        state = SimpleNamespace(loop_no=57)
        await preview.start_preview(9, state, ball)  # innings 2 is too late
        ball.innings = 1
        await preview.start_preview(9, state, ball)  # nobody there
        fans[0] = 1
        await preview.start_preview(9, state, ball)
        await preview.start_preview(9, state, ball)
        await asyncio.sleep(0)

    asyncio.run(play())
    assert asked == [(9, {"season": {"number": 7}, "teams": [{"name": 1}, {"name": 2}]})]
