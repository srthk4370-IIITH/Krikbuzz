"""Passing an admin's wish on to the simulator. PRD 9.5.

uv run pytest tests/unit/test_simulate.py -q
"""

import asyncio
import json
import os

import httpx
import pytest

# app.config needs these two. They are never used here, and never replace real ones
os.environ.setdefault("DATABASE_URL", "postgres://unused")
os.environ.setdefault("INTERNAL_KEY", "unused")

from app.admin import routes
from app.errors import AppError


def with_simulator(monkeypatch, answer) -> None:
    """Replace the simulator by a function that gets the request."""
    client = httpx.AsyncClient(base_url="http://sim", transport=httpx.MockTransport(answer))
    monkeypatch.setattr(routes, "simulator", client)


@pytest.mark.parametrize("event", ["wicket", None])
def test_the_wish_arrives(monkeypatch, event):
    seen = []

    def answer(request):
        seen.append((request.method, request.url.path, json.loads(request.content)))
        return httpx.Response(202)

    with_simulator(monkeypatch, answer)
    asyncio.run(routes.ask_for_ball(event))
    assert seen == [("POST", "/internal/bowl", {"event": event})]


def refuse(request):
    return httpx.Response(401)


def too_slow(request):
    raise httpx.ReadTimeout("3 seconds")


def not_running(request):
    raise httpx.ConnectError("refused")


@pytest.mark.parametrize("answer", [refuse, too_slow, not_running])
def test_no_simulator_is_503(monkeypatch, answer):
    with_simulator(monkeypatch, answer)
    with pytest.raises(AppError) as caught:
        asyncio.run(routes.ask_for_ball("six"))
    assert (caught.value.status, caught.value.code) == (503, "SIMULATOR_UNAVAILABLE")
