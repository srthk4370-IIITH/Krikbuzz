"""The innings summary, without the real AI: ai/highlights.py and ai/summary.py."""

import asyncio
import json
import os
from random import Random
from types import SimpleNamespace

import pytest

# app.config needs these two. They are never used here, and never replace real ones
os.environ.setdefault("DATABASE_URL", "postgres://unused")
os.environ.setdefault("INTERNAL_KEY", "unused")

from app.ai import summary
from app.ai.highlights import best_over, best_spell, highlights, top_knock
from app.engine.bowl import bowl
from app.engine.rules import apply_ball, start_innings
from app.engine.types import BatterCard, BowlerCard
from scripts.play_match import load_state


def innings(**parts):
    return SimpleNamespace(**parts)


# ---------- The picks ----------


@pytest.mark.parametrize(
    ("over_runs", "over"),
    [({1: 7, 2: 19, 3: 4}, 2), ({1: 7, 2: 4, 3: 15, 4: 15}, 3), ({1: 0}, 1)],
)
def test_best_over(over_runs, over):
    assert best_over(innings(over_runs=over_runs)) == over


@pytest.mark.parametrize("order", [1, -1])
def test_top_knock(order):
    cards = [
        BatterCard(1, runs=61, balls=45),
        BatterCard(2, runs=61, balls=38),
        BatterCard(3, runs=12, balls=9),
    ][::order]
    assert top_knock(innings(batters={c.player_id: c for c in cards})).player_id == 2


@pytest.mark.parametrize("order", [1, -1])
def test_best_spell(order):
    cards = [
        BowlerCard(1, wickets=3, runs=31),
        BowlerCard(2, wickets=3, runs=24),
        BowlerCard(3, wickets=0, runs=12),
    ][::order]
    assert best_spell(innings(bowlers={c.player_id: c for c in cards})).player_id == 2


# ---------- The list for the website and the facts for the AI ----------


def play(number: int = 1, seed: int = 4):
    """A real innings, up to its last ball. Gives the state, and the balls of that innings."""
    state, rng, bowled = load_state(), Random(seed), []
    start_innings(state, 1, 1, 2)
    while not (len(state.innings) >= number and state.innings[number - 1].complete):
        ball = bowl(state, rng)
        apply_ball(state, ball)
        bowled.append(ball)
    return state, [ball for ball in bowled if ball.innings == number]


@pytest.mark.parametrize("number", [1, 2])
@pytest.mark.parametrize("seed", range(5))
def test_picks_highlights(number, seed):
    state, balls = play(number, seed)
    inn = state.innings[number - 1]
    over, knock, spell = highlights(state, inn, balls)
    assert sum(over["balls"]) == over["runs"] == max(inn.over_runs.values())
    assert sum(shot["runs"] for shot in knock["shots"]) == knock["runs"]
    assert knock["runs"] == max(card.runs for card in inn.batters.values())
    assert len(spell["victims"]) == spell["wickets"]
    json.dumps([over, knock, spell])


def test_picks_facts_for():
    state, balls = play(2)
    first, second = state.innings
    picked = highlights(state, second, balls)
    facts = summary.facts_for(state, second, balls, picked, {"number": 1})
    assert facts["innings"]["score"] == f"{second.runs}/{second.wickets}"
    assert facts["firstInnings"]["score"] == f"{first.runs}/{first.wickets}"
    assert len(facts["innings"]["batting"]) == len(second.batters)
    assert facts["target"] == first.runs + 1
    assert facts["result"] == state.result
    assert sum(part["runs"] for part in facts["phases"].values()) == second.runs
    assert sum(part["wickets"] for part in facts["phases"].values()) == second.wickets
    json.dumps(facts)
    over, knock, _ = facts["highlights"]
    assert "balls" not in over
    assert knock["balls"] > 0
    assert "shots" not in knock and "id" not in knock
    assert knock["quirk"]


# ---------- Is the AI's answer good? ----------

FACTS = {"innings": {"score": "164/7"}, "highlights": [{"runs": 61}]}
CAPTIONS = ["A big over", "61 of the best", "Tight"]


def answer(text="They made 164/7.", captions=None) -> str:
    return json.dumps({"summary": text, "captions": captions or CAPTIONS})


def test_accept():
    assert summary.accept(answer(), FACTS) == ("They made 164/7.", CAPTIONS)


def test_accept_keeps_the_paragraphs():
    text, _ = summary.accept(answer(" They made  164/7.\n\n Tight.\n"), FACTS)
    assert text == "They made 164/7.\nTight."


