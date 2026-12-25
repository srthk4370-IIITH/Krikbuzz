"""Wicket alerts: app/push/. Nothing here goes to a real push service.

uv run pytest tests/unit/test_push.py -q -k step1
"""

import asyncio
import json
from types import SimpleNamespace

import pytest
from pywebpush import WebPushException

from app.push import routes, service
from tests.unit.test_commentary import play

GOOGLE = "https://fcm.googleapis.com/fcm/send/abc"
BODY = routes.Subscription(endpoint=GOOGLE, keys={"p256dh": "B" * 87, "auth": "a" * 22})


@pytest.mark.parametrize(
    ("endpoint", "good"),
    [
        (GOOGLE, True),
        ("https://updates.push.services.mozilla.com/wpush/v2/x", True),
        ("https://web.push.apple.com/x", True),
        ("https://wns2-by3p.notify.windows.com/w/?token=x", True),
        ("http://fcm.googleapis.com/x", False),
        ("https://fcm.googleapis.com:8080/x", False),
        ("https://fcm.googleapis.com@evil.com/x", False),
        ("https://evilfcm.googleapis.com/x", False),
        ("https://fcm.googleapis.com.evil.com/x", False),
        ("https://127.0.0.1/x", False),
        ("https://[x", False),
        ("redis://redis:6379", False),
    ],
)
def test_only_real_push_services(endpoint, good):
    assert routes.is_push_service(endpoint) is good


@pytest.mark.parametrize(
    ("state", "loop_no"),
    [
        (None, 1),
        (SimpleNamespace(loop_no=57, finished=False), 57),
        (SimpleNamespace(loop_no=57, finished=True), 58),  # over: the next one
    ],
)
def test_step1_the_browser_is_saved(monkeypatch, state, loop_no):
    monkeypatch.setattr(routes.live, "state", state)
    saved = []

    class Rows:
        def order_by(self, _):
            return self

        async def offset(self, _):
            return []

        async def delete(self):
            pass

    class Table:
        @staticmethod
        async def update_or_create(**values):
            saved.append(values)

        @staticmethod
        def filter(**_):
            return Rows()

    monkeypatch.setattr(routes, "PushSubscription", Table)
    assert asyncio.run(routes.subscribe(BODY, SimpleNamespace(id="asha"))) == {"loopNo": loop_no}
    [values] = saved
    assert values["endpoint"] == GOOGLE, "Look for the row by its endpoint"
    given = values["defaults"]
    assert given == {
        "user_id": "asha", "p256dh": "B" * 87, "auth": "a" * 22, "loop_no": loop_no
    }


def test_step2_the_text():
    state, ball, _ = play("wicket")
    message = service.wicket_message(state, ball)
    out = state.players[ball.player_out_id].name
    inn = state.innings[ball.innings - 1]
    assert set(message) == {"title", "body"}
    assert message["title"].startswith("WICKET")
    assert out in message["title"]
    assert f"{inn.runs}/{inn.wickets}" in message["body"]


@pytest.fixture
def phone(monkeypatch):
    """One browser. phone.answer is the push service's status, or an error."""
    phone = SimpleNamespace(answer=201, sent=[], deleted=0)

    async def webpush_async(**values):
        phone.sent.append(values | {"vapid_claims": dict(values["vapid_claims"])})
        if isinstance(phone.answer, Exception):
            raise phone.answer
        if phone.answer > 202:
            raise WebPushException("no", response=SimpleNamespace(status=phone.answer))

    async def delete():
        phone.deleted += 1

    row = SimpleNamespace(endpoint=GOOGLE, p256dh="key", auth="secret", delete=delete)
    monkeypatch.setattr(service, "webpush_async", webpush_async)
    phone.run = lambda: asyncio.run(service.send_one(row, "hello"))
    return phone


def test_step3_it_is_sent(phone):
    phone.run()
    [sent] = phone.sent
    assert sent["subscription_info"] == {
        "endpoint": GOOGLE, "keys": {"p256dh": "key", "auth": "secret"}
    }
    assert (sent["data"], sent["ttl"]) == ("hello", service.KEEP)
    assert phone.deleted == 0


@pytest.mark.parametrize(("answer", "deleted"), [(410, 1), (404, 1), (500, 0), (429, 0)])
def test_step3_only_a_dead_one_is_deleted(phone, answer, deleted):
    phone.answer = answer
    phone.run()  # must not raise
    assert phone.deleted == deleted


def test_step3_no_network(phone):
    phone.answer = OSError("no network")
    phone.run()
    assert phone.deleted == 0


@pytest.fixture
def job(monkeypatch):
    """Runs start_push for one ball, and gives what it sent."""
    job = SimpleNamespace(kind="wicket", behind=0, key="private")

    def run():
        state, ball, _ = play(job.kind)
        sent = []

        async def get(**_):
            return SimpleNamespace(last_seq=ball.seq + job.behind)

        async def send_to_all(loop_no, message):
            assert loop_no == state.loop_no
            sent.append(message)

        async def go():
            await service.start_push(1, state, ball)
            assert not sent, "The worker must not wait for the phones: use create_task"
            await asyncio.gather(*set(service.tasks))

        monkeypatch.setattr(service.models.Match, "get", get)
        monkeypatch.setattr(service, "send_to_all", send_to_all)
        monkeypatch.setattr(service.settings, "vapid_private_key", job.key)
        asyncio.run(go())
        return sent

    job.run = run
    return job


def test_step4_a_wicket_is_sent(job):
    [message] = job.run()
    assert json.dumps(message)


@pytest.mark.parametrize("change", [{"kind": "four"}, {"behind": 5}, {"key": ""}])
def test_step4_nothing_is_sent(job, change):
    vars(job).update(change)
    assert job.run() == []
