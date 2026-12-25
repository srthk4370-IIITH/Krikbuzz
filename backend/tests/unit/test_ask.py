"""Ask the match, without the real AI and without a database. Each step has its own tests:

    uv run pytest tests/unit/test_ask.py -q -k step1

Steps 3 to 6 need the database: tests/contract/test_tools.py.
"""

import asyncio
import json
import os
from random import Random
from types import SimpleNamespace

import pytest

# app.config needs these two. They are never used here, and never replace real ones
os.environ.setdefault("DATABASE_URL", "postgres://unused")
os.environ.setdefault("INTERNAL_KEY", "unused")

from app.ai import agent, tools
from app.ai.tool_list import SOURCES, TOOLS
from app.engine.bowl import bowl
from app.engine.rules import apply_ball, start_innings
from scripts.play_match import load_state


def play(innings: int = 1, balls: int = 40):
    """A real match, stopped after some balls of this innings."""
    state, rng = load_state(), Random(4)
    start_innings(state, 1, 1, 2)
    while len(state.innings) < innings or state.innings[-1].legal_balls < balls:
        apply_ball(state, bowl(state, rng))
    return state


STATE = play()


def error(job) -> str:
    """The message of the ToolError that this call must raise."""
    with pytest.raises(tools.ToolError) as caught:
        asyncio.run(job)
    return str(caught.value)


@pytest.fixture(autouse=True)
def no_win_chance(monkeypatch):
    """It comes from the database, and there is none here."""

    async def win_chance(state):
        return None

    monkeypatch.setattr("app.ai.tools.win_chance", win_chance)


# ---------- Step 1: find_players ----------


@pytest.mark.parametrize("name", ["Arjun Rawat", "rawat", "ARJUN", "A. Rawat", " a rawat ", "Raw"])
def test_step1_one_player(name):
    assert [player.name for player in tools.find_players(STATE, name)] == ["Arjun Rawat"]


def test_step1_several_players():
    found = {player.name for player in tools.find_players(STATE, "a")}
    assert found == {
        p.name for p in STATE.players.values() if any(w[0] == "A" for w in p.name.split())
    }
    assert len(found) > 1


@pytest.mark.parametrize("name", ["Kohli", "", " . ", "Rawat Kohli", "wat"])
def test_step1_nobody(name):
    with pytest.raises(tools.ToolError) as caught:
        tools.find_players(STATE, name)
    assert "Arjun Rawat" in str(caught.value), "The error lists the names, so the AI can correct"


# ---------- Step 2: get_current_match ----------


def test_step2_first_innings():
    match = asyncio.run(tools.get_current_match(STATE))
    inn = STATE.innings[0]
    assert match["matchNo"] == STATE.loop_no
    assert match["innings"][0]["score"]["runs"] == inn.runs
    striker, other = (STATE.players[i].name for i in (inn.striker, inn.non_striker))
    assert match["now"] == {
        "batting": [striker, other],
        "ballsLeft": inn.balls_left,
        "wicketsLeft": 10 - inn.wickets,
    }
    assert '"id"' not in json.dumps(match), "Use without_ids"


def test_step2_the_chase():
    state = play(innings=2, balls=30)
    match = asyncio.run(tools.get_current_match(state))
    chase = state.innings[1]
    assert match["now"]["runsNeeded"] == chase.target - chase.runs


def test_step2_after_the_end():
    state, rng = play(innings=2, balls=30), Random(4)
    while not state.finished:
        apply_ball(state, bowl(state, rng))
    match = asyncio.run(tools.get_current_match(state))
    assert "now" not in match, "Nobody is batting any more"
    assert match["result"] == state.result


# ---------- Step 7: calculate ----------

RESULTS = [{"name": "Rawat", "runs": 48, "balls": 31}, {"name": "Bhatt", "runs": 31}, {"zero": 0}]


@pytest.mark.parametrize(
    ("operation", "a", "b", "result"),
    [
        ("subtract", 48, 31, 17),
        ("add", 48, 31, 79),
        ("multiply", 31, 6, 186),
        ("divide", 48, 31, 1.55),
        ("divide", 48, 2, 24),
    ],
)
def test_step7_calculate(operation, a, b, result):
    answer = asyncio.run(tools.calculate(RESULTS, operation, a, b))
    assert answer == {"operation": operation, "a": a, "b": b, "result": result}


def test_step7_made_up_numbers():
    assert "earlier" in error(tools.calculate(RESULTS, "add", 500, 0))
    assert "earlier" in error(tools.calculate(RESULTS, "add", 48, 500))


def test_step7_divide_by_zero():
    assert "zero" in error(tools.calculate(RESULTS, "divide", 48, 0))


# ---------- Step 8: run_tool ----------


def run(name, arguments, results=()):
    return asyncio.run(tools.run_tool(STATE, list(results), name, arguments))


def test_step8_run_tool():
    assert run("get_current_match", "{}")["matchNo"] == STATE.loop_no
    assert run("calculate", '{"operation": "add", "a": 48, "b": 31}', RESULTS)["result"] == 79


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("drop_all_tables", "{}"),
        ("get_current_match", "{not json"),
        ("get_current_match", '{"team": "CTC"}'),
        ("calculate", '{"operation": "power", "a": 48, "b": 31}'),
        ("calculate", '{"operation": "add", "a": 500, "b": 0}'),
        ("get_player", '{"name": "Kohli"}'),
    ],
)
def test_step8_mistakes_of_the_ai(name, arguments):
    assert list(run(name, arguments, RESULTS)) == ["error"]