@pytest.mark.parametrize(
    "reply",
    [
        None,
        "",
        "Here is your summary!",
        "[]",
        '{"summary": "No captions"}',
        '{"summary": 5, "captions": ["a", "b", "c"]}',
        answer("They made 170."),
        answer(captions=["A big over", "His 7th four", "Tight"]),
        answer(captions=["Only", "two"]),
        answer(captions=["A", "", "C"]),
        answer("a" * 1401),
        answer(captions=["a" * 121, "b", "c"]),
    ],
)
def test_accept_refuses(reply):
    assert summary.accept(reply, FACTS) is None


# ---------- Asking, saving and sending ----------


@pytest.fixture
def world(monkeypatch):
    """Stand-ins for OpenAI, the database and the fans."""
    world = SimpleNamespace(replies=[], saved=[], sent=[], asked=0)

    async def ask(messages, seconds, **options):
        world.asked += 1
        reply = world.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return SimpleNamespace(content=reply)

    async def save(**values):
        world.saved.append(values)
        return None, True

    async def tell(message):
        assert world.saved, "Save it first, then tell the fans"
        world.sent.append(message)

    monkeypatch.setattr(summary.client, "ask", ask)
    monkeypatch.setattr(summary.models.InningsSummary, "get_or_create", save)
    monkeypatch.setattr(summary, "tell_fans", tell)
    return world


def write(world) -> None:
    picked = [{"kind": kind} for kind in ("best_over", "top_knock", "best_spell")]
    asyncio.run(summary.write_summary(9, 57, 1, FACTS, picked))


@pytest.mark.parametrize("first", [None, "nonsense", TimeoutError()])
def test_write_saves_and_sends(world, first):
    """Also when the first answer is no good: then it asks once more."""
    world.replies = [answer()] if first is None else [first, answer()]
    write(world)
    [saved], [sent] = world.saved, world.sent
    assert (saved["loop_id"], saved["innings"]) == (9, 1)
    assert sent["type"] == "innings_summary"
    assert (sent["loopNo"], sent["innings"], sent["text"]) == (57, 1, "They made 164/7.")
    assert [card["caption"] for card in sent["highlights"]] == CAPTIONS
    assert saved["defaults"]["highlights"] == sent["highlights"]


def test_write_gives_up_after_two_tries(world):
    world.replies = ["nonsense", TimeoutError(), answer()]
    write(world)
    assert (world.asked, world.saved, world.sent) == (2, [], [])


# ---------- The worker's job ----------


@pytest.fixture
def job(monkeypatch):
    """Runs start_summary after the last ball of innings 1, and gives what it started."""
    state, balls = play()
    job = SimpleNamespace(
        on=True, ai=object(), newest=0, watching=1, exists=False, money=True, ball=balls[-1]
    )

    async def get_match(**_):
        return SimpleNamespace(last_seq=job.ball.seq + job.newest)

    async def get_loop(**_):
        return SimpleNamespace(
            first_seq=balls[0].seq, season_no=2, match_in_season=3, status="live"
        )

    async def season(number):
        return {"seasonNo": number, "table": [], "topRuns": [], "topWickets": []}

    async def total():
        return job.watching

    async def may_spend(share):
        assert share == summary.budget.COMMENTARY
        return job.money

    async def exists(**_):
        return job.exists

    class Rows:
        async def order_by(self, _):
            return balls

    def run() -> list:
        started = []

        async def write_summary(*values):
            started.append(values)

        async def go():
            monkeypatch.setattr(summary.settings, "ai_commentary", job.on)
            monkeypatch.setattr(summary.client, "ai", job.ai)
            monkeypatch.setattr(summary, "write_summary", write_summary)
            await summary.start_summary(9, state, job.ball)
            await asyncio.gather(*set(summary.tasks))

        asyncio.run(go())
        return started

    monkeypatch.setattr(summary.models.Match, "get", get_match)
    monkeypatch.setattr(summary.models.Loop, "get", get_loop)
    monkeypatch.setattr(summary.models.Ball, "filter", lambda **_: Rows())
    monkeypatch.setattr(summary.models.InningsSummary, "exists", exists)
    monkeypatch.setattr(summary.viewers, "total", total)
    monkeypatch.setattr(summary.budget, "may_spend", may_spend)
    monkeypatch.setattr(summary.service, "season", season)
    job.run, job.state = run, state
    return job


def test_job_starts_a_summary(job):
    [(loop_id, loop_no, number, facts, picked)] = job.run()
    assert (loop_id, loop_no, number) == (9, job.state.loop_no, 1)
    assert facts["innings"]["number"] == 1
    assert facts["season"]["thisMatch"] == "match 3 of 6"
    assert len(picked) == 3


@pytest.mark.parametrize(
    "change",
    [
        {"on": False},
        {"ai": None},
        {"watching": 0},
        {"newest": 25},
        {"exists": True},
        {"money": False},
    ],
)
def test_job_no_summary(job, change):
    vars(job).update(change)
    assert job.run() == []


def test_job_waits_for_the_end(job):
    job.state.innings[0].complete = False
    assert job.run() == []