def test_every_tool_is_described():
    names = {tool["function"]["name"] for tool in TOOLS}
    assert names == {*tools.FUNCTIONS, "calculate"}
    assert set(SOURCES) == set(tools.FUNCTIONS)


# ---------- Step 9: problem_with ----------


def test_step9_problem_with():
    assert agent.problem_with("Rawat has 48 off 31 balls.", RESULTS) is None
    assert agent.problem_with("Rawat is batting well.", RESULTS) is None
    assert "500" in agent.problem_with("Rawat has 500 off 31.", RESULTS)
    assert agent.problem_with("Kohli is great.", []), "Nothing was looked up"


# ---------- Step 10: think ----------


def calls(*wanted):
    """A reply of the AI that asks for tools."""
    return SimpleNamespace(
        content=None,
        tool_calls=[
            SimpleNamespace(
                id=f"call-{number}",
                function=SimpleNamespace(name=name, arguments=json.dumps(arguments)),
            )
            for number, (name, arguments) in enumerate(wanted)
        ],
    )


def says(text):
    return SimpleNamespace(content=text, tool_calls=None)


LOOK = calls(("get_current_match", {}))
INN = STATE.innings[0]
GOOD = f"It is {INN.runs}/{INN.wickets}."


@pytest.fixture
def talk(monkeypatch):
    """Runs think with these replies of the AI. Gives (answer, sources) and what the AI was sent."""

    def run(*replies):
        waiting, sent = list(replies), []

        async def ask(messages, seconds, **options):
            assert options["tools"] is TOOLS
            sent.append(list(messages))
            return waiting.pop(0)

        monkeypatch.setattr(agent.client, "ask", ask)
        return asyncio.run(agent.think(STATE, "What's the score?")), sent

    return run


def test_step10_a_good_answer(talk):
    (text, sources), sent = talk(LOOK, says(GOOD))
    assert (text, sources) == (GOOD, ["this match"])
    question, reply, result = sent[1][1:]
    assert question == {"role": "user", "content": "What's the score?"}
    assert reply is LOOK, "The AI must see its own request again"
    assert (result["role"], result["tool_call_id"]) == ("tool", "call-0")
    assert json.loads(result["content"])["matchNo"] == STATE.loop_no


def test_step10_two_tools_at_once(talk):
    (_, sources), sent = talk(calls(*[("get_current_match", {})] * 2), says(GOOD))
    assert [m["tool_call_id"] for m in sent[1][3:]] == ["call-0", "call-1"]
    assert sources == ["this match"], "Every source only once"


def test_step10_refuse(talk):
    assert talk(says("REFUSE"))[0] == (None, [])
    assert talk(LOOK, says(""))[0] == (None, [])


def test_step10_one_more_chance(talk):
    (text, _), sent = talk(LOOK, says("Rawat has 9999."), says(GOOD))
    assert text == GOOD
    assert "9999" in sent[2][-1]["content"], "Tell the AI what was wrong"
    assert talk(LOOK, says("Rawat has 9999."), says("Rawat has 8888."))[0] == (None, [])


def test_step10_an_error_is_no_source(talk):
    wrong = calls(("get_player", {"name": "Kohli"}))
    (text, _), sent = talk(wrong, says("He is great."), says("He is still great."))
    assert text is None, "The only tool result was an error, so nothing was looked up"
    assert "error" in json.loads(sent[1][-1]["content"]), "But the AI has to see the error"


def test_step10_it_never_ends(talk):
    assert talk(*[LOOK] * agent.ROUNDS)[0] == (None, [])


# ---------- answer: ready-made ----------


def money(monkeypatch, left: bool) -> None:
    async def may_spend(share):
        assert share == agent.budget.EVERYTHING
        return left

    monkeypatch.setattr(agent.budget, "may_spend", may_spend)


def test_answer(monkeypatch):
    money(monkeypatch, True)

    async def think(state, question):
        assert state is not STATE, "A copy: the real one changes with the next ball"
        return outcome

    monkeypatch.setattr(agent, "think", think)
    monkeypatch.setattr(agent.client, "ai", object())
    monkeypatch.setattr(agent.live, "state", STATE)
    outcome = (GOOD, ["this match"])
    good = asyncio.run(agent.answer("?"))
    assert good == {
        "answer": GOOD, "sources": ["this match"], "asOfSeq": STATE.last_seq, "refused": False
    }
    outcome = (None, [])
    refused = asyncio.run(agent.answer("?"))
    assert (refused["answer"], refused["refused"]) == (agent.REFUSAL, True)


def test_answer_without_the_ai(monkeypatch):
    money(monkeypatch, True)

    async def think(state, question):
        raise TimeoutError

    monkeypatch.setattr(agent, "think", think)
    monkeypatch.setattr(agent.live, "state", STATE)
    for ai in (object(), None):
        monkeypatch.setattr(agent.client, "ai", ai)
        with pytest.raises(agent.AppError) as caught:
            asyncio.run(agent.answer("?"))
        assert caught.value.status == 503


def test_answer_without_money(monkeypatch):
    async def think(state, question):
        pytest.fail("This would cost money")

    money(monkeypatch, False)
    monkeypatch.setattr(agent, "think", think)
    monkeypatch.setattr(agent.client, "ai", object())
    with pytest.raises(agent.AppError) as caught:
        asyncio.run(agent.answer("?"))
    assert (caught.value.status, caught.value.code) == (503, "AI_UNAVAILABLE")
